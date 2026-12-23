-- World missions through the world screen (0.100.292; the owner, 2026-12-19: send squads beyond the one or two kept
-- home on every kind of mission; 2026-12-20 10:43: "implement the rest based on your best guess + the information you
-- can find online"). The steps a player takes (DF wiki, "Raid"): open the world screen, click a site, Attack, pick the
-- mission's kind, click the squads; the mission sets out when the game runs. A click on a site cannot be made through
-- DFHack (the map takes no simulated clicks), so the site is focused as the click would (focus_site, the site's world
-- tile and the panel's statuses, Attack and Diplomacy shown, as the game shows them for a site at war); every other
-- step is a click on the game's own buttons. `p`: save, site, mode, and per mode: target (site id), x, y, squads.
--   open   - world screen, site panel (world/NEW_MISSION)      read  - the screen's text lines
--   click  - a left click at cell x,y                         clear - squad orders taken off p.squads (an undo)
-- Never reads vs.new_mission deeper than its 26 statuses, and never walks the viewscreen (a dump crashed the game).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local gui=require('gui')
local out={mode=p.mode}
local function focus() return dfhack.gui.getCurFocus(true)[1] or '' end
local function world_vs()
 local vs=dfhack.gui.getCurViewscreen(true)
 while vs and not df.viewscreen_worldst:is_instance(vs) do vs=vs.parent end
 return vs
end
if p.mode=='open' then
 if focus():find('^dwarfmode/Default') then gui.simulateInput(dfhack.gui.getCurViewscreen(true),'D_WORLD') end
 local vs=world_vs()
 local site=df.world_site.find(p.target or -1)
 if not vs then out.error='no world screen: '..focus()
 elseif not site then out.error='no such site'
 else
  vs.focus_site=site;vs.focus_ax=site.pos.x;vs.focus_ay=site.pos.y
  for i=0,25 do vs.new_mission[i]=df.world_new_mission_type.NOT_DISPLAYED end
  vs.new_mission[2]=df.world_new_mission_type.OKAY      -- Attack
  vs.new_mission[25]=df.world_new_mission_type.OKAY     -- Diplomacy
  vs.view_mode=8
  out.site=dfhack.df2utf(dfhack.translation.translateName(site.name,true))
 end
elseif p.mode=='read' then
 local w,h=dfhack.screen.getWindowSize()
 out.lines={}
 for y=0,h-1 do local line={} for x=0,w-1 do local t=dfhack.screen.readTile(x,y,false) local ch=t and t.ch or 32 if ch<32 or ch>126 then ch=32 end line[#line+1]=string.char(ch) end
  local s=table.concat(line):gsub('%s+$','') if s:find('%a%a') then out.lines[#out.lines+1]={y=y,text=s} end end
 out.squads={};out.busy={}
 for _,id in ipairs(p.squads or {}) do local sq=df.squad.find(id) if sq then
  out.squads[tostring(id)]=dfhack.df2utf(dfhack.translation.translateName(sq.name,true))
  out.busy[tostring(id)]=#sq.orders   -- 0.100.294: a squad with orders (a mission already) is not sent again
 end end
elseif p.mode=='click' then
 local vs=dfhack.gui.getCurViewscreen(true)
 local gps=df.global.gps local sw,sh=dfhack.screen.getWindowSize()
 local px,py=gps.screen_pixel_x or 1920,gps.screen_pixel_y or 1080
 gps.mouse_x=p.x gps.mouse_y=p.y gps.precise_mouse_x=math.floor((p.x+0.5)*px/sw) gps.precise_mouse_y=math.floor((p.y+0.5)*py/sh)
 gui.simulateInput(vs,'_MOUSE_L')
elseif p.mode=='join' then
 -- 0.100.474: the screen of a recovery or a rescue heeds no click on a squad. What a click writes down for any other mission (read at
 -- Hallcages, field by field, 2026-12-23): the squad's number in the draft, and an order for the squad that names the draft.
 local vs=world_vs() local c=vs and vs.selected_ac>=0 and vs.selected_ac<#vs.army_controller and vs.army_controller[vs.selected_ac] or nil
 local goal=c and df.army_controller_goal_type[c.goal] out.joined={}
 if goal~='RECOVER_ARTIFACT' and goal~='RESCUE_HF' then out.error='no such draft open: '..tostring(goal)
 elseif #c.assigned_squads>0 then out.error='the draft has squads already'
 else for _,id in ipairs(p.squads or {}) do local sq=df.squad.find(id)
  if sq and sq.entity_id==df.global.plotinfo.group_id and #sq.orders==0 then
   local o if goal=='RECOVER_ARTIFACT' then o=df.squad_order_retrieve_artifactst:new() o.artifact_id=c.data.goal_recover_artifact.artifact_id
   else o=df.squad_order_rescue_hfst:new() o.rescue_hf=c.data.goal_rescue_hf.hfid end
   o.origin_army_controller=c.id o.issuer_hf=-1 o.recipient_hf=-1 o.year=df.global.cur_year o.year_tick=df.global.cur_year_tick
   o.exit_point.x=-30000 o.exit_point.y=-30000 o.exit_point.z=-30000
   sq.orders:insert('#',o) c.assigned_squads:insert('#',id) out.joined[#out.joined+1]=id end end end
elseif p.mode=='leave' then       -- the undo of 'join': the squads' numbers taken out of the draft again
 local vs=world_vs() local c=vs and vs.selected_ac>=0 and vs.selected_ac<#vs.army_controller and vs.army_controller[vs.selected_ac] or nil
 if c and (df.army_controller_goal_type[c.goal]=='RECOVER_ARTIFACT' or df.army_controller_goal_type[c.goal]=='RESCUE_HF') then
  for i=#c.assigned_squads-1,0,-1 do for _,id in ipairs(p.squads or {}) do if c.assigned_squads[i]==id then c.assigned_squads:erase(i) break end end end end
elseif p.mode=='look' then        -- 0.100.478: where the squads are: how many of each still live, how many of them are on the map, and their orders
 out.at={} out.reports={}
 local M=df.global.world.status.mission_reports    -- 0.100.482: what the game itself tells of a mission: its title and when it was written
 for i=math.max(0,#M-20),#M-1 do out.reports[#out.reports+1]={title=dfhack.df2utf(M[i].title),year=M[i].year,tick=M[i].year_tick} end
 for _,id in ipairs(p.squads or {}) do local sq=df.squad.find(id) if sq then local alive,home=0,0
  for i=0,#sq.positions-1 do local hf=sq.positions[i].occupant local h=hf>=0 and df.historical_figure.find(hf) or nil
   if h and h.died_year<0 then alive=alive+1 local u=df.unit.find(h.unit_id)
    -- 0.100.481: those who marched off stay on the map's edge in the unit list; what tells is the army they belong to.
    local w=h.info and h.info.whereabouts if u and dfhack.units.isActive(u) and not (w and w.army_id>=0) then home=home+1 end end end
  out.at[tostring(id)]={alive=alive,home=home,orders=#sq.orders} end end
elseif p.mode=='clear' then
 out.cleared={}
 for _,id in ipairs(p.squads or {}) do
  local sq=df.squad.find(id)
  if sq then
   for i=#sq.orders-1,0,-1 do local o=sq.orders[i] sq.orders:erase(i) o:delete() out.cleared[#out.cleared+1]=id end
  end
 end
end
out.focus=focus()
print('WORLD_UI_RESULT:'..json.encode(out))
