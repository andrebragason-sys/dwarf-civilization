-- Exact planned barracks footprint, training-only assignment, no training orders.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end
local function emit(v) print('BARRACKS_RESULT:'..require('json').encode(v)) end
local r={status=p.mode=='inspect' and 'observed' or 'blocked',safe=false,squad_exists=false,zone_id=-1,assigned=false}
local squad=df.squad.find(p.squad_id)
if not squad or squad.entity_id~=df.global.plotinfo.group_id then r.reason='Recorded fort squad no longer exists';emit(r);return end
r.squad_exists=true
local citizens={};for _,u in ipairs(dfhack.units.getCitizens(true,true)) do citizens[u.id]=u end
local members={};local leader=false
for i,pos in ipairs(squad.positions) do if pos.occupant~=-1 then
 local hf=df.historical_figure.find(pos.occupant);local u=hf and citizens[hf.unit_id]
 if not u or u.military.squad_id~=squad.id or u.military.squad_position~=i then r.reason='Unresolved squad member';emit(r);return end
 table.insert(members,u);if i==0 then leader=true end
end end
if not leader or #members==0 then r.reason='Squad has no verified living leader';emit(r);return end
local bounds=p.bounds;local zone
for _,b in ipairs(df.global.world.buildings.all) do
 if b.z==bounds.z and b:getType()==df.building_type.Civzone and b.x1<=bounds.x2 and b.x2>=bounds.x1 and b.y1<=bounds.y2 and b.y2>=bounds.y1 then
  if b:getSubtype()==df.civzone_type.Barracks and b.x1==bounds.x1 and b.x2==bounds.x2 and b.y1==bounds.y1 and b.y2==bounds.y2 and not zone then zone=b
  else r.reason='Overlapping or conflicting zone';emit(r);return end
 end
end
for _,room in ipairs(squad.rooms) do
 if room.mode.train and (not zone or room.building_id~=zone.id) then
  r.existing_barracks=true;r.reason='Squad already has another training assignment';emit(r);return
 end
end
for x=bounds.x1,bounds.x2 do for y=bounds.y1,bounds.y2 do
 local q={x=x,y=y,z=bounds.z};local f=dfhack.maps.getTileFlags(q);local block=dfhack.maps.getTileBlock(q)
 if not f or f.hidden or f.flow_size>0 or f.water_table or not block or block.temperature_1[x%16][y%16]>=10100
  or df.tiletype.attrs[dfhack.maps.getTileType(q)].shape~=df.tiletype_shape.FLOOR or dfhack.buildings.findAtTile(q)
  or not dfhack.maps.canWalkBetween(p.entrance,q) then r.reason='Training floor is unsafe, occupied or disconnected';emit(r);return end
 if zone then
  local covered=false;for _,b in ipairs(dfhack.buildings.findCivzonesAt(q) or {}) do if b.id==zone.id then covered=true end end
  if not covered then r.reason='Barracks zone has gaps';emit(r);return end
 end
end end
local center={x=math.floor((bounds.x1+bounds.x2)/2),y=math.floor((bounds.y1+bounds.y2)/2),z=bounds.z}
for _,u in ipairs(members) do if not dfhack.maps.canWalkBetween(u.pos,center) then r.reason='Squad member cannot reach barracks';emit(r);return end end
if zone then
 r.zone_id=zone.id
 if not zone.spec_sub_flag.active then r.reason='Existing zone is inactive';emit(r);return end
 local zone_link=false;local squad_link=false
 for _,a in ipairs(zone.squad_room_info) do
  if a.squad_id~=squad.id or a.mode.sleep or a.mode.indiv_eq or a.mode.squad_eq then r.reason='Preserving existing barracks uses';emit(r);return end
  if a.mode.train then zone_link=true end
 end
 for _,a in ipairs(squad.rooms) do if a.building_id==zone.id then
  if a.mode.sleep or a.mode.indiv_eq or a.mode.squad_eq then r.reason='Preserving existing squad room uses';emit(r);return end
  if a.mode.train then squad_link=true end
 end end
 r.assigned=zone_link and squad_link
end
r.safe=true
local idx=squad.cur_routine_idx
r.assignable=zone~=nil and #squad.orders==0 and idx>=0 and idx<#squad.schedule.routine
if r.assignable then for month=0,11 do if #squad.schedule.routine[idx].month[month].orders>0 then r.assignable=false end end end
if p.mode=='inspect' then emit(r);return end
if p.mode~='assign' or not p.allow_changes then error('Barracks assignment disabled') end
if not df.global.pause_state then r.status='blocked';r.reason='Assignment requires paused game';emit(r);return end
if not zone or zone.id~=p.zone_id then r.status='blocked';r.reason='Zone changed';emit(r);return end
if r.assigned then r.status='already_assigned';emit(r);return end
if not r.assignable then r.status='blocked';r.reason='Squad has orders or unknown schedule';emit(r);return end
local holder=df.squad_barracks_infost:new()
holder.mode.whole=0;holder.mode.train=true
local ok,err=pcall(dfhack.military.updateRoomAssignments,squad.id,zone.id,holder.mode)
holder:delete()
if not ok then error(err) end
r.status='submitted';emit(r)
