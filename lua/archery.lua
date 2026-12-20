-- The archers' range (0.100.200): a room where the archer squad trains with its crossbows. `p`: save, site, act,
-- squad (the archers' squad id), range {x,y,z,w,h} (the room's inside), shoot_from ('north': the archers stand on
-- the north row and shoot south), targets (how many archery targets on the far row, default 3).
-- An Archery Range zone over the whole room, archery targets built on the far row (stone, by the masons' rules of
-- buildingplan), and the zone given to the squad for training, as the squad screen does.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if p.site and df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local R=p.range
local out={zone=nil,targets=0,planned=0,assigned=false,turned={}}
-- 0.100.305 (owner 2026-12-20 22:38: "make sure the archery range is set to fire into the direction the targets inside
-- it are at"; 22:42, a range on Elevation -3 with its targets on the west edge set to shoot east). Every archery range
-- with targets in it shoots toward them: its direction (dir_x, dir_y: where the bolts fly) points from the zone's centre
-- to the targets' middle, along the longer axis.
for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 if b:getSubtype()==df.civzone_type.ArcheryRange then
  local sx,sy,n=0,0,0
  for x=b.x1,b.x2 do for y=b.y1,b.y2 do
   local t=dfhack.buildings.findAtTile(x,y,b.z)
   if t and t:getType()==df.building_type.ArcheryTarget then sx,sy,n=sx+x,sy+y,n+1 end
  end end
  if n>0 then
   local mx,my=sx/n-(b.x1+b.x2)/2,sy/n-(b.y1+b.y2)/2
   local dx,dy=0,0
   if math.abs(mx)>=math.abs(my) and mx~=0 then dx=mx>0 and 1 or -1 elseif my~=0 then dy=my>0 and 1 or -1 end
   local a=b.zone_settings.archery
   if (dx~=0 or dy~=0) and (a.dir_x~=dx or a.dir_y~=dy) then
    if p.act then a.dir_x=dx;a.dir_y=dy end
    table.insert(out.turned,{id=b.id,x=b.x1,y=b.y1,z=b.z,dir_x=dx,dir_y=dy})
   end
  end
 end
end
if not R then print('ARCHERY_RESULT:'..json.encode(out)) return end
local qf=reqscript('quickfort')
-- The zone.
local zone
for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 if b:getSubtype()==df.civzone_type.ArcheryRange and b.z==R.z and b.x1==R.x and b.y1==R.y then zone=b end
end
if not zone and p.act then
 qf.apply_blueprint{mode='zone',data='a{shoot_from='..(p.shoot_from or 'north')..' name="Archery range"}('..R.w..'x'..R.h..')',pos={x=R.x,y=R.y,z=R.z}}
 for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
  if b:getSubtype()==df.civzone_type.ArcheryRange and b.z==R.z and b.x1==R.x and b.y1==R.y then zone=b end
 end
 out.zone_made=zone~=nil
end
out.zone=zone and zone.id or nil
-- Targets on the far row, spread along it.
local far=(p.shoot_from or 'north')=='north' and R.y+R.h-1 or R.y
local n=p.targets or 3
for k=1,n do
 local x=R.x+math.floor(k*R.w/(n+1))
 local b=dfhack.buildings.findAtTile(x,far,R.z)
 if b and b:getType()==df.building_type.ArcheryTarget then out.targets=out.targets+1
 elseif not (b and b:getType()~=df.building_type.Civzone) and p.act then
  local ok=pcall(qf.apply_blueprint,{mode='build',data='A',pos={x=x,y=far,z=R.z}})
  if ok then out.planned=out.planned+1 end
 end
end
-- The squad trains there.
local sq=p.squad and df.squad.find(p.squad)
if zone and sq then
 local has=false for _,i in ipairs(zone.squad_room_info) do if i.squad_id==sq.id then has=true end end
 if not has and p.act then
  local ok=pcall(dfhack.military.updateRoomAssignments,sq.id,zone.id,{train=true})
  for _,i in ipairs(zone.squad_room_info) do if i.squad_id==sq.id then has=true end end
  out.assign_error=not ok or nil
 end
 out.assigned=has
end
print('ARCHERY_RESULT:'..json.encode(out))
