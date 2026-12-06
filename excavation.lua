-- Fixed shallow excavation capability. p is validated data, never model code.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Fortress changed; excavation refused') end
local function emit(v) print('EXCAVATION_RESULT:'..require('json').encode(v)) end
local anchor
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==df.building_type.Wagon then anchor={x=b.centerx,y=b.centery,z=b.z}; break end
end
if not anchor then emit({status='blocked',reason='No embark anchor'}); return end
local function key(q) return q.x..','..q.y..','..q.z end
local natural={SOIL=true,STONE=true,MINERAL=true,LAVA_STONE=true}
local function tile(x,y,z)
 local q={x=x,y=y,z=z}; local block=dfhack.maps.getTileBlock(q)
 if not block then return nil end
 local f,o=dfhack.maps.getTileFlags(q)
 local a=df.tiletype.attrs[dfhack.maps.getTileType(q)]
 return {p=q,f=f,o=o,-- Fair play: unrevealed ground reads as plain rock; the dwarves learn the truth by digging.
  shape=f.hidden and 'WALL' or df.tiletype_shape[a.shape],mat=f.hidden and 'STONE' or df.tiletype_material[a.material],
         hot=block.temperature_1[x%16][y%16]>=10100}
end
local function tiles(plan)
 local list={}
 local function add(dx,dy,z,kind)
  table.insert(list,{x=plan.x+dx,y=plan.y+dy,z=z,kind=kind})
 end
 for x=0,2 do for y=0,2 do add(x,y,plan.z,'DownStair'); add(x,y,plan.z-1,'UpStair') end end
 for x=0,2 do for y=3,6 do add(x,y,plan.z-1,'Default') end end
 for x=-1,3 do for y=7,11 do add(x,y,plan.z-1,'Default') end end
 return list
end
local function inspect(plan)
 if plan.z~=anchor.z or math.abs(plan.x-anchor.x)>20 or math.abs(plan.y-anchor.y)>20 then return nil,'Outside starter area' end
 local list=tiles(plan); local own={}; for _,q in ipairs(list) do own[key(q)]=q end
 local complete,stairs=0,0
 for _,q in ipairs(list) do
  local t=tile(q.x,q.y,q.z)
  if not t then return nil,'Unloaded map boundary' end
  if (t.f.flow_size>0 and not t.f.hidden) or (t.f.water_table and not t.f.hidden) or (t.hot and not t.f.hidden) or t.o.building~=0 then return nil,'Water, aquifer, heat or building in footprint' end
  local done=(q.kind=='Default' and t.shape=='FLOOR') or
   (q.kind=='DownStair' and (t.shape=='STAIR_DOWN' or t.shape=='STAIR_UPDOWN')) or
   (q.kind=='UpStair' and (t.shape=='STAIR_UP' or t.shape=='STAIR_UPDOWN'))
  if done then complete=complete+1; if q.kind~='Default' then stairs=stairs+1 end
  elseif q.kind=='DownStair' then
   if t.f.hidden or t.shape~='FLOOR' or t.mat=='TREE' or t.mat=='CONSTRUCTION' then return nil,'Entrance not clear natural floor' end
  elseif t.shape~='WALL' or not natural[t.mat] then return nil,'Underground footprint is not solid ordinary rock or soil' end
  local expected=df.tile_dig_designation[q.kind]
  if t.f.dig~=df.tile_dig_designation.No and t.f.dig~=expected then return nil,'Conflicting existing excavation' end
  -- Safety-only inspection of unrevealed neighboring metadata. No map reveal.
  for dx=-1,1 do for dy=-1,1 do for dz=-1,1 do
   local n=tile(q.x+dx,q.y+dy,q.z+dz)
   if not n then return nil,'Unloaded safety boundary' end
   if (n.f.flow_size>0 and not n.f.hidden) or (n.f.water_table and not n.f.hidden) or (n.hot and not n.f.hidden) then return nil,'Nearby water, aquifer or heat' end
   if not own[key(n.p)] and n.f.dig~=df.tile_dig_designation.No then return nil,'Nearby independent excavation' end
   if n.p.z<plan.z and not own[key(n.p)] and (n.shape~='WALL' or not natural[n.mat]) then
    return nil,'Nearby underground opening or unusual material'
   end
  end end end
 end
 -- Keep roofs intact and avoid tree roots/buildings above the room.
 for x=plan.x-2,plan.x+4 do for y=plan.y+3,plan.y+12 do
  local roof=tile(x,y,plan.z)
  local roofs={FLOOR=true,SHRUB=true,SAPLING=true,BOULDER=true,PEBBLES=true}
  if not roof or not roofs[roof.shape] or roof.o.building~=0 or roof.mat=='TREE' or roof.mat=='ROOT' or roof.mat=='CONSTRUCTION' then return nil,'Roof area contains opening, building or tree' end
 end end
 local reachable=false
 for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
  if dfhack.maps.canWalkBetween(u.pos,{x=plan.x,y=plan.y,z=plan.z}) then reachable=true end
 end
 if not reachable and stairs<18 then return nil,'No citizen route to entrance' end
 return {tiles=list,complete=complete,total=#list,stairs=stairs}
end
if p.mode=='survey' then
 local picks=0
 for _,i in ipairs(df.global.world.items.other.WEAPON) do
  local raw=df.global.world.raws.itemdefs.weapons[i:getSubtype()]
  if raw and raw.id=='ITEM_WEAPON_PICK' and not (i.flags.forbid or i.flags.trader or i.flags.removed or i.flags.garbage_collect) then picks=picks+1 end
 end
 if picks==0 then emit({status='blocked',reason='No available mining pick observed',plans={}}); return end
 local plans={}; local reasons={}
 for dx=-15,15,3 do for dy=-15,9,3 do
  if math.abs(dx)+math.abs(dy)>=8 then
   local plan={x=anchor.x+dx,y=anchor.y+dy,z=anchor.z}
   local v,reason=inspect(plan)
   if v and v.complete==0 then
    plan.id=tostring(#plans+1); plan.tiles=v.total; table.insert(plans,plan)
    if #plans>=3 then emit({status='surveyed',plans=plans,rejections=reasons}); return end
   else reasons[reason or 'Already excavated']=(reasons[reason or 'Already excavated'] or 0)+1 end
  end
 end end
 emit({status='surveyed',plans=plans,rejections=reasons}); return
end
local v,reason=inspect(p.plan)
if not v then emit({status='blocked',reason=reason}); return end
if p.mode=='inspect' then emit({status=v.complete==v.total and 'complete' or 'in_progress',complete=v.complete,total=v.total,stairs=v.stairs}); return end
if p.mode~='designate' then error('Unknown excavation mode') end
local count=0
for _,q in ipairs(v.tiles) do
 if q.kind~='Default' or v.stairs==18 then
  local t=tile(q.x,q.y,q.z)
  local done=(q.kind=='Default' and t.shape=='FLOOR') or
   (q.kind=='DownStair' and (t.shape=='STAIR_DOWN' or t.shape=='STAIR_UPDOWN')) or
   (q.kind=='UpStair' and (t.shape=='STAIR_UP' or t.shape=='STAIR_UPDOWN'))
  if not done and t.f.dig==df.tile_dig_designation.No then
   t.f.dig=df.tile_dig_designation[q.kind]
   dfhack.maps.getTileBlock(t.p).flags.designated=true
   count=count+1
  end
 end
end
emit({status='designated',count=count,phase=v.stairs==18 and 'room' or 'stairs',complete=v.complete,total=v.total})
