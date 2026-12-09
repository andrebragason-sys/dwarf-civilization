-- Read-only: the fort's wealth as the game counts it (plotinfo.tasks.wealth), and what it traded.
-- For the charts (owner, 2026-12-09: "Add graphs for fort wealth"). Never changes the game.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,wealth={}}
local w=try(function() return df.global.plotinfo.tasks.wealth end)
if w then for k,v in pairs(w) do if type(v)=='number' then out.wealth[tostring(k)]=v end end end
print('WEALTH_RESULT:'..require('json').encode(out))
