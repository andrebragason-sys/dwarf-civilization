-- Same-level incremental excavation; all geometry is host-generated and bounded.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end
local function emit(v) print('EXPANSION_RESULT:'..require('json').encode(v)) end
local function blocked(reason) emit({status='blocked',reason=reason}) end
local b=p.block;local a=b.access
local natural={SOIL=true,STONE=true,MINERAL=true,LAVA_STONE=true}
local function key(q) return q.x..','..q.y..','..q.z end
local function tile(q)
 local block=dfhack.maps.getTileBlock(q)
 if not block then return end
 local f,o=dfhack.maps.getTileFlags(q)
 local attr=df.tiletype.attrs[dfhack.maps.getTileType(q)]
 return {f=f,o=o,shape=f.hidden and 'WALL' or df.tiletype_shape[attr.shape],mat=f.hidden and 'STONE' or df.tiletype_material[attr.material],
  hot=block.temperature_1[q.x%16][q.y%16]>=10100}
end
local function hazard(t) return not t or (t.f.flow_size>0 and not t.f.hidden) or (t.f.water_table and not t.f.hidden) or (t.hot and not t.f.hidden) end
local function in_access(q) return q.z==a.z and q.x>=a.x1 and q.x<=a.x2 and q.y>=a.y1 and q.y<=a.y2 end
-- The parent room is an explicitly recorded footprint, not arbitrary open space.
for x=a.x1,a.x2 do for y=a.y1,a.y2 do
 local t=tile({x=x,y=y,z=a.z})
 if hazard(t) or t.f.hidden or t.shape~='FLOOR' or not natural[t.mat] then blocked('Parent room is not a verified dry natural floor');return end
end end
local reachable=false
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 if dfhack.maps.canWalkBetween(u.pos,p.entrance) then reachable=true;break end
end
if not reachable then blocked('No citizen route to recorded entrance');return end
for _,q in ipairs(b.portal) do
 local t=tile(q)
 if hazard(t) or t.f.hidden or t.shape~='FLOOR' or t.o.building~=0 or not dfhack.maps.canWalkBetween(p.entrance,q) then
  blocked('Three-wide portal is obstructed or disconnected from entrance');return end
end
local own={};for _,q in ipairs(b.targets) do own[key(q)]=true end
local complete,corridor_complete=0,0
local corridor={};for _,q in ipairs(b.corridor) do corridor[key(q)]=true end
for _,q in ipairs(b.targets) do
 local t=tile(q)
 if hazard(t) or t.o.building~=0 or not natural[t.mat] then blocked('Unsafe or occupied expansion footprint');return end
 if t.shape=='FLOOR' and not t.f.hidden then
  if not dfhack.maps.canWalkBetween(p.entrance,q) then blocked('Excavated target is disconnected');return end
  complete=complete+1;if corridor[key(q)] then corridor_complete=corridor_complete+1 end
 elseif t.shape~='WALL' then blocked('Expected ordinary solid wall or connected excavated floor');return end
 if t.f.dig~=df.tile_dig_designation.No and t.f.dig~=df.tile_dig_designation.Default then blocked('Conflicting target designation');return end
 for dx=-1,1 do for dy=-1,1 do for dz=-1,1 do
  local qn={x=q.x+dx,y=q.y+dy,z=q.z+dz};local n=tile(qn)
  if hazard(n) then blocked('Water, aquifer, heat or unloaded safety boundary');return end
  if not own[key(qn)] and n.f.dig~=df.tile_dig_designation.No then blocked('Independent adjacent excavation');return end
  if dz==0 then
   if not own[key(qn)] and not in_access(qn) and (n.shape~='WALL' or not natural[n.mat]) then
    blocked('Unplanned neighboring opening or unusual material');return end
  elseif dz<0 then
   if n.shape~='WALL' or not natural[n.mat] then blocked('Unsupported or open level below expansion');return end
  else
   local roofshape=n.shape=='WALL' or n.shape=='FLOOR' or n.shape=='SHRUB' or n.shape=='SAPLING' or n.shape=='BOULDER' or n.shape=='PEBBLES'
   local grass_floor=n.shape=='FLOOR' and (n.mat=='GRASS_LIGHT' or n.mat=='GRASS_DARK')
   local surface_plant=(n.shape=='SHRUB' or n.shape=='SAPLING') and n.mat=='PLANT'
   if not roofshape or not (natural[n.mat] or grass_floor or surface_plant) or n.o.building~=0 then blocked('Unsafe roof, roots, building or opening: '..n.shape..'/'..n.mat);return end
  end
 end end end
end
local result={status=complete==#b.targets and 'complete' or 'in_progress',complete=complete,total=#b.targets,
 corridor_complete=corridor_complete,corridor_total=#b.corridor,corridor_width=3,
 entrance_connected=true,phase=corridor_complete==#b.corridor and 'room' or 'corridor'}
if p.mode=='inspect' then emit(result);return end
if p.mode~='designate' then error('Unsupported expansion operation') end
local count=0
for _,q in ipairs(b.targets) do
 if corridor[key(q)] or corridor_complete==#b.corridor then
  local t=tile(q)
  if t.shape=='WALL' and t.f.dig==df.tile_dig_designation.No then
   t.f.dig=df.tile_dig_designation.Default
   dfhack.maps.getTileBlock(q).flags.designated=true
   count=count+1
  end
 end
end
result.status='designated';result.count=count;emit(result)
