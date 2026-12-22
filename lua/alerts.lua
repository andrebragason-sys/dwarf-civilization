-- The buttons at the left edge of the screen (0.100.403): the game's own way to say "somebody waits for you". A player reads
-- them first; nobody here ever had, and for years every envoy went home unheard behind the one that says DIPLOMACY.
-- Reads only: the words shown there, and what the newest announcements behind ALERT were. `p`: save, site.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={focus=dfhack.gui.getCurFocus(true)[1],buttons={},alerts={}}
if out.focus:find('^dwarfmode/Default') then
 local _,h=dfhack.screen.getWindowSize()
 for y=3,math.min(h-1,40) do
  local l={} for x=0,17 do local t=dfhack.screen.readTile(x,y,false) local c=t and t.ch or 32 l[#l+1]=(c>=32 and c<127) and string.char(c) or ' ' end
  local s=table.concat(l):gsub('^%s+',''):gsub('%s+$','')
  if #s>=4 and s:match('^[A-Z][A-Z ]+$') then out.buttons[#out.buttons+1]=s end
 end
end
for _,id in ipairs(df.global.world.status.alert_button_announcement_id) do
 local r=df.report.find(id) if r then out.alerts[#out.alerts+1]={kind=df.announcement_type[r.type],text=dfhack.df2utf(r.text)} end
end
print('ALERTS_RESULT:'..json.encode(out))
