-- Read-only farm survey: reports only tiles that are already revealed.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=bound.save
 or df.global.plotinfo.site_id~=bound.site then
 error('Fortress changed; farm survey refused')
end

local anchor
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==df.building_type.Wagon then
  anchor={x=b.centerx,y=b.centery,z=b.z}
  break
 end
end
if not anchor then error('No wagon survey anchor') end

local result={anchor=anchor,levels={},farm_candidates={},crops={},
 current_season=df.global.cur_season,
 seasonal_note='Plant raws identify seed crops; this survey does not infer per-season biome eligibility or set the four farm-plot season assignments.',
 caveat='Read-only; hidden tiles are never inspected or reported. Suitability is inferred from revealed tiles only and is not a guarantee of future access or safety.'}

local plant_raws=df.global.world.raws.plants.all
local seed_counts={}
local function seed_is_planted(seed)
 for _,ref in ipairs(seed.general_refs) do
  if ref:getType()==df.general_ref_type.BUILDING_HOLDER then
   local b=ref:getBuilding()
   if b and b:getType()==df.building_type.FarmPlot then return true end
  end
 end
 return false
end
for _,seed in ipairs(df.global.world.items.other.SEEDS) do
 local fl=seed.flags
 local usable=not (fl.forbid or fl.trader or fl.rotten or fl.garbage_collect
  or fl.dump or fl.in_job or fl.owned or fl.hostile or fl.on_fire or fl.removed)
 if usable and not seed_is_planted(seed) then
  local idx=seed.mat_index
  local sx,sy,sz=dfhack.items.getPosition(seed)
  local seed_pos=sx and sx>=0 and {x=sx,y=sy,z=sz}
  if idx and idx>=0 and idx<#plant_raws and seed_pos
   and dfhack.maps.canWalkBetween(anchor,seed_pos) then
   seed_counts[idx]=(seed_counts[idx] or 0)+(seed.stack_size or 1)
  end
 end
end
local function season_flag(plant,name)
 local ok,value=pcall(function() return plant.flags[name] end)
 if ok then return not not value end
 return nil
end
local seed_crop_count,seedless_crop_count=0,0
for idx=0,#plant_raws-1 do
 local plant=plant_raws[idx]
 if plant.flags.SEED and not plant.flags.TREE
  and plant.material_defs.type.seed~=-1 and plant.material_defs.idx.seed~=-1 then
  local count=seed_counts[idx] or 0
  if count>0 then
   seed_crop_count=seed_crop_count+1
   table.insert(result.crops,{id=plant.id,name=plant.name,
    seed_singular=plant.seed_singular,plant_index=idx,
    seed_material_type=plant.material_defs.type.seed,
    seed_material_index=plant.material_defs.idx.seed,
    unplanted_seed_count=count,growdur=plant.growdur,
    seasons={spring=season_flag(plant,'SPRING'),summer=season_flag(plant,'SUMMER'),
     autumn=season_flag(plant,'AUTUMN'),winter=season_flag(plant,'WINTER')}})
  else
   seedless_crop_count=seedless_crop_count+1
  end
 end
end
result.seed_crop_types_with_accessible_inventory=seed_crop_count
result.seed_crop_types_without_accessible_inventory=seedless_crop_count

local good_material={
 [df.tiletype_material.SOIL]=true,
 [df.tiletype_material.GRASS_LIGHT]=true,
 [df.tiletype_material.GRASS_DARK]=true,
 [df.tiletype_material.GRASS_DRY]=true,
 [df.tiletype_material.GRASS_DEAD]=true,
 [df.tiletype_material.PLANT]=true,
}
local function has_mud(pos)
 local block=dfhack.maps.getTileBlock(pos)
 if not block then return false end
 for _,ev in ipairs(block.block_events) do
  if ev:getType()==df.block_square_event_type.material_spatter
   and ev.mat_type==df.builtin_mats.MUD
   and ev.mat_state==df.matter_state.Solid
   and ev.amount[pos.x%16][pos.y%16]>0 then return true end
 end
 return false
end
local function tile_is_farmable(pos)
 local flags,occ=dfhack.maps.getTileFlags(pos)
 if not flags or flags.hidden or not occ then return false,'unrevealed' end
 local tt=dfhack.maps.getTileType(pos)
 if not tt then return false,'unloaded' end
 local attrs=df.tiletype.attrs[tt]
 if (flags.flow_size~=0 and not flags.hidden) or (flags.water_table and not flags.hidden) or occ.building~=0
  or flags.dig~=df.tile_dig_designation.No
  or (flags.traffic and flags.traffic>=1) then return false,'occupied_or_unsafe' end
 local shape=attrs.shape
 local generic_shape=shape==df.tiletype_shape.FLOOR
  or shape==df.tiletype_shape.BOULDER or shape==df.tiletype_shape.PEBBLES
  or shape==df.tiletype_shape.TWIG or shape==df.tiletype_shape.SAPLING
  or shape==df.tiletype_shape.SHRUB
 local soil=good_material[attrs.material]
  and shape~=df.tiletype_shape.BOULDER
  and shape~=df.tiletype_shape.PEBBLES
  and shape~=df.tiletype_shape.WALL
  and generic_shape
 local basic_floor=df.tiletype_shape.attrs[shape].basic_shape==df.tiletype_shape_basic.Floor
 local mud_floor=basic_floor and has_mud(pos)
 if soil or mud_floor then return true end
 return false,'unsuitable_soil'
end

-- Examine the embark surface and first three levels below it. Each candidate
-- is a 3x3 plot; a one-tile safety halo must also be revealed and dry.
for depth=0,3 do
 local z=anchor.z-depth
 local level_count=0
 for x=anchor.x-9,anchor.x+9,3 do
  for y=anchor.y-9,anchor.y+9,3 do
   local valid=true
   local hidden=false
   for dx=-1,3 do for dy=-1,3 do
    local p={x=x+dx,y=y+dy,z=z}
    local f=dfhack.maps.getTileFlags(p)
    if not f or f.hidden then hidden=true; valid=false
    elseif (f.flow_size~=0 and not f.hidden) or (f.water_table and not f.hidden) then valid=false end
   end end
   if valid then
    for dx=0,2 do for dy=0,2 do
     if not tile_is_farmable({x=x+dx,y=y+dy,z=z}) then valid=false end
    end end
   end
   local center={x=x+1,y=y+1,z=z}
   if valid and not dfhack.maps.canWalkBetween(anchor,center) then valid=false end
   if valid then
    level_count=level_count+1
    table.insert(result.farm_candidates,{x=x,y=y,z=z,width=3,height=3,
     distance=math.abs(center.x-anchor.x)+math.abs(center.y-anchor.y)+depth*3,
   outside=dfhack.maps.getTileFlags(center).outside,
   biome_type=dfhack.maps.getBiomeType(dfhack.maps.getTileBiomeRgn(center)),
   evidence='all 9 plot tiles and 1-tile safety halo revealed, dry, soil/mud eligible, unbuilt and without active digging; center reachable from wagon; low/high/restricted traffic excluded'})
   end
  end
 end
 table.insert(result.levels,{z=z,candidates=level_count})
end
table.sort(result.farm_candidates,function(a,b)
 if a.distance==b.distance then
  if a.z==b.z then
   if a.y==b.y then return a.x<b.x end
   return a.y<b.y
  end
  return a.z>b.z
 end
 return a.distance<b.distance
end)
while #result.farm_candidates>16 do table.remove(result.farm_candidates) end
print('FARM_SURVEY_RESULT:'..require('json').encode(result))
