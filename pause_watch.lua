-- Runs inside the game every 10 frames (DFHack "repeat"; frames keep coming
-- while the game is paused). The fortress should almost never stand still:
--   * big announcement popups ("mega" announcements) are turned off, so they
--     no longer halt the game; their text is kept for the stories;
--   * a pause with no allowed reason is undone after 10 seconds: a popup is
--     acknowledged, a stray panel closed, and time resumes;
--   * the trade screen is the one allowed pause, for up to 90 seconds;
--   * the alert icons down the left edge are closed after a few seconds, their words kept.
-- Every pause it ends is logged for the overseer, which reads the log.
-- `_G.claude_pause_hold` (set by the overseer's own deliberate pauses) is respected.
local s=rawget(_G,'claude_pause')
if not s then s={log={},megas={},mega_types={},last_report=-1};rawset(_G,'claude_pause',s) end
local WAIT,TRADE_WAIT=10000,90000

-- Mega popups off, once per game session; remember which types they were.
if not s.megas_off then
 local flags=df.global.d_init.announcements.flags
 for i=0,#flags-1 do
  if flags[i].DO_MEGA then s.mega_types[i]=true;flags[i].DO_MEGA=false end
 end
 s.megas_off=true
 local reps=df.global.world.status.reports
 s.last_report=(#reps>0) and reps[#reps-1].id or -1
end
-- Keep the words of what would have been a popup: the stories want them.
local reps=df.global.world.status.reports
if #reps>0 and reps[#reps-1].id>s.last_report then
 for i=#reps-1,math.max(0,#reps-40),-1 do
  local r=reps[i]
  if r.id<=s.last_report then break end
  if s.mega_types[r.type] and #s.megas<50 then
   table.insert(s.megas,{year=r.year,tick=r.time,text=dfhack.df2utf(r.text)})
  end
  -- 0.100.167: a reflex. Brassvessels, year 265: "The Tundra Titan Tathtak has come! A huge blob composed of flame."
  -- The overseer's defence pass came round minutes later; the titan stood at the entrance stair and some forty dwarves
  -- burned and bled on the level below before the gate was shut. On a monster's arrival, a siege or an ambush the
  -- watcher locks the entrance hatch (where the defence pass last said it is: claude_gate) and sounds the civilian
  -- alarm at once; the defence pass opens the hatch again when no enemy is in sight.
  local text=dfhack.df2utf(r.text):lower()
  -- 0.100.196: only the arrival announcements themselves. 'siege' alone matched every job report of the fort's siege
  -- operators and engineers ("..., siege operator cancels make chest: needs hard boulders"): 62 such reports in a day
  -- each locked the gate, raised the wagon drawbridge and sounded the civilian alarm. Dwarves were sent from their
  -- food, drink and beds ("Forbidden area"), stranded on the gate wall, and the bridge was lowered again and again.
  local job_report=text:find(' cancels ',1,true) or text:find(', siege',1,true)
  -- 0.100.285: a forgotten beast comes from below and is fought there (the owner: fight what comes up, do not hide):
  -- its arrival locks nothing and sounds no alarm (defence.lua sends the squads and calls the civilians in once it is
  -- in sight and can be reached), unless it is a beast of dust or gas: then the cavern seals are locked and the alarm
  -- sounded at once, as before. Its arrival used to lock the gate and send everyone to the burrows ("Forbidden area").
  local beast_below=text:find('forgotten beast',1,true) and text:find('has come!',1,true)
  if beast_below and not job_report then
   local foul=false
   for _,w in ipairs({'dust','gas','vapor','vapour','smoke','secretion','noxious'}) do if text:find(w,1,true) then foul=true end end
   if foul then
    local acted={}
    for _,t in ipairs(rawget(_G,'claude_cavern_seals') or {}) do
     local h=dfhack.buildings.findAtTile(t.x,t.y,t.z)
     local kind=h and h:getType()
     if h and (kind==df.building_type.Hatch or kind==df.building_type.Door) and not h.door_flags.forbidden then
      h.door_flags.forbidden=true;acted[#acted+1]='cavern seal locked (dust)'
     end
    end
    local ok,alert=pcall(reqscript,'gui/civ-alert')
    if ok and alert.can_sound_alarm and alert.can_sound_alarm() then pcall(alert.sound_alarm);acted[#acted+1]='alarm (dust)' end
    s.reflexes=s.reflexes or {}
    if #s.reflexes<20 then table.insert(s.reflexes,{year=r.year,tick=r.time,text=dfhack.df2utf(r.text),acted=acted}) end
   end
  elseif not job_report and (text:find('has come!',1,true) or text:find('vile force of darkness',1,true)
    or text:find('an ambush',1,true) or text:find('laying siege',1,true)) then
   local acted={}
   local g=rawget(_G,'claude_gate')
   if g then
    local hatch=dfhack.buildings.findAtTile(g.x,g.y,g.z)
    if hatch and hatch:getType()==df.building_type.Hatch then hatch.door_flags.forbidden=true;acted[#acted+1]='gate locked' end
   end
   -- 0.100.181: the wagon drawbridge is raised: a dwarf is sent to pull its lever (a job, as a player orders it).
   local L=rawget(_G,'claude_bridge_lever')
   if L then
    local lever=dfhack.buildings.findAtTile(L.x,L.y,L.z)
    local br=dfhack.buildings.findAtTile(L.bx,L.by,L.bz)
    if lever and br and br:getType()==df.building_type.Bridge and #lever.linked_mechanisms>0 and not br.gate_flags.raised then
     local busy=false for _,j in ipairs(lever.jobs) do if j.job_type==df.job_type.PullLever then busy=true end end
     if not busy then
      local job=df.job:new();job.job_type=df.job_type.PullLever;job.pos:assign(xyz2pos(L.x,L.y,L.z))
      local h=df.general_ref_building_holderst:new();h.building_id=lever.id;job.general_refs:insert('#',h)
      lever.jobs:insert('#',job);dfhack.job.linkIntoWorld(job,true);acted[#acted+1]='drawbridge raising'
     end
    end
   end
   for _,t in ipairs(rawget(_G,'claude_cavern_seals') or {}) do   -- 0.100.198: and the cavern's seals, at once
    local h=dfhack.buildings.findAtTile(t.x,t.y,t.z)
    local kind=h and h:getType()
    if h and (kind==df.building_type.Hatch or kind==df.building_type.Door) and not h.door_flags.forbidden then  -- 0.100.249: doors too
     h.door_flags.forbidden=true;acted[#acted+1]='cavern seal locked'
    end
   end
   for _,t in ipairs(rawget(_G,'claude_surface_hatches') or {}) do   -- 0.100.177: every way down, with the gate
    local h=dfhack.buildings.findAtTile(t.x,t.y,t.z)
    if h and h:getType()==df.building_type.Hatch and not h.door_flags.forbidden then h.door_flags.forbidden=true;acted[#acted+1]='hatch locked' end
   end
   local ok,alert=pcall(reqscript,'gui/civ-alert')
   if ok and alert.can_sound_alarm and alert.can_sound_alarm() then pcall(alert.sound_alarm);acted[#acted+1]='alarm' end
   s.reflexes=s.reflexes or {}
   if #s.reflexes<20 then table.insert(s.reflexes,{year=r.year,tick=r.time,text=dfhack.df2utf(r.text),acted=acted}) end
  end
 end
 s.last_report=reps[#reps-1].id
end

-- 0.100.211 (owner 2026-12-17: "make it so that ollama can close all the popups on the left side of the screen"):
-- the alert icons down the left edge (world.status.announcement_alert: "has created a masterpiece", "slipped into
-- depression", "cancels ...") stack up for ever unless a player clicks each one away. Once an alert has been shown for
-- ALERT_GRACE ms it is closed, as a player's right-click would, and its words kept for the overseer and the stories
-- (claude_pause.alerts, read by the maintenance pass). Not while the player hovers over or reads one, and never
-- while the overseer sets _G.claude_alerts_keep. The same pass shuts the alert list panel if it stood open.
local ALERT_GRACE=5000
local nowms=dfhack.getTickCount()
if not rawget(_G,'claude_alerts_keep') and nowms-(s.alerts_at or 0)>=1000 then
 s.alerts_at=nowms;s.alerts=s.alerts or {};s.alert_seen=s.alert_seen or {}
 local mi=df.global.game.main_interface
 local al=df.global.world.status.announcement_alert
 local busy=mi.current_hover_alert or mi.hover_announcement_alert or mi.announcement_alert.viewing_alert
 if not busy and #al>0 then
  local seen,keep={},{}
  for i=#al-1,0,-1 do
   local a=al[i];local key=tostring(a.type)..':'..tostring(#a.announcement_id)..':'..tostring(#a.report_unid)
   seen[key]=s.alert_seen[key] or nowms
   if nowms-seen[key]>=ALERT_GRACE then
    local words={}
    for j=0,math.min(#a.announcement_id-1,4) do
     local r=df.report.find(a.announcement_id[j]);if r then words[#words+1]=dfhack.df2utf(r.text) end
    end
    if #s.alerts<40 then table.insert(s.alerts,{year=df.global.cur_year,tick=df.global.cur_year_tick,type=a.type,
     count=#a.announcement_id+#a.report_unid,text=table.concat(words,' / ')}) end
    al:erase(i);a:delete()
   else keep[key]=seen[key] end
  end
  s.alert_seen=keep
  if mi.announcement_alert.open and #al==0 then mi.announcement_alert.open=false end
 elseif #al==0 then s.alert_seen={} end
end

if rawget(_G,'claude_pause_hold') then s.since=nil return end
local popups=df.global.world.status.popups
-- The trade screen stops the game without setting the pause (0.98.0: it stood open
-- for 45 minutes and this watcher never saw it), so an open trade screen counts.
local trade=df.global.game.main_interface.trade.open
if not df.global.pause_state and #popups==0 and not trade then s.since=nil return end
local now=dfhack.getTickCount()
s.since=s.since or now
if now-s.since<(trade and TRADE_WAIT or WAIT) then return end

local focus=table.concat(dfhack.gui.getCurFocus(),' ')
local acted={}
if #popups>0 then
 -- Press the popup's Okay button where the screen shows it.
 local text=dfhack.df2utf(popups[0].text)
 local w,h=dfhack.screen.getWindowSize();local target;local count=0
 for y=0,h-1 do
  local row=''
  for x=0,w-1 do local pen=dfhack.screen.readTile(x,y);local ch=pen and pen.ch or 32;row=row..((ch>=32 and ch<127) and string.char(ch) or ' ') end
  local start=row:find('Okay',1,true)
  if start then count=count+1;target={x=start+1,y=y} end
 end
 if count==1 then
  local gps=df.global.gps;local mx,my=gps.mouse_x,gps.mouse_y
  gps.mouse_x=target.x;gps.mouse_y=target.y
  require('gui').simulateInput(dfhack.gui.getDFViewscreen(true),{_MOUSE_L=true})
  gps.mouse_x=mx;gps.mouse_y=my
  table.insert(s.megas,{year=df.global.cur_year,tick=df.global.cur_year_tick,text=text})
  table.insert(acted,'acknowledged a popup')
 end
end
if focus:find('dfhack/lua/MessageBox',1,true) then
 -- A DFHack question nobody answered: cancel it (the safe answer).
 require('gui').simulateInput(dfhack.gui.getCurViewscreen(true),'LEAVESCREEN')
 table.insert(acted,'cancelled an unanswered DFHack question')
elseif not focus:find('dwarfmode/Default',1,true) and focus:find('dwarfmode/',1,true) then
 require('gui').simulateInput(dfhack.gui.getDFViewscreen(true),'LEAVESCREEN')
 table.insert(acted,trade and 'closed the trade screen after its time' or 'closed '..focus)
end
-- The key alone does not always close the trade screen: close it outright.
if df.global.game.main_interface.trade.open then
 df.global.game.main_interface.trade.open=false
 table.insert(acted,'shut the trade screen')
end
df.global.pause_state=false
table.insert(acted,'resumed time')
if #s.log<50 then
 table.insert(s.log,{year=df.global.cur_year,tick=df.global.cur_year_tick,focus=focus,
  waited=math.floor((now-s.since)/1000),acted=table.concat(acted,', ')})
end
s.since=nil
