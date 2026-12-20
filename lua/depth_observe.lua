-- Read-only: what each level of the map is, from the top of the sky to the bottom of the world, for
-- naming depths as the dwarves would (owner, 2026-12-09: "taking the total amount of z-levels, and
-- dividing them into in-world depths ... a naming convention that will work across different embarks").
-- For each level: which great underground features its blocks belong to (caverns by their depth,
-- the magma sea, the underworld), whether its stone holds an aquifer, whether it is open to the sky,
-- and whether the dwarves have seen any of it. Never changes the game. `p` (save, site) from Python.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local xs,ys,zs=dfhack.maps.getTileSize()
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,size={x=xs,y=ys,z=zs},levels={}}
-- Which great feature a block belongs to: its global_feature holds the layer id of a map feature.
local kinds={}
for i=0,#df.global.world.features.map_features-1 do
 local f=df.global.world.features.map_features[i]
 local t=try(function() return df.feature_type[f:getType()] end)
 local layer=try(function() return f.layer end)
 if layer then
  if t=='subterranean_from_layer' then kinds[layer]='cavern'
  elseif t=='magma_core_from_layer' then kinds[layer]='magma sea'
  elseif t=='underworld_from_layer' then kinds[layer]='underworld' end
 end
end
local levels={}
for z=0,zs-1 do levels[z]={z=z,features={},aquifer=0,open=0,seen=0,samples=0} end
for _,block in ipairs(df.global.world.map.map_blocks) do
 local z=block.map_pos.z
 local row=levels[z]
 if row then
  row.samples=row.samples+1
  local layer=block.global_feature
  if layer and layer>=0 and kinds[layer] then
   local key=kinds[layer]=='cavern' and ('cavern:'..layer) or kinds[layer]
   row.features[key]=(row.features[key] or 0)+1
  end
  for _,xy in ipairs({{3,3},{12,12},{3,12},{12,3}}) do
   local d=block.designation[xy[1]][xy[2]]
   if d.water_table then row.aquifer=row.aquifer+1 end
   if d.outside then row.open=row.open+1 end
   if not d.hidden then row.seen=row.seen+1 end
  end
 end
end
for z=zs-1,0,-1 do table.insert(out.levels,levels[z]) end
print('DEPTH_RESULT:'..require('json').encode(out))
