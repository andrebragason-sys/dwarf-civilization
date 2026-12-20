-- Read-only: the game's combat reports since report p.after, as logged by the fort's citizens, for the Battles
-- page (fortress_almanac; a player's wish, 2026-12-20: to read an old fight report again). Never changes the game.
-- Each report comes with its continuation lines and the citizens who logged it; sparring and hunting are left out.
-- `p` (save, site, after) is supplied by the Python wrapper.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local after=p.after or -1
local found,who={},{}
local newest=after
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local log=u.reports.log.Combat
 for i=#log-1,0,-1 do
  local id=log[i]
  if id<=after then break end
  found[id]=true
  who[id]=who[id] or {}
  table.insert(who[id],u.id)
 end
end
local reports=df.global.world.status.reports
local oldest=#reports>0 and reports[0].id or 0  -- Older reports are gone from the game's list.
local ids={}
for id,_ in pairs(found) do if id>=oldest then table.insert(ids,id) end end
table.sort(ids)
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,reports={}}
for n,id in ipairs(ids) do
 if n>1500 then break end
 local r=df.report.find(id)
 if r then
  local text=dfhack.df2utf(r.text)
  -- Continuation lines follow the report in the list.
  local at=nil
  pcall(function() local _,ok,i=require('utils').binsearch(reports,id,'id') if ok then at=i end end)
  if at then
   local k=at+1
   while k<#reports and reports[k].flags.continuation do text=text..' '..dfhack.df2utf(reports[k].text) k=k+1 end
  end
  table.insert(out.reports,{id=id,year=r.year,tick=r.time,type=try(function() return df.announcement_type[r.type] end),
   text=(text:gsub('\15','')),who=who[id],x=r.pos.x,y=r.pos.y,z=r.pos.z})
  if id>newest then newest=id end
 end
end
out.newest=newest
print('BATTLE_RESULT:'..require('json').encode(out))
