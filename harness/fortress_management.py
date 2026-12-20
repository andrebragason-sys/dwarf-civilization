"""Verified, fixed game-management operations; no model-generated input/code."""
import json
import os
import threading
import time
from pathlib import Path

from fortress_autonomy import lua_string

JOURNAL_MAX = 100 * 1024 * 1024  # The play monitor's journal is rotated past this (0.100.21).


def maintenance_code(save, site, labor=False, unpause=True, popups=True, strict_safety=False, baseline_ids=None, bounded_recovery=False, override=False, continuous=False):
    if type(strict_safety) is not bool or type(bounded_recovery) is not bool or any(type(i) is not int or i<0 for i in (baseline_ids or [])):
        raise ValueError('Invalid survival monitor configuration')
    payload = lua_string(json.dumps({'save': save, 'site': site, 'labor': labor,
                                    'unpause': unpause, 'popups': popups,
                                    'strict_safety':strict_safety,'baseline_ids':baseline_ids or [],'bounded_recovery':bounded_recovery,
                                    'override':override,'continuous':continuous}))
    safety_source=(Path(__file__).resolve().parent.parent / 'lua' / 'survival_safety.lua').read_text(encoding='utf-8')
    safety_source+='\n'+(Path(__file__).resolve().parent.parent / 'lua' / 'survival_recovery.lua').read_text(encoding='utf-8')
    return safety_source+'''\nlocal p=require('json').decode(''' + payload + ''');
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Fortress changed; no maintenance performed') end;
local changes={};
-- Normal time advancement is conditional on a minimal drink reserve, unless
-- citizens can walk to open fresh water: dwarves drink it when booze runs out.
-- Per-dwarf thirst timers stay a hard stop either way.
local function water_fallback(citizens)
 local anchor=citizens[1] and citizens[1].pos;
 if not anchor then return {verified=false} end;
 local sides={{1,0},{-1,0},{0,1},{0,-1}};
 for z=anchor.z-2,anchor.z+2 do for x=anchor.x-40,anchor.x+40 do for y=anchor.y-40,anchor.y+40 do
  local q={x=x,y=y,z=z};local f=dfhack.maps.getTileFlags(q);
  if f and not f.hidden and f.flow_size>0 and (f.liquid_type==false or f.liquid_type==0) and not f.water_salt then
   for _,d in ipairs(sides) do
    local shore={x=x+d[1],y=y+d[2],z=z};local sf=dfhack.maps.getTileFlags(shore);
    if sf and not sf.hidden and sf.flow_size==0 and dfhack.maps.canWalkBetween(anchor,shore) then
     local reach=0;
     for _,u in ipairs(citizens) do if dfhack.maps.canWalkBetween(u.pos,shore) then reach=reach+1 end end;
     if reach==#citizens then return {verified=true,water={x=x,y=y,z=z},depth=f.flow_size} end;
    end;
   end;
  end;
 end end end;
 return {verified=false};
end;
local drink=0;
local citizens=dfhack.units.getCitizens(true,true);
for _,item in ipairs(df.global.world.items.other.DRINK) do
 local f=item.flags;
 if not (f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.rotten or f.on_fire or f.owned or f.hostile) then
  local x,y,z=dfhack.items.getPosition(item);
  if x and x>=0 then
   for _,u in ipairs(citizens) do
    if dfhack.maps.canWalkBetween(u.pos,{x=x,y=y,z=z}) then drink=drink+item:getStackSize();break end;
   end;
  end;
 end;
end;
local reserve=math.max(2,#citizens*2);
local emergency=drink<reserve;
local safety;
if p.strict_safety then
 safety=survival_safety();emergency=emergency or not safety.safe;
 local present={};for _,id in ipairs(safety.citizen_ids) do present[id]=true end;
 safety.missing_baseline_ids={};
 for _,id in ipairs(p.baseline_ids) do if not present[id] then table.insert(safety.missing_baseline_ids,id);emergency=true end end;
 if emergency and #safety.missing_baseline_ids==0 and #(safety.dire_need_ids or {})==0
  and (safety.food or 0)>=reserve then
  -- Short of drink only: open fresh water that every citizen can reach is enough.
  local ok,water=pcall(water_fallback,citizens);
  safety.water=ok and water or {verified=false,error=tostring(water)};
  if safety.water.verified then emergency=false end;
 end;
 if p.bounded_recovery and emergency and #safety.missing_baseline_ids==0 then
  safety.recovery=survival_recovery(safety);
  local now=df.global.cur_year*403200+df.global.cur_year_tick;
  local budget=_G.dc_survival_recovery_budget;
  if not budget or not budget.best or budget.site~=p.site or budget.save~=p.save or now<budget.started then
   budget={site=p.site,save=p.save,started=now,progressed=now,best={}};_G.dc_survival_recovery_budget=budget;
  end;
  -- Each new best value of a recovery milestone restarts the stall window.
  -- The total window is never extended. Thirst/hunger headroom is checked
  -- separately by survival_recovery on every call.
  for name,value in pairs(safety.recovery.milestones or {}) do
   if budget.best[name]==nil then budget.best[name]=value
   elseif value>budget.best[name] then budget.best[name]=value;budget.progressed=now end;
  end;
  safety.recovery.elapsed_ticks=now-budget.started;safety.recovery.maximum_ticks=2400;
  safety.recovery.stalled_ticks=now-budget.progressed;safety.recovery.hard_limit_ticks=16800;
  if safety.recovery.eligible and now-budget.progressed<2400 and now-budget.started<16800 then emergency=false end;
 elseif not emergency then _G.dc_survival_recovery_budget=nil end;
end;
-- With override the danger is still reported, but time is allowed to move:
-- the overseer had its chance to respond, and the fortress lives with the risk.
local blocked=emergency and not (p.override or p.continuous);
if p.unpause and blocked and not df.global.pause_state then
 df.global.pause_state=true;table.insert(changes,'Emergency pause: drink reserve below safety floor and no reachable fresh water');
end;
local ap=require('plugins.autolabor');
if p.labor and (not ap.isEnabled() or ap.autolabor_getMode()~=1) then
 dfhack.run_command('labormanager','mode','modern');
 dfhack.run_command('labormanager','enable');
 if not ap.isEnabled() or ap.autolabor_getMode()~=1 then error('Labor engine did not enable') end;
 table.insert(changes,'Enabled modern work-detail management');
end;
local focus=dfhack.gui.getCurFocus(); local help=false;
for _,f in ipairs(focus) do if f=='dwarfmode/Help' then help=true end end;
if p.popups and help then
 require('gui').simulateInput(dfhack.gui.getDFViewscreen(true),'LEAVESCREEN');
 local still=false;
 for _,f in ipairs(dfhack.gui.getCurFocus()) do if f=='dwarfmode/Help' then still=true end end;
 if not still then table.insert(changes,'Dismissed known help popup') end;
end;
if p.popups then
 local panels={['dwarfmode/Info/ADMINISTRATORS/Default']=true};
 for _,f in ipairs(dfhack.gui.getCurFocus()) do
  if panels[f] then
   require('gui').simulateInput(dfhack.gui.getDFViewscreen(true),'LEAVESCREEN');
   local still=false;
   for _,after in ipairs(dfhack.gui.getCurFocus()) do if after==f then still=true end end;
   if not still then table.insert(changes,'Closed administrators panel to resume simulation') end;
   break;
  end;
 end;
end;
-- A game announcement popup (caravan, migrants, mood...) halts the simulation
-- until its Okay button is pressed. Record its words, then press Okay.
local announcements={};
if p.popups then
 local popups=df.global.world.status.popups;
 if #popups>0 then
  local text=dfhack.df2utf(popups[0].text);
  local w,h=dfhack.screen.getWindowSize();local target;local count=0;
  for y=0,h-1 do
   local row='';
   for x=0,w-1 do local pen=dfhack.screen.readTile(x,y);local ch=pen and pen.ch or 32;row=row..((ch>=32 and ch<127) and string.char(ch) or ' ') end;
   local start=row:find('Okay',1,true);
   if start then count=count+1;target={x=start+1,y=y} end;
  end;
  if count==1 then
   local gps=df.global.gps;local mx,my=gps.mouse_x,gps.mouse_y;
   gps.mouse_x=target.x;gps.mouse_y=target.y;
   require('gui').simulateInput(dfhack.gui.getDFViewscreen(true),{_MOUSE_L=true});
   gps.mouse_x=mx;gps.mouse_y=my;
   table.insert(announcements,{year=df.global.cur_year,tick=df.global.cur_year_tick,text=text});
   table.insert(changes,'Acknowledged announcement: '..text:sub(1,120));
  end;
 end;
end;
if p.unpause and not blocked and df.global.pause_state then
 local clear=true;
 if p.strict_safety then for _,f in ipairs(dfhack.gui.getCurFocus()) do if f~='dwarfmode/Default' then clear=false end end end;
 if clear then
  df.global.pause_state=false; _G.claude_pause_hold=nil; table.insert(changes,'Resumed game time');
  if p.strict_safety and not p.continuous then
   -- A bounded simulation lease expires even if inference or the host stalls.
   local expected_site=p.site;
   local lease_ticks=120;
   if safety and safety.recovery and not p.override then lease_ticks=math.min(lease_ticks,math.max(1,math.min(2400-safety.recovery.stalled_ticks,16800-safety.recovery.elapsed_ticks))) end;
   dfhack.timeout(lease_ticks,'ticks',function()
    if dfhack.isMapLoaded() and dfhack.world.isFortressMode() and df.global.plotinfo.site_id==expected_site then df.global.pause_state=true end
   end);
  end;
 end;
end;
local hold_reason;
if emergency and safety then
 if safety.missing_baseline_ids and #safety.missing_baseline_ids>0 then
  hold_reason='A watched citizen is gone. Check the game, then restart with --acknowledge-losses.'
 elseif #(safety.dire_need_ids or {})>0 then
  hold_reason='A citizen is dangerously hungry or thirsty. Check access to food and drink.'
 elseif safety.recovery then
  local r=safety.recovery
  if not r.eligible then hold_reason='Recovery not possible: '..tostring(r.reason)
  elseif r.elapsed_ticks>=16800 then hold_reason='Recovery reached its total time limit without restoring reserves.'
  else hold_reason='Recovery made no new progress within its time window.' end
 else hold_reason='Food or drink is below the safety reserve.' end;
end;
-- The in-game pause watcher's log and the words of turned-off popups.
local watch=rawget(_G,'claude_pause');
if watch then
 for _,a in ipairs(watch.megas) do table.insert(announcements,a) end;watch.megas={};
 for _,e in ipairs(watch.log) do table.insert(changes,'Pause watcher: '..e.acted..' after '..e.waited..' s ('..e.focus..')') end;watch.log={};
 for _,e in ipairs(watch.reflexes or {}) do table.insert(changes,'Reflex: '..table.concat(e.acted,', ')..' on "'..e.text..'"') end;watch.reflexes={};
 if watch.alerts and #watch.alerts>0 then local w={};for _,e in ipairs(watch.alerts) do if e.text~='' then table.insert(announcements,{year=e.year,tick=e.tick,text=e.text}) end;w[#w+1]=e.text~='' and e.text or ('alert type '..e.type) end;
  table.insert(changes,'Closed '..#watch.alerts..' alert(s) on the left of the screen: '..table.concat(w,' | '):sub(1,300));watch.alerts={} end;
end;
print('MAINTENANCE_RESULT:'..require('json').encode({changes=changes,paused=df.global.pause_state,hold_reason=hold_reason,announcements=announcements,
 emergency_hold=blocked,danger=emergency,overridden=emergency and p.override or false,drink=drink,minimum_drink_reserve=reserve,survival_safety=safety,
 labor_enabled=ap.isEnabled(),labor_mode=ap.autolabor_getMode(),focus=dfhack.gui.getCurFocus()}));'''


