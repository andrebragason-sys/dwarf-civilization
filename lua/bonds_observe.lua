-- Read-only: every dwarf of the hold, living or dead, and how each feels about the others (the
-- game's own record of love, trust, fear and respect, and the year they first met). For the charts
-- page's "Friends and grudges through the years" (fortress_bonds; owner, 2026-12-19). The dead keep
-- their bonds as they stood when they died. Never changes the game. `p` (save, site) from Python.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local civ=df.global.plotinfo.civ_id
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,edges={},units={}}
local hfunit={}
for _,u in ipairs(df.global.world.units.all) do
 if u.civ_id==civ and u.hist_figure_id>=0 and dfhack.units.isDwarf(u) then hfunit[u.hist_figure_id]=u.id end
end
for hf_id,uid in pairs(hfunit) do
 local hf=df.historical_figure.find(hf_id)
 local vis=try(function() return hf.info.relationships.hf_visual end)
 out.units[tostring(uid)]={born=try(function() return hf.born_year end),died=try(function() return hf.died_year end)}
 if vis then
  for j=0,#vis-1 do
   local e=vis[j]
   local other=hfunit[e.histfig_id]
   if other and other~=uid then
    local c=try(function() return e.core end)
    local love=try(function() return c.love end) or 0
    local trust=try(function() return c.trust end) or 0
    local fear=try(function() return c.fear end) or 0
    local met=try(function() return e.meet_count end) or 0
    -- A grudge is love below zero (rare: 7 of 15,791 here); friends need a few meetings.
    if (met>=5 and (love>=50 or trust>=50)) or love<0 or fear>=50 then
     table.insert(out.edges,{a=uid,b=other,love=love,trust=trust,fear=fear,met=met,
      since=try(function() return e.first_year end),last=try(function() return e.last_year end)})
    end
   end
  end
 end
end
print('BONDS_RESULT:'..require('json').encode(out))
