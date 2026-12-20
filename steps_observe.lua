-- Read-only, every two minutes: where each dwarf stands and what they are at, and the weather over the hold, for
-- the charts page's footsteps map, "how the days are spent" and the weather calendar (fortress_almanac; owner,
-- 2026-12-20). Never changes the game.
-- `p` (save, site) is supplied by the Python wrapper.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,units={},region_z=df.global.world.map.region_z}
-- The 3D view's map origin (stack_observe.lua: centre of the map, radius half its larger side), so the footsteps
-- line up with the floors drawn there.
do local mx,my=dfhack.maps.getTileSize() local r=math.ceil(math.max(mx,my)/2)
 out.origin={math.floor(mx/2)-r,math.floor(my/2)-r} end
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local job=u.job.current_job and (try(function() return df.job_type[u.job.current_job.job_type] end) or '?') or nil
 local what=job
 if not what then
  if #u.social_activities>0 then what='Socialize'
  elseif u.military.squad_id>=0 then what='Soldiering'
  else what='Idle' end
 end
 table.insert(out.units,{u.pos.x,u.pos.y,u.pos.z,what})
end
-- The air over the middle of the map: the topmost solid tile's temperature (1 degree Urist is 1 degree F;
-- water freezes at 10000) and the sky over the map.
try(function()
 local mx,my,mz=dfhack.maps.getTileSize()
 local x,y=math.floor(mx/2),math.floor(my/2)
 for z=mz-1,0,-1 do
  local tt=dfhack.maps.getTileType(x,y,z)
  if tt and df.tiletype_shape[df.tiletype.attrs[tt].shape]~='EMPTY' then
   local b=dfhack.maps.getTileBlock(x,y,z)
   out.temperature=b.temperature_1[x%16][y%16]
   break
  end
 end
end)
try(function()
 local sky={}
 for i=0,4 do for j=0,4 do local w=df.weather_type[df.global.current_weather[i][j]] or '?' sky[w]=(sky[w] or 0)+1 end end
 out.sky=sky
end)
print('STEPS_RESULT:'..require('json').encode(out))
