-- Convictions on the game's own Justice screen (0.100.234), as a player convicts: the game itself then sets the
-- sentence and the officers carry it out. Until now the overseer only marked a confessed crime 'sentenced' in the
-- game's data (justice.lua 'convict'); no punishment was ever made (Brassvessels: 14 sentenced, 0 punished), and the
-- crimes witnesses named someone for, the vampire's ~50 among them, were never tried at all.
-- Verified by hand 2026-12-18 22:05: Justice (key D_JUSTICE) > a case > Convict > the suspect > "Confirm conviction"
-- (Enter) convicted Sigun Musarathel of disorderly conduct (25 witnesses) and the game sentenced him to prison.
--
-- p: {save, site, min_murder (2), min_other (3)}. Runs only on the plain fortress view. A living suspect is eligible
-- for a case when that many different witnesses name him (a murder: min_murder), or he confessed it himself. The
-- screen's cases are walked from the top; on each, Convict lists the suspects, most named first; the top one is
-- convicted only when he is an eligible suspect (matched by his name's consonants, as the screen shortens long names
-- by dropping vowels) with at least the witnesses asked. One conviction a run; the clicks happen over the next frames
-- and the outcome waits in _G.claude_justice_ui.last for the next run's receipt.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local gui=require('gui')
_G.claude_justice_ui=_G.claude_justice_ui or {}
local G=_G.claude_justice_ui
local out={started=false,previous=G.last}
G.last=nil
local focus=dfhack.gui.getCurFocus(true)[1] or ''
if G.busy and (df.global.cur_year_tick-(G.busy_tick or 0))%403200<1200 then out.busy='a run is under way' print('JUSTICE_UI:'..json.encode(out)) return end
if not focus:find('^dwarfmode/Default') then out.busy=focus print('JUSTICE_UI:'..json.encode(out)) return end
local MIN_MURDER,MIN_OTHER=p.min_murder or 2,p.min_other or 3
-- 0.100.247: the found out (vampires and the like) need only MIN_MURDER witnesses for any crime.
local UNFIT={} for _,id in ipairs(p.unfit or {}) do UNFIT[tonumber(id)]=true end
-- ...and those the game itself names so (its readable name ends "Trapper vampire" once the fort knows).
local function found_out(u)
 local n=dfhack.df2utf(dfhack.units.getReadableName(u)):gsub('%b""',''):lower()
 return n:find('vampire') or n:find('necromancer') or n:find('werebeast')
end

local function skel(s) s=(s or ''):lower():gsub('[^a-z]','') return (s:gsub('[aeiou]','')) end
local function plain_name(u)
 local n=dfhack.df2utf(dfhack.units.getReadableName(u)) n=n:gsub('%b""',''):gsub(',.*$','')
 return (n:gsub('%s+',' '):gsub('^ ',''):gsub(' $',''))
end
-- Eligible suspects: skeleton -> {id, name, need}
local eligible,count={},0
for _,c in ipairs(df.global.world.crimes.all) do
 if c.flags.needs_trial and not c.flags.sentenced then
  local by,confessed={},{}
  for _,x in ipairs(c.witnesses) do
   if x.accused_id and x.accused_id>=0 then
    if x.witness_id==x.accused_id then confessed[x.accused_id]=true
    else by[x.accused_id]=by[x.accused_id] or {} by[x.accused_id][x.witness_id]=true end
   end
  end
  local need=(df.crime_type[c.mode]=='Murder') and MIN_MURDER or MIN_OTHER
  local ids={} for id in pairs(by) do ids[id]=true end for id in pairs(confessed) do ids[id]=true end
  for id in pairs(ids) do
   local n=0 for _ in pairs(by[id] or {}) do n=n+1 end
   local u=df.unit.find(id)
   if u and not UNFIT[id] and found_out(u) then UNFIT[id]=true end
   if u and not dfhack.units.isDead(u) and dfhack.units.isActive(u) and (n>=need or (UNFIT[id] and n>=MIN_MURDER) or confessed[id]) then
    local k=skel(plain_name(u))
    if not eligible[k] then eligible[k]={id=id,name=plain_name(u),confessed={},unfit=UNFIT[id]} count=count+1 end
    if confessed[id] then eligible[k].confessed[c.id]=true end
   end
  end
 end
end
out.eligible=count
if count==0 then print('JUSTICE_UI:'..json.encode(out)) return end

