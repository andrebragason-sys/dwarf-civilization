-- Read-only office acceptance or guarded owner assignment; fixed host geometry.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end
local function emit(v) print('OFFICE_RESULT:'..require('json').encode(v)) end
local bounds=p.bounds;local zone;local conflict=false
local kinds={chair=df.building_type.Chair,table=df.building_type.Table}
local result={status='observed',furniture={},zone_id=-1,owner_id=-1,owner_current_citizen=false,candidates={},safe=true}
for _,b in ipairs(df.global.world.buildings.all) do
 if b.z==bounds.z and b:getType()==df.building_type.Civzone and
  b.x1<=bounds.x2 and b.x2>=bounds.x1 and b.y1<=bounds.y2 and b.y2>=bounds.y1 then
  if b:getSubtype()==df.civzone_type.Office and b.x1==bounds.x1 and b.x2==bounds.x2 and b.y1==bounds.y1 and b.y2==bounds.y2 and not zone then
   zone=b
  else conflict=true end
 end
end
if conflict then result.safe=false;result.reason='Overlapping or conflicting zone';emit(result);return end
local expected={}
for _,t in ipairs(p.tasks) do
 if kinds[t.kind] then
  expected[t.x..','..t.y]=kinds[t.kind]
  local b=dfhack.buildings.findAtTile({x=t.x,y=t.y,z=t.z})
  result.furniture[t.kind]=b and b:getType()==kinds[t.kind] and b:getBuildStage()==b:getMaxBuildStage() or false
 end
end
for x=bounds.x1,bounds.x2 do for y=bounds.y1,bounds.y2 do
 local q={x=x,y=y,z=bounds.z};local f=dfhack.maps.getTileFlags(q)
 local block=dfhack.maps.getTileBlock(q)
 if not f or f.hidden or f.flow_size>0 or f.water_table or not block
  or block.temperature_1[x%16][y%16]>=10100
  or df.tiletype.attrs[dfhack.maps.getTileType(q)].shape~=df.tiletype_shape.FLOOR then
  result.safe=false;result.reason='Room is not revealed dry cool floor';emit(result);return
 end
 local b=dfhack.buildings.findAtTile(q)
 if b and b:getType()~=expected[x..','..y] then
  result.safe=false;result.reason='Unexpected building in reserved office';emit(result);return
 end
 if not dfhack.maps.canWalkBetween(p.entrance,q) then
  result.safe=false;result.reason='Room tile disconnected from recorded entrance';emit(result);return
 end
 if zone then
  local covered=false
  for _,z in ipairs(dfhack.buildings.findCivzonesAt(q) or {}) do if z.id==zone.id then covered=true end end
  if not covered then result.safe=false;result.reason='Office zone has gaps';emit(result);return end
 end
end end
local housed={};local citizens={};local administrators={}
for _,role in ipairs({'MANAGER','BOOKKEEPER'}) do
 for _,u in ipairs(dfhack.units.getUnitsByNobleRole(role)) do administrators[u.id]=true end
end
result.target_current_administrator=administrators[p.office_for] or false
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==df.building_type.Civzone and b:getSubtype()==df.civzone_type.Office then
  local owner=dfhack.buildings.getOwner(b)
  if owner then housed[owner.id]=true end
 end
end
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 citizens[u.id]=true
 if u.id==p.office_for and administrators[u.id] and not housed[u.id] then table.insert(result.candidates,{id=u.id}) end
end
if zone then
 result.zone_id=zone.id
 local owner=dfhack.buildings.getOwner(zone)
 if owner then result.owner_id=owner.id;result.owner_current_citizen=citizens[owner.id] or false end
end
result.target_has_other_office=housed[p.office_for] and result.owner_id~=p.office_for or false
result.furnished=result.furniture.chair and result.furniture.table
result.ready_to_assign=result.furnished and zone~=nil and result.owner_id==-1 and result.target_current_administrator
if p.mode=='inspect' then emit(result);return end
if p.mode~='assign' or not p.allow_changes then error('Office assignment disabled') end
if not result.ready_to_assign or result.zone_id~=p.zone_id then result.status='blocked';result.reason='Room prerequisites or owner changed';emit(result);return end
local chosen
for _,u in ipairs(result.candidates) do if u.id==p.unit_id then chosen=df.unit.find(u.id) end end
if not chosen then result.status='blocked';result.reason='Candidate now housed or absent';emit(result);return end
if not dfhack.buildings.setOwner(zone,chosen) then error('Owner assignment failed') end
local owner=dfhack.buildings.getOwner(zone)
result.owner_id=owner and owner.id or -1
result.owner_current_citizen=citizens[result.owner_id] or false
result.status=result.owner_id==p.unit_id and 'assigned' or 'uncertain'
emit(result)
