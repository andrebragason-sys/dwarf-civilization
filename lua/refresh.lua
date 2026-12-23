-- Save, quit to the title and load the same save again (0.100.361; owner 2026-12-22 00:27 "I say yes, if it is possible",
-- to the question whether the harness may save and reload by itself when the dead clouds pile up: only a reload empties
-- the game's flow list, 51,854 dead flows held the game silent for half an hour at a time).
-- One phase a call, because a save or a load blocks the game: `p.phase`:
--   check   is it a quiet moment? (no civ alert, no siege or ambush, no strange mood, no autosave running)
--   quit    open the game's own menu, click 'Save and return to title menu', then 'Save to this timeline' (the game saves
--           over the save in use, then shows the title screen)
--   title   at the title: click the 'Continue' choice the screen shows (never set the screen's fields by hand)
--   read    the text on the screen, row by row
--   click   click the text p.text where the screen shows it
--   world   click the p.n-th world row of p.save's world (or say the save list is already shown)
--   pick    click the 'Active save' row (the one 'Save to this timeline' just wrote), else the save whose folder is p.save
--   back    leave a world's save list
--   status  where we are: the screen, whether a map is loaded, the site, flows, paused
-- Result: REFRESH_RESULT {phase, ok, why, focus, ...}.
local json=require('json')
local gui=require('gui')
local out={phase=p.phase,ok=false}
local function focus() return dfhack.gui.getCurFocus(true)[1] end
out.focus=focus()
local function row_text(y,w) local line={} for x=0,w-1 do local t=dfhack.screen.readTile(x,y,false) local ch=t and t.ch or 32 if ch<32 or ch>126 then ch=32 end line[#line+1]=string.char(ch) end return table.concat(line) end
local function find(word)
 local w,h=dfhack.screen.getWindowSize()
 for y=0,h-1 do local s=row_text(y,w) local a,b=s:find(word,1,true) if a then return math.floor((a+b-2)/2),y,s end end
end
local function click(x,y,screen)
 local gps=df.global.gps local sw,sh=dfhack.screen.getWindowSize()
 local px,py=gps.screen_pixel_x or 1920,gps.screen_pixel_y or 1080
 gps.mouse_x=x gps.mouse_y=y
 gps.precise_mouse_x=math.floor((x+0.5)*px/sw) gps.precise_mouse_y=math.floor((y+0.5)*py/sh)
 gui.simulateInput(screen or dfhack.gui.getCurViewscreen(true),'_MOUSE_L')
end
-- 0.100.453: where to save. With a copy of the fort in another folder the game does not offer 'Save to this timeline' but asks
-- which folder ('Save to timeline folder: region10'): the game's own (regionN), never a copy somebody named. At Hallcages the
-- question was not known, the menu was closed, and the harness waited 26 minutes for a title that did not come.
local function save_choice()
 local x,y=find('Save to this timeline') if x then return x,y end
 local w,h=dfhack.screen.getWindowSize()
 for y=0,h-1 do local s=row_text(y,w) local a,b,name=s:find('Save to timeline folder: (region%d+)%s') if a then return math.floor((a+b-2)/2),y,name end end
end
local function done() print('REFRESH_RESULT:'..json.encode(out)) end
if p.phase=='status' then
 out.ok=true
 out.map=dfhack.isMapLoaded()
 if out.map then
  out.site=df.global.plotinfo.site_id out.save=df.global.world.cur_savegame.save_dir
  out.flows=#df.global.flows out.paused=df.global.pause_state out.tick=df.global.cur_year_tick out.at=df.global.cur_year*403200+df.global.cur_year_tick
  out.autosave=df.global.plotinfo.main.autosave_request
 end
 return done()
end
if p.phase=='check' then
 if not dfhack.isMapLoaded() then out.why='no map' return done() end
 local why={}
 if df.global.plotinfo.alerts.civ_alert_idx~=0 then table.insert(why,'civilian alert') end
 if df.global.plotinfo.main.autosave_request then table.insert(why,'an autosave is running') end
 local moods,foes=0,0
 out.foes={}
 for _,u in ipairs(df.global.world.units.active) do
  if dfhack.units.isActive(u) and not dfhack.units.isDead(u) then
   if dfhack.units.isCitizen(u) and u.mood>=0 and u.mood<=df.mood_type.Possessed then moods=moods+1 end
   if dfhack.units.isInvader and dfhack.units.isInvader(u) and not u.flags1.caged and not u.flags1.chained then foes=foes+1 local r=df.creature_raw.find(u.race) table.insert(out.foes,{id=u.id,race=r and r.creature_id,x=u.pos.x,y=u.pos.y,z=u.pos.z}) end
  end
 end
 if moods>0 then table.insert(why,moods..' strange moods') end
 if foes>0 then table.insert(why,foes..' invaders on the map') end
 out.flows=#df.global.flows
 out.why=table.concat(why,'; ')
 out.at=df.global.cur_year*403200+df.global.cur_year_tick
 out.ok=#why==0
 return done()
end
if p.phase=='where' then
 local x,y,name=save_choice() out.folder=name
 if x then click(x,y) out.ok=true else out.why='no known place to save in the menu' end
 return done()
end
if p.phase=='quit' then
 if not out.focus:find('^dwarfmode/Default') then out.why='not on the fort screen' return done() end
 local mi=df.global.game.main_interface
 -- Press the game's own menu key: setting mi.options.open by hand opens an empty menu (its choices are filled in by
 -- the key), so nothing could be found to click (08:15, 2026-12-22).
 gui.simulateInput(dfhack.gui.getCurViewscreen(true),'OPTIONS')
 dfhack.timeout(10,'frames',function()
  local x,y=find('Save and return to title')
  if not x then mi.options.open=false print('REFRESH_LATE:'..json.encode({phase='quit',clicked=false})) return end
  click(x,y)
  -- The game then asks where to save: 'Save to this timeline' (its recommended choice) saves over the save in use.
  dfhack.timeout(10,'frames',function()
   local x2,y2=save_choice()
   if not x2 then mi.options.open=false print('REFRESH_LATE:'..json.encode({phase='quit',saved=false})) return end
   click(x2,y2)
   print('REFRESH_LATE:'..json.encode({phase='quit',saved=true}))
  end)
 end)
 out.ok=true out.why='menu key pressed; Save and return to title clicked in 10 frames'
 return done()
end
-- 0.100.431: out of a fort that was loaded from too old a save, without writing anything: the game asks once more.
if p.phase=='leave' then
 if not out.focus:find('^dwarfmode') then out.why='not in a fort' return done() end
 if not find('Really quit without saving') then
  if not find('Quit without saving') then gui.simulateInput(dfhack.gui.getCurViewscreen(true),'OPTIONS') out.why='menu key pressed' return done() end
  local x,y=find('Quit without saving') click(x,y) out.why='asked' return done()
 end
 local w,h=dfhack.screen.getWindowSize()
 for y=0,h-1 do local a,b=row_text(y,w):find('Quit%s+Cancel') if a then click(a+1,y) out.ok=true return done() end end
 out.why='no answer to click' return done()
end
if p.phase=='read' then
 local w,h=dfhack.screen.getWindowSize() out.rows={}
 for y=0,h-1 do local r=row_text(y,w):gsub('%s+$','') if #r>0 then table.insert(out.rows,y..': '..r) end end
 out.ok=true return done()
end
if p.phase=='title' then
 -- Only click what the screen shows. Setting the title screen's mode and choice by hand and sending SELECT before the
 -- save list had loaded crashed the game at 01:28 on 2026-12-22 (access violation, no Lua on the stack).
 local t=dfhack.gui.getViewscreenByType(df.viewscreen_titlest,0)
 if not t then out.why='not at the title screen' return done() end
 out.games=#t.savegame_header_game
 for _,word in ipairs({'Continue active game','Continue playing','Continue'}) do
  local x,y,line=find(word)
  if x then click(x,y,t) out.ok=true out.x=x out.y=y out.line=line return done() end
 end
 out.why='no Continue choice on the screen yet'
 return done()
end
if p.phase=='click' then
 local x,y,line=find(p.text or '')
 if not p.text or not x then out.why='the text is not on the screen' return done() end
 click(x,y) out.ok=true out.x=x out.y=y out.line=line return done()
end
-- The save's world: the title lists worlds by name, and several worlds can share a name (Intelligent Arc three times), so
-- the driver tries the rows of that name in turn (p.n), and 'back' leaves a world's save list that did not hold p.save.
local function title() return dfhack.gui.getViewscreenByType(df.viewscreen_titlest,0) end
local function world_of(t,save)
 for _,h in ipairs(t.savegame_header) do if h.filename_noext==save then return h.world_name end end
end
local function folder_row(save)
 local w,h=dfhack.screen.getWindowSize()
 for y=0,h-1 do
  local s=row_text(y,w) local a,b=s:find('Folder: '..save,1,true)
  if a and (b==#s or s:sub(b+1,b+1)==' ') and not s:find('World: ',1,true) then return y,s end
 end
end
if p.phase=='world' then
 local t=title()
 if not t then out.why='not at the title screen' return done() end
 if (find('Active save') or folder_row(p.save)) and not find('World: ',1) then out.ok=true out.already=true return done() end
 local name=world_of(t,p.save)
 if not name then out.why='the save is not in the list' return done() end
 out.world=name
 local w,h=dfhack.screen.getWindowSize() local rows={}
 for y=0,h-1 do local s=row_text(y,w) local a,b=s:find('World: '..name..',',1,true) if a then table.insert(rows,{x=math.floor((a+b-2)/2),y=y}) end end
 out.rows=#rows
 local r=rows[p.n or 1]
 if not r then out.why='no more worlds' return done() end
 click(r.x,r.y,t) out.ok=true out.x=r.x out.y=r.y
 return done()
end
if p.phase=='pick' then
 local t=title()
 if not t then out.why='not at the title screen' return done() end
 -- 'Save to this timeline' writes the timeline's active save (region10 on 2026-12-22), not the autosave folder the game
 -- was playing from, so the row marked 'Active save' is the one just written; the test reload at 08:23 picked the
 -- autosave by its folder and lost the minutes since that autosave.
 -- Only this fort's active save: another world of the same name keeps an active save of its own fort.
 local fort
 for _,h in ipairs(t.savegame_header) do if h.filename_noext==p.save then fort=h.fort_name end end
 local w,h=dfhack.screen.getWindowSize()
 if not p.folder then for y=0,h-1 do
  local s=row_text(y,w) local a,b=s:find('Active save',1,true)
  if a and fort and s:find(fort,1,true) then
   local x=math.floor((a+b-2)/2) click(x,y,t) out.ok=true out.x=x out.y=y out.line=s out.active=true return done()
  end
 end
 end
 local y=folder_row(p.save)
 if not y then out.why='the save is not on the screen' return done() end
 local w=dfhack.screen.getWindowSize()
 local s=row_text(y-1,w)
 local a,b=s:find(p.fort or 'Fortress',1,true)
 if not a then a,b=s:find('%S.*%S') end
 if not a then out.why='no save row above the folder' return done() end
 local x=math.floor((a+b-2)/2)
 click(x,y-1,t)
 out.ok=true out.x=x out.y=y-1 out.line=s
 return done()
end
if p.phase=='back' then
 local t=title()
 if not t then out.why='not at the title screen' return done() end
 gui.simulateInput(t,'LEAVESCREEN') out.ok=true return done()
end
out.why='unknown phase'
done()