local function row_text(y,x0,x1) local line={} for x=x0,x1 do local t=dfhack.screen.readTile(x,y,false) local ch=t and t.ch or 32 if ch<32 or ch>126 then ch=32 end line[#line+1]=string.char(ch) end return table.concat(line) end
local function K(k) gui.simulateInput(dfhack.gui.getCurViewscreen(true),k) end
local function click(x,y)
 local gps=df.global.gps local sw,sh=dfhack.screen.getWindowSize()
 local px,py=gps.screen_pixel_x or 1920,gps.screen_pixel_y or 1080
 gps.mouse_x=x gps.mouse_y=y
 gps.precise_mouse_x=math.floor((x+0.5)*px/sw) gps.precise_mouse_y=math.floor((y+0.5)*py/sh)
 gui.simulateInput(dfhack.gui.getCurViewscreen(true),'_MOUSE_L')
end
local function find_word(word,y0,y1,x0)
 local w,h=dfhack.screen.getWindowSize()
 for y=y0,math.min(y1,h-1) do local s=row_text(y,0,w-1) local a,b=s:find(word,x0 or 1,true) if a then return math.floor((a+b-2)/2),y end end
end
local function close_all()
 for i=1,4 do if not (dfhack.gui.getCurFocus(true)[1] or ''):find('^dwarfmode/Default') then K('LEAVESCREEN') end end
 G.busy=nil
end
local function finish(res) G.last=res close_all() end
local sentenced_before={} for _,c in ipairs(df.global.world.crimes.all) do if c.flags.sentenced then sentenced_before[c.id]=true end end

G.busy=true G.busy_tick=df.global.cur_year_tick
-- 0.100.234b: the Open cases tab holds only the newest cases; most named crimes have gone to Cold cases, a long list.
-- Both tabs are walked, scrolled with the list's own arrow (one case a click). From a suspect list, clicking the next
-- case goes straight back to the case list (leaving the suspect list with Escape closes the whole screen).
local TABS={'Open cases','Cold cases'}
local tab_i,rows,idx,page_sig=0,{},0,nil
local checked,MAX_CHECK=0,150
local tried={}
local W,H=dfhack.screen.getWindowSize()
local start_tab,begin_page,next_row
local function convict_here(title,ry)
 local wit=tonumber(row_text(12,82,W-1):match('(%d+) witness')) or 0
 local line=row_text(13,82,W-1)
 local nx=line:find('%S')
 local shown=(line:match('^%s*(.-),') or ''):gsub('%s+$','')
 local e=eligible[skel(shown)]
 local need=(title:find('^Murder') or (e and e.unfit)) and MIN_MURDER or MIN_OTHER
 if not e or (wit<need and not next(e.confessed)) then
  if #tried<40 then tried[#tried+1]=string.format('%s: %s (%d witnesses)',title,shown,wit) end
  return next_row()
 end
 click(82+(nx or 10)+2,13)
 dfhack.timeout(8,'frames',function()
  -- DFHack's confirm tool usually asks "Confirm conviction" (answered with Enter); without it the click convicts at once
  -- (the vampire, 2026-12-18 23:21: sentenced with no box shown).
  local asked=(dfhack.gui.getCurFocus(true)[1] or ''):find('MessageBox')
  if asked then K('SELECT') end
  dfhack.timeout(60,'frames',function()   -- the game records the sentence some frames after the click
   local res={result='convicted',title=title,name=e.name,unit=e.id,witnesses=wit,tab=TABS[tab_i],checked=checked,
              tick=df.global.cur_year_tick,year=df.global.cur_year}
   res.sentenced=0
   for _,c in ipairs(df.global.world.crimes.all) do
    if c.flags.sentenced and not sentenced_before[c.id] then
     res.sentenced=res.sentenced+1
     res.crime=c.id res.crime_kind=df.crime_type[c.mode]
     res.prison=c.punishment.prison_time res.hammer=c.punishment.hammerstrikes
     pcall(function() res.beating=c.punishment.flags.beating end)
     pcall(function() res.death=c.punishment.flags.death_sentence end)
    end
   end
   res.punishments=#df.global.plotinfo.punishments
   if not res.crime and not asked then res.result='no confirmation' end
   finish(res)
  end)
 end)
end
next_row=function()
 idx=idx+1
 if idx>#rows then
  -- back to the case list (click the last case), then scroll a page down
  click(20,rows[#rows].y)
  return dfhack.timeout(6,'frames',function()
   for i=1,#rows do click(83,H-6) end
   dfhack.timeout(6,'frames',begin_page)
  end)
 end
 checked=checked+1
 if checked>MAX_CHECK then return finish({result='no case matched',checked=checked,tried=tried,tick=df.global.cur_year_tick}) end
 local r=rows[idx]
 click(20,r.y)
 dfhack.timeout(6,'frames',function()
  local cx,cy=find_word('Convict',10,16,82)
  if not cx then if #tried<40 then tried[#tried+1]=r.title..': no Convict button' end return next_row() end
  click(cx,cy)
  dfhack.timeout(8,'frames',function()
   if not (dfhack.gui.getCurFocus(true)[1] or ''):find('Convicting') then
    if #tried<40 then tried[#tried+1]=r.title..': no suspect list' end
    return next_row()
   end
   convict_here(r.title,r.y)
  end)
 end)
end
begin_page=function()
 if not (dfhack.gui.getCurFocus(true)[1] or ''):find('JUSTICE') then return finish({result='lost the screen',focus=dfhack.gui.getCurFocus(true)[1],tried=tried}) end
 rows={}
 for y=11,H-7,3 do
  local t=row_text(y,5,80):gsub('^%s+',''):gsub('%s+$','')
  if t=='' then break end
  rows[#rows+1]={y=y,title=t}
 end
 local sig={} for _,r in ipairs(rows) do sig[#sig+1]=r.title end
 sig=table.concat(sig,'|')
 if #rows==0 or sig==page_sig then return start_tab() end
 page_sig=sig idx=0
 next_row()
end
start_tab=function()
 tab_i=tab_i+1
 if tab_i>#TABS then return finish({result='no case matched',checked=checked,tried=tried,tick=df.global.cur_year_tick}) end
 local x,y=find_word(TABS[tab_i],5,9)
 if not x then return start_tab() end
 click(x,y) page_sig=nil
 dfhack.timeout(8,'frames',begin_page)
end

K('D_JUSTICE')
dfhack.timeout(10,'frames',function()
 if not (dfhack.gui.getCurFocus(true)[1] or ''):find('JUSTICE') then G.busy=nil G.last={result='justice screen did not open'} return end
 if find_word("Don't show again",0,66) then K('SELECT') end   -- the screen's first-time help
 dfhack.timeout(8,'frames',start_tab)
end)
out.started=true
print('JUSTICE_UI:'..json.encode(out))
