-- Native game-menu observation and bounded administrator controls.
-- Appointments require an explicit execution gate; arbitrary clicks are unavailable.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end
local json=require('json')
local function observe()
 local w,h=dfhack.screen.getWindowSize()
 if w<1 or h<1 or w>240 or h>120 then error('Unsupported interface dimensions') end
 local lines={};local unreadable=0
 for y=0,h-1 do
  local row=''
  for x=0,w-1 do
   local pen=dfhack.screen.readTile(x,y)
   if not pen then unreadable=unreadable+1 end
   local ch=pen and pen.ch or 32
   row=row..(ch>=32 and ch<=255 and dfhack.df2utf(string.char(ch)) or ' ')
  end
  row=row:gsub('%s+$','')
  if row:match('%S') then table.insert(lines,{y=y,text=row}) end
 end
 local focus=dfhack.gui.getCurFocus();local controls={};local administrator={candidates={}}
 local holders={MANAGER={},BOOKKEEPER={},MILITIA_COMMANDER={}}
 for role,ids in pairs(holders) do for _,u in ipairs(dfhack.units.getUnitsByNobleRole(role)) do table.insert(ids,u.id) end end
 local chooser=false;for _,f in ipairs(focus) do if f=='dwarfmode/Info/ADMINISTRATORS/Candidates' then chooser=true end end
 if chooser then
  local a=df.global.game.main_interface.info.administrators
  if a.choosing_candidate and a.candidate_noblelist_ind>=0 and a.candidate_noblelist_ind<#a.noblelist then
   local n=a.noblelist[a.candidate_noblelist_ind]
   administrator.role=n.ep and n.ep.code or nil
   administrator.entity_id=n.enid
   for _,c in ipairs(a.candidate) do if c.un then
    local name=dfhack.units.getReadableName(c.un,true);local match;local count=0
    for _,line in ipairs(lines) do
     local text=dfhack.utf2df(line.text);local at=text:find(name,1,true)
     if at then count=count+1;match={x=at,y=line.y,
      skills=dfhack.df2utf(text:sub(at+#name):match('^%s*(.-)%s*$'))} end
    end
    if count==1 then table.insert(administrator.candidates,{unit_id=c.un.id,name=dfhack.df2utf(name),
     native_value=c.value,skill_evidence=match.skills,x=match.x,y=match.y}) end
   end end
  end
 end
 for _,line in ipairs(lines) do
  local text=dfhack.utf2df(line.text)
  for _,label in ipairs({'Manager','Bookkeeper','Militia commander'}) do
   if text:match('^%s*'..label..'%s+VACANT%s*$') then
    -- Supported premium layout: the four-tile plus button precedes VACANT.
    -- Validate its native graphical strip; never click the noninteractive text.
    local start=text:find('VACANT',1,true);local cx=start-11;local strip={};local valid=cx>=2
    for dx=-2,1 do
     local pen=dfhack.screen.readTile(cx+dx,line.y)
     if not pen or pen.ch~=0 or not pen.tile or pen.tile<=0 then valid=false
     else table.insert(strip,pen.tile) end
    end
    if #strip~=4 or strip[2]~=strip[1]+1 or strip[3]~=strip[2]+1 or strip[4]~=strip[3]+1 then valid=false end
    if valid then table.insert(controls,{label=label,x=cx,y=line.y,strip=strip}) end
   end
  end
 end
 return {width=w,height=h,lines=lines,focus=focus,controls=controls,administrator=administrator,appointments=holders,unreadable_tiles=unreadable,
  paused=df.global.pause_state,signature=json.encode({width=w,height=h,lines=lines,focus=focus,controls=controls,administrator=administrator,appointments=holders})}
end
local before=observe()
local function emit(value) print('GAME_UI_RESULT:'..json.encode(value)) end
if p.mode=='inspect' then emit(before);return end
if p.mode~='navigate' and p.mode~='appoint' then error('Unknown UI mode') end
if not before.paused then emit({status='blocked',reason='Menu navigation requires paused game'});return end
if p.expected_signature~=before.signature then emit({status='blocked',reason='Interface changed since observation'});return end
local expected=(p.mode=='appoint' or p.action=='close_candidates') and 'dwarfmode/Info/ADMINISTRATORS/Candidates' or p.action=='dismiss_help' and 'dwarfmode/Help' or p.action=='open_administrators' and 'dwarfmode/Default' or 'dwarfmode/Info/ADMINISTRATORS/Default'
local matches=false;for _,f in ipairs(before.focus) do if f==expected then matches=true end end
if not matches or (p.action~='dismiss_help' and #before.focus~=1) then emit({status='blocked',reason='Unexpected game window or overlay'});return end
if p.mode=='appoint' then
 if p.allow_appointments~=true then emit({status='blocked',reason='Appointment execution is disabled'});return end
 if (p.role~='MANAGER' and p.role~='BOOKKEEPER' and p.role~='MILITIA_COMMANDER') or before.administrator.role~=p.role then
  emit({status='blocked',reason='Wrong administrator role chooser'});return end
 if #before.appointments[p.role]>0 then emit({status='blocked',reason='Role is already occupied'});return end
 local citizen=false;for _,u in ipairs(dfhack.units.getCitizens(true,true)) do if u.id==p.unit_id then citizen=true;break end end
 local target;for _,c in ipairs(before.administrator.candidates) do if c.unit_id==p.unit_id then target=c end end
 if not citizen or not target then emit({status='blocked',reason='Unit is not a visible living citizen candidate'});return end
 if p.role=='MILITIA_COMMANDER' then
  local m=military_before
  if not m or not m.paused or m.drink<math.max(30,m.citizens*10) or math.min(m.adults,m.citizens)<8 then
   emit({status='blocked',reason='Commander workforce/drink prerequisites unmet'});return
  end
  local eligible=false;local count=0
  for _,u in ipairs(m.candidates) do if u.id==p.unit_id then eligible=true end end
  for _,s in ipairs(m.squads) do
   if s.membership_unresolved then emit({status='blocked',reason='Unresolved military roster'});return end
   count=count+#s.members
  end
  for _,a in ipairs(m.command_assignments) do if a.role=='MILITIA_COMMANDER' and a.squad_id>=0 then
   local safe=false
   for _,s in ipairs(m.squads) do
    if s.id==a.squad_id and #s.members==0 and s.direct_orders==0 and s.schedule_known and #s.training_months==0 then safe=true end
   end
   if not safe then emit({status='blocked',reason='Existing command squad is not empty and off duty'});return end
  end end
  if not eligible or count+1>math.floor(math.min(m.adults,m.citizens)/4) then
   emit({status='blocked',reason='Commander candidate is protected, assigned or exceeds civilian reserve'});return
  end
 end
 local oldx,oldy=df.global.gps.mouse_x,df.global.gps.mouse_y
 df.global.gps.mouse_x=target.x;df.global.gps.mouse_y=target.y
 require('gui').simulateInput(dfhack.gui.getDFViewscreen(true),{_MOUSE_L=true})
 df.global.gps.mouse_x=oldx;df.global.gps.mouse_y=oldy
 local assigned=dfhack.units.getUnitsByNobleRole(p.role)
 emit({status=#assigned==1 and assigned[1].id==p.unit_id and 'verified' or 'uncertain',role=p.role,unit_id=p.unit_id});return
end
local key
if p.action=='open_administrators' then key='D_NOBLES'
elseif p.action=='close_administrators' or p.action=='close_candidates' then key='LEAVESCREEN'
elseif p.action=='view_manager_candidates' or p.action=='view_bookkeeper_candidates' or p.action=='view_commander_candidates' then
 local label=p.action=='view_manager_candidates' and 'Manager' or p.action=='view_bookkeeper_candidates' and 'Bookkeeper' or 'Militia commander'
 local role=p.action=='view_manager_candidates' and 'MANAGER' or p.action=='view_bookkeeper_candidates' and 'BOOKKEEPER' or 'MILITIA_COMMANDER'
 if #dfhack.units.getUnitsByNobleRole(role)>0 then emit({status='blocked',reason='Administrator role is already occupied'});return end
 local target
 for _,control in ipairs(before.controls) do
  if control.label==label then
   if target then emit({status='blocked',reason='Ambiguous vacant role row'});return end
   target=control
  end
 end
 if not target then emit({status='blocked',reason='No unique vacant role row'});return end
 local oldx,oldy=df.global.gps.mouse_x,df.global.gps.mouse_y
 df.global.gps.mouse_x=target.x;df.global.gps.mouse_y=target.y
 require('gui').simulateInput(dfhack.gui.getDFViewscreen(true),{_MOUSE_L=true})
 df.global.gps.mouse_x=oldx;df.global.gps.mouse_y=oldy
 emit({status='input_sent',action=p.action,verification='Observe candidate chooser; no candidate selected'});return
elseif p.action=='dismiss_help' then
 local target
 for _,line in ipairs(before.lines) do
  local text=dfhack.utf2df(line.text)
  if text:match('^%s*Okay%s*$') then
   if target then emit({status='blocked',reason='Ambiguous help button'});return end
   local start=text:find('Okay',1,true);target={x=start,y=line.y}
  end
 end
 if not target then emit({status='blocked',reason='No exact Okay button in help overlay'});return end
 local oldx,oldy=df.global.gps.mouse_x,df.global.gps.mouse_y
 df.global.gps.mouse_x=target.x;df.global.gps.mouse_y=target.y
 require('gui').simulateInput(dfhack.gui.getDFViewscreen(true),{_MOUSE_L=true})
 df.global.gps.mouse_x=oldx;df.global.gps.mouse_y=oldy
 emit({status='input_sent',action=p.action,verification='Observe the next frame to verify help dismissal'});return
else error('Unsupported UI action') end
require('gui').simulateInput(dfhack.gui.getDFViewscreen(true),key)
emit({status='input_sent',action=p.action,verification='Read the next rendered frame; input receipt is not a verified transition'})
