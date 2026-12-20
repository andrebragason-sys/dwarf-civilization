-- Read-only: who each citizen counts as a friend or holds a grudge against, from the game's own
-- record of how one dwarf feels about another (love, trust, respect, fear, and how often they met).
-- For the dwarves' pages on the site (owner, 2026-12-08: "family and friends"). Never changes the game.
-- Fair play: only citizens and the people they know; nothing about anyone's curse or secret.
-- `p` (save, site) is supplied by the Python wrapper.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local function native(n) return dfhack.df2utf(dfhack.translation.translateName(n)) end
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,people={}}
local here={}
local citizens=dfhack.units.getCitizens(true,true)
for _,u in ipairs(citizens) do if u.hist_figure_id~=-1 then here[u.hist_figure_id]=u.id end end
for _,u in ipairs(citizens) do
 local hf=try(df.historical_figure.find,u.hist_figure_id)
 local vis=try(function() return hf.info.relationships.hf_visual end)
 if vis then
  local friends,grudges={},{}
  for j=0,#vis-1 do
   local e=vis[j]
   local c=try(function() return e.core end)
   local love,trust,fear,respect=try(function() return c.love end) or 0,try(function() return c.trust end) or 0,
    try(function() return c.fear end) or 0,try(function() return c.respect end) or 0
   local other=df.historical_figure.find(e.histfig_id)
   if other and (e.meet_count>=5 or love<0) then
    local row={name=native(other.name),unit_id=here[e.histfig_id],love=love,trust=trust,fear=fear,respect=respect,met=e.meet_count,
     since=e.first_year}
    if love>=50 or trust>=50 then table.insert(friends,row)
    elseif love<0 or fear>=50 then table.insert(grudges,row) end
   end
  end
  table.sort(friends,function(a,b) return a.love+a.trust>b.love+b.trust end)
  table.sort(grudges,function(a,b) return a.love<b.love end)
  while #friends>8 do table.remove(friends) end
  while #grudges>5 do table.remove(grudges) end
  out.people[tostring(u.id)]={friends=friends,grudges=grudges}
 end
end
print('PEOPLE_RESULT:'..require('json').encode(out))