def maintain(steward, snapshot, dry_run=False, labor=False, strict_safety=False, baseline_ids=None,bounded_recovery=False,override=False,
             continuous=False):
    if dry_run:
        return {'changes': [], 'dry_run': True}
    output = steward._run('lua', maintenance_code(snapshot['save'], snapshot['site'], labor=labor,
                                              unpause=not labor, popups=not labor,
                                              strict_safety=strict_safety, baseline_ids=baseline_ids,bounded_recovery=bounded_recovery,
                                              override=override, continuous=continuous))
    if 'MAINTENANCE_RESULT:' in output:
        return json.JSONDecoder().raw_decode(output.split('MAINTENANCE_RESULT:', 1)[1].lstrip())[0]
    raise RuntimeError('No verified maintenance response')


class PlayMonitor:
    """Independent of inference; touches only the bound fortress through fixed Lua."""
    def __init__(self, steward, snapshot, directory, interval=3, strict_safety=False, baseline_ids=None,bounded_recovery=False,journal=None,
                 hold_seconds=None, continuous=False):
        self.steward, self.snapshot = steward, snapshot
        self.strict_safety,self.baseline_ids=strict_safety,sorted(set(baseline_ids or []))
        self.bounded_recovery=bounded_recovery
        self.directory = Path(directory)
        self.journal = Path(journal) if journal else self.directory / 'survival-observations.jsonl'
        self.interval = interval
        # None holds a danger pause until it clears. A number lets time move again
        # after that many seconds of the same danger, so the fort lives with it.
        self.hold_seconds = hold_seconds
        # Continuous: no 120-tick leases, so the game never stutters. Time keeps
        # running even if this process stops; dangers are reported, not paused for.
        self.continuous = continuous
        self.danger = None
        self.danger_since = 0
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self.run, name='Dwarf-Civilization-play', daemon=True)

    def start(self):
        if self.continuous:
            install_pause_watch(self.steward)
        try:
            install_water_watch(self.steward)  # 0.100.99: no dig opens the fort beneath surface water.
        except Exception:
            pass  # Told by the resilience service, which checks it is running.
        self.thread.start()
        return self

    def close(self):
        self.stop_event.set()
        self.thread.join(timeout=25)
        if self.continuous:
            try:
                self.steward._run('lua', "dfhack.run_command('repeat','--cancel','claude-pause')")
                self.steward._run('lua', "dfhack.run_command('repeat','--cancel','claude-water')")
            except Exception:
                pass  # The game may already be gone.

    def stopping(self):
        return self.stop_event.is_set() or (self.directory / 'stop').exists()

    def _append_survival_sample(self, status):
        if not self.strict_safety:
            return
        safety = status.get('survival_safety')
        if not isinstance(safety, dict):
            raise RuntimeError('Successful survival monitor response omitted safety evidence')
        citizen_ids = safety.get('citizen_ids')
        if (not isinstance(citizen_ids, list) or
                any(type(unit_id) is not int or unit_id < 0 for unit_id in citizen_ids) or
                len(citizen_ids) != len(set(citizen_ids))):
            raise RuntimeError('Successful survival monitor response has invalid citizen IDs')
        if (type(safety.get('year')) is not int or safety['year'] < 0 or
                type(safety.get('tick')) is not int or not 0 <= safety['tick'] < 403200):
            raise RuntimeError('Successful survival monitor response has invalid game time')
        needs = safety.get('needs')
        if not isinstance(needs, list):
            raise RuntimeError('Successful survival monitor response omitted per-citizen needs')
        needs_by_id = {}
        for need in needs:
            if (not isinstance(need, dict) or type(need.get('unit_id')) is not int or
                    type(need.get('dire_hunger')) is not bool or
                    type(need.get('dire_thirst')) is not bool or need['unit_id'] in needs_by_id):
                raise RuntimeError('Successful survival monitor response has invalid per-citizen needs')
            needs_by_id[need['unit_id']] = need
        if set(needs_by_id) != set(citizen_ids):
            raise RuntimeError('Successful survival monitor response needs do not match citizen IDs')
        # Carry every observed citizen forward so later checks also protect
        # migrants and newborns who were absent from the startup baseline.
        self.baseline_ids = sorted(set(self.baseline_ids).union(citizen_ids))
        line = json.dumps(status, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n'
        self.journal.parent.mkdir(parents=True, exist_ok=True)
        # Rotated at 100 MB (0.100.21): it grew 5 KB a second, to 847 MB. The previous
        # stretch is kept as survival-observations.old.jsonl, replacing the one before.
        try:
            if self.journal.exists() and self.journal.stat().st_size > JOURNAL_MAX:
                os.replace(self.journal, self.journal.with_name(self.journal.stem + '.old.jsonl'))
        except OSError:
            pass
        with self.journal.open('a', encoding='utf-8', newline='\n') as journal:
            journal.write(line)
            journal.flush()

    def _record_announcements(self, announcements):
        if not isinstance(announcements, list) or not announcements:
            return
        path = self.journal.parent / 'announcements.jsonl'
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as handle:
            for item in announcements:
                if isinstance(item, dict) and isinstance(item.get('text'), str):
                    handle.write(json.dumps({'year': item.get('year'), 'tick': item.get('tick'),
                                             'text': item['text']}) + '\n')

    def run(self):
        previous_error = None
        previous_hold = None
        override_announced = False
        while not self.stopping():
            try:
                snapshot = self.snapshot() if callable(self.snapshot) else self.snapshot
                override = (self.hold_seconds is not None and self.danger is not None
                            and time.time() - self.danger_since >= self.hold_seconds)
                result = maintain(self.steward, snapshot, strict_safety=self.strict_safety,baseline_ids=self.baseline_ids,
                                  bounded_recovery=self.bounded_recovery, override=override or self.continuous,
                                  continuous=self.continuous)
                reason = result.get('hold_reason') if (result.get('danger') or result.get('emergency_hold')) else None
                if reason != self.danger:
                    self.danger, self.danger_since = reason, time.time()
                if result.get('overridden') and not override_announced and not self.continuous:
                    print('Dwarf Civilization: carrying on despite the danger: ' + str(reason), flush=True)
                override_announced = bool(result.get('overridden'))
                previous_error = None
                status = {'time': time.time(), 'fortress': [snapshot['save'], snapshot['site']], **result}
                self._append_survival_sample(status)
                for change in result.get('changes', []):
                    if change != 'Resumed game time':  # Every 120-tick lease; too frequent to print.
                        print('Dwarf Civilization: ' + change, flush=True)
                self._record_announcements(result.get('announcements'))
                hold = result.get('hold_reason')
                if hold and hold != previous_hold:
                    # In continuous play the skills act on dangers; this is a note, not a call for help.
                    print(('Dwarf Civilization danger noted: ' if self.continuous else
                           'Dwarf Civilization NEEDS ATTENTION: ') + hold, flush=True)
                previous_hold = hold
                (self.directory / 'play-status.json').write_text(json.dumps(status, indent=2), encoding='utf-8')
            except Exception as exc:
                error = str(exc)
                (self.directory / 'play-status.json').write_text(json.dumps({'time': time.time(), 'error': error}), encoding='utf-8')
                if error != previous_error:
                    print('Play monitor waiting: ' + error, flush=True)
                    previous_error = error
            self.stop_event.wait(self.interval)


def pause_code(snapshot):
    payload=lua_string(json.dumps({'save':snapshot['save'],'site':snapshot['site']}))
    return '''local p=require('json').decode('''+payload+''');
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end;
df.global.pause_state=true;_G.claude_pause_hold=true;print('ADMIN_PAUSED');'''


PAUSE_WATCH = Path(__file__).resolve().parent.parent / 'lua' / 'pause_watch.lua'


def install_pause_watch(steward):
    """Install pause_watch.lua as a DFHack script and run it every 10 frames,
    so a stray pause is undone within seconds even while the overseer is busy."""
    from fortress_autonomy import lua_string
    source = PAUSE_WATCH.read_text(encoding='utf-8')
    code = ("local src=" + lua_string(source) + ";\n"
            "local path='dfhack-config/scripts/claude-pause-watch.lua';\n"
            "local f=io.open(path,'r');local old=f and f:read('*a');if f then f:close() end;\n"
            "if old~=src then f=assert(io.open(path,'w'));f:write(src);f:close() end;\n"
            "dfhack.run_command('repeat','--name','claude-pause','--time','10','--timeUnits','frames','--command','[','claude-pause-watch',']');\n"
            "print('PAUSE_WATCH_INSTALLED')")
    if 'PAUSE_WATCH_INSTALLED' not in steward._run('lua', code):
        raise RuntimeError('Pause watcher not installed')


WATER_WATCH = Path(__file__).resolve().parent.parent / 'lua' / 'water_watch.lua'


def install_water_watch(steward):
    """Install water_watch.lua as a DFHack script run every 20 ticks (0.100.99; 100 until 0.100.101): any dig marked beneath or
    beside natural surface water (brook, river, pool) is taken back, whoever marked it."""
    from fortress_autonomy import lua_string
    source = WATER_WATCH.read_text(encoding='utf-8')
    code = ("local src=" + lua_string(source) + ";\n"
            "local path='dfhack-config/scripts/claude-water-watch.lua';\n"
            "local f=io.open(path,'r');local old=f and f:read('*a');if f then f:close() end;\n"
            "if old~=src then f=assert(io.open(path,'w'));f:write(src);f:close() end;\n"
            "dfhack.run_command('repeat','--name','claude-water','--time','20','--timeUnits','ticks','--command','[','claude-water-watch',']');\n"
            "print('WATER_WATCH_INSTALLED')")
    if 'WATER_WATCH_INSTALLED' not in steward._run('lua', code):
        raise RuntimeError('Water watch not installed')
