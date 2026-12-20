-- p is fixed, validated data. Never model-generated Lua or commands.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Fortress changed; starter action refused') end
local function emit(value) print('STARTER_RESULT:'..require('json').encode(value)) end
local pos={x=p.x,y=p.y,z=p.z}
local anchor
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==df.building_type.Wagon then anchor={x=b.centerx,y=b.centery,z=b.z}; break end
end
if not anchor or p.z~=anchor.z or math.abs(p.x-anchor.x)>15 or math.abs(p.y-anchor.y)>15 then
 emit({status='blocked',reason='Outside the surveyed embark area'}); return end
local accessible=false
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 for _,d in ipairs({{0,0},{1,0},{-1,0},{0,1},{0,-1}}) do
  if dfhack.maps.canWalkBetween(u.pos,{x=p.x+d[1],y=p.y+d[2],z=p.z}) then accessible=true end
 end
end
if not accessible then emit({status='blocked',reason='No citizen path to the site'}); return end
local f=dfhack.maps.getTileFlags(pos)
if not f or f.hidden or f.flow_size>0 or f.water_table then
 emit({status='blocked',reason='Tile hidden, wet or aquifer-bearing'}); return end
if p.action=='tree' then
 local plant=dfhack.maps.getPlantAtTile(pos)
 if not plant or plant.pos.x~=p.x or plant.pos.y~=p.y or plant.pos.z~=p.z
  or df.tiletype.attrs[dfhack.maps.getTileType(pos)].material~=df.tiletype_material.TREE then
  emit({status='blocked',reason='Tree no longer present at surveyed base'}); return end
 for _,b in ipairs(df.global.world.buildings.all) do
  if b.z>=p.z and math.abs(b.centerx-p.x)<=6 and math.abs(b.centery-p.y)<=6 then
   emit({status='blocked',reason='Building too close to tree'}); return end
 end
 if not dfhack.designations.isPlantMarked(plant) then
  if not dfhack.designations.canMarkPlant(plant) then emit({status='blocked',reason='Tree cannot be designated'}); return end
  dfhack.designations.markPlant(plant)
 end
 emit({status=dfhack.designations.isPlantMarked(plant) and 'designated' or 'unverified',pos=pos}); return
end
local kinds={carpenter=df.workshop_type.Carpenters,fishery=df.workshop_type.Fishery}
local kind=kinds[p.action]
if not kind then error('Unsupported starter action') end
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==df.building_type.Workshop and b:getSubtype()==kind then
  emit({status='exists',id=b.id}); return
 end
end
for x=p.x,p.x+2 do for y=p.y,p.y+2 do
 local q={x=x,y=y,z=p.z}; local flags,o=dfhack.maps.getTileFlags(q)
 if not flags or flags.hidden or flags.flow_size>0 or flags.water_table or o.building~=0
  or flags.dig~=df.tile_dig_designation.No
  or df.tiletype.attrs[dfhack.maps.getTileType(q)].shape~=df.tiletype_shape.FLOOR then
  emit({status='blocked',reason='Workshop footprint changed'}); return
 end
end end
local b,err=dfhack.buildings.constructBuilding{type=df.building_type.Workshop,subtype=kind,pos=pos}
if not b then error(err or 'Workshop placement failed') end
emit({status='queued',id=b.id,construction_complete=false})
