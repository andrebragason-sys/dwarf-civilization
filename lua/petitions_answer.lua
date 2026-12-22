-- Petitions answered on the game's own Petitions screen (0.100.217), as a player does: the game's Approve also makes
-- a visitor one of our civilization and records the agreement in history, which no data edit does (owner 2026-12-17
-- 22:34). `p.answers`: [{id, answer='accept'|'deny'}], in order. Runs only on the plain fortress view, fills the
-- screen's list from the petitions waiting (the game keeps the list from the last time it opened the screen), selects
-- each petition in turn and clicks Approve or Deny with a simulated mouse click, then closes the screen. The clicks
-- happen over the next frames; each outcome goes to _G.claude_petitions_ui[id] and the next day's petitions.lua
-- confirms it (verified on a live petition 2026-12-18 00:45: Deny took the rangers' guildhall off the list).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local gui=require('gui')
local pi=df.global.game.main_interface.petitions
local focus=dfhack.gui.getCurFocus(true)[1] or ''
local out={started=false,focus=focus}
_G.claude_petitions_ui=_G.claude_petitions_ui or {}
local done=_G.claude_petitions_ui
if pi.open or not focus:find('^dwarfmode/Default') then
 out.busy=true print('PETITIONS_ANSWER:'..json.encode(out)) return
end
local waiting={} for _,id in ipairs(df.global.plotinfo.petitions) do waiting[id]=true end
local queue={}
for _,a in ipairs(p.answers or {}) do if waiting[a.id] and (a.answer=='accept' or a.answer=='deny') then table.insert(queue,a) end end
out.queued=#queue
if #queue==0 then print('PETITIONS_ANSWER:'..json.encode(out)) return end
local function row_text(y,w) local line={} for x=0,w-1 do local t=dfhack.screen.readTile(x,y,false) local ch=t and t.ch or 32 if ch<32 or ch>126 then ch=32 end line[#line+1]=string.char(ch) end return table.concat(line) end
local function button(word)
 local w,h=dfhack.screen.getWindowSize()
 local asked=false
 for y=0,h-1 do local s=row_text(y,w) if s:find('Do you approve this request') then asked=true end
  local a,b=s:find('%f[%w]'..word..'%f[%W]') if a and asked then return math.floor((a+b-2)/2),y end end
end
local function click(x,y)
 local gps=df.global.gps local sw,sh=dfhack.screen.getWindowSize()
 local px,py=gps.screen_pixel_x or 1920,gps.screen_pixel_y or 1080
 gps.mouse_x=x gps.mouse_y=y
 gps.precise_mouse_x=math.floor((x+0.5)*px/sw) gps.precise_mouse_y=math.floor((y+0.5)*py/sh)
 gui.simulateInput(dfhack.gui.getCurViewscreen(true),'_MOUSE_L')
end
-- 0.100.412: the screen is opened by its own button at the left edge, as a player opens it: only then does the game look for the
-- official who hears petitions. Opened by hand it said "You do not have an official capable of handling these matters" to a
-- fort whose expedition leader stood ready, and two granted petitions waited unanswered.
local function open_button()
 local _,h=dfhack.screen.getWindowSize()
 for y=3,math.min(h-1,40) do
  local s=row_text(y,18) local a,b=s:find('PETITIONS?')
  if a then return math.floor((a+b-2)/2),y end
 end
end
local function still_waiting(id) for _,x in ipairs(df.global.plotinfo.petitions) do if x==id then return true end end return false end
local function fill(selected)
 pi.agreement_id:resize(0)
 for _,id in ipairs(df.global.plotinfo.petitions) do pi.agreement_id:insert('#',id) end
 pi.selected_agreement_id=selected
end
local i=0
local function next_one()
 i=i+1
 local a=queue[i]
 if not a then pi.open=false return end
 if not still_waiting(a.id) then done[tostring(a.id)]={result='gone before'} return next_one() end
 local bx,by=open_button()
 if bx then click(bx,by) end
 out.by_button=pi.open
 fill(a.id)
 pi.open=true
 dfhack.timeout(8,'frames',function()
  local word=a.answer=='accept' and 'Approve' or 'Deny'
  local x,y=button(word)
  if not x or pi.selected_agreement_id~=a.id then
   done[tostring(a.id)]={result=pi.have_responsible_person and 'no button' or 'no official',tick=df.global.cur_year_tick} pi.open=false return
  end
  click(x,y)
  dfhack.timeout(8,'frames',function()
   done[tostring(a.id)]={result=still_waiting(a.id) and 'still waiting' or (a.answer=='accept' and 'approved' or 'denied'),
                         tick=df.global.cur_year_tick}
   pi.open=false
   dfhack.timeout(4,'frames',next_one)
  end)
 end)
end
out.started=true
next_one()
print('PETITIONS_ANSWER:'..json.encode(out))
