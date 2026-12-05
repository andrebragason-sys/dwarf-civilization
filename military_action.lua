-- Native militia census, bounded recruitment, and checked staggered-training selection.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end
local json=require('json')
local function emit(v) print('MILITARY_RESULT:'..json.encode(v)) end
local function observe()
 local citizens=dfhack.units.getCitizens(true,true)
 local out={citizens=#citizens,adults=0,drink=0,squads={},protected_ids={},candidates={},paused=df.global.pause_state}
 local reserved={};local locals={}
 for _,role in ipairs({'MANAGER','BOOKKEEPER','CHIEF_MEDICAL_DWARF','BROKER'}) do
  for _,u in ipairs(dfhack.units.getUnitsByNobleRole(role)) do reserved[u.id]=true end
 end
 for _,d in ipairs(df.global.plotinfo.labor_info.work_details) do
  if d.allowed_labors.MINE or d.allowed_labors.CUTWOOD or d.allowed_labors.HUNT or
   d.allowed_labors.BREWER or d.allowed_labors.PLANT or d.allowed_labors.HERBALIST or
   (not d.flags.no_modify and not d.name:find('^auto:')) then
   for _,id in ipairs(d.assigned_units) do reserved[id]=true end
  end
 end
 for _,u in ipairs(citizens) do
  locals[u.id]=u
  if dfhack.units.isAdult(u) then out.adults=out.adults+1 end
  if u.status.labors.MINE or u.status.labors.CUTWOOD or u.status.labors.HUNT then reserved[u.id]=true end
  if reserved[u.id] then table.insert(out.protected_ids,u.id)
  elseif dfhack.units.isAdult(u) and u.military.squad_id==-1 and u.mood==df.mood_type.None then
   table.insert(out.candidates,{id=u.id,axe_skill=dfhack.units.getNominalSkill(u,df.job_skill.AXE),
    armor_skill=dfhack.units.getNominalSkill(u,df.job_skill.ARMOR)})
  end
 end
 local worn_types={ARMOR='armor',HELM='helm',PANTS='pants',GLOVES='gloves',SHOES='shoes'}
 local function equipment(u)
  local counts={armor=0,helm=0,pants=0,gloves=0,shoes=0,shield=0,battle_axe=0};local evidence={};local seen={};local covered={}
  local iron=dfhack.matinfo.find('INORGANIC:IRON')
  for _,entry in ipairs(u.inventory) do
   local item=entry.item
   if item and not seen[item.id] and iron and item:getMaterial()==iron.type and item:getMaterialIndex()==iron.index then
    seen[item.id]=true
    local kind=df.item_type[item:getType()];local slot
    if entry.mode==df.inv_item_role_type.Worn then slot=worn_types[kind] end
    if entry.mode==df.inv_item_role_type.Weapon then
     if kind=='SHIELD' then slot='shield'
     elseif kind=='WEAPON' then
      local def=dfhack.items.getSubtypeDef(item:getType(),item:getSubtype())
      if def and def.id=='ITEM_WEAPON_AXE_BATTLE' then slot='battle_axe' end
     end
    end
    local part=slot and slot..':'..entry.body_part_id
    if slot and entry.body_part_id>=0 and not covered[part] and not item.flags.removed and not item.flags.on_fire then
     covered[part]=true
     counts[slot]=counts[slot]+1;table.insert(evidence,{id=item.id,slot=slot,body_part=entry.body_part_id})
    end
   end
  end
  return counts,evidence
 end
 out.citizen_equipment={}
 for _,u in ipairs(citizens) do
  local counts,items=equipment(u)
  table.insert(out.citizen_equipment,{unit_id=u.id,equipped=counts,equipment_items=items})
 end
 out.command_assignments={}
 local entity=df.historical_entity.find(df.global.plotinfo.group_id)
 if entity then for _,assignment in ipairs(entity.positions.assignments) do
  local role
  for _,position in ipairs(entity.positions.own) do
   if position.id==assignment.position_id then role=position.code;break end
  end
  if role=='MILITIA_COMMANDER' or role=='MILITIA_CAPTAIN' then
   local hf=df.historical_figure.find(assignment.histfig)
   table.insert(out.command_assignments,{id=assignment.id,role=role,squad_id=assignment.squad_id,
    unit_id=hf and hf.unit_id or -1})
  end
 end end
 -- Reachable drink stock only; possessions and burning/forbidden stock cannot support recruitment.
 for _,item in ipairs(df.global.world.items.all) do
  if item:getType()==df.item_type.DRINK then
   local f=item.flags
   if not (f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.hostile or f.on_fire or f.rotten) then
    local x,y,z=dfhack.items.getPosition(item)
    if x and x>=0 then for _,u in ipairs(citizens) do
     if dfhack.maps.canWalkBetween(u.pos,{x=x,y=y,z=z}) then out.drink=out.drink+item:getStackSize();break end
    end end
   end
  end
 end
 for _,s in ipairs(df.global.world.squads.all) do if s.entity_id==df.global.plotinfo.group_id then
  local row={id=s.id,leader_assignment=s.leader_assignment,members={},open_positions={},training_months={},schedule_known=false,
   current_routine=s.cur_routine_idx,training_options={},rest_options={},barracks_usable=false,
   barracks_verified=false,barracks_ids={},leader_present=false,direct_orders=#s.orders}
  for i,pos in ipairs(s.positions) do
   if pos.occupant==-1 then if i>0 then table.insert(row.open_positions,i) end
   else
    local hf=df.historical_figure.find(pos.occupant);local u=hf and locals[hf.unit_id]
    if u and u.military.squad_id==s.id and u.military.squad_position==i then
     local counts,items=equipment(u)
     table.insert(row.members,{unit_id=u.id,position=i,equipped=counts,equipment_items=items})
     if i==0 then row.leader_present=true end
    else row.membership_unresolved=true end
   end
  end
  local idx=s.cur_routine_idx
  if idx>=0 and idx<#s.schedule.routine then
   local routine=s.schedule.routine[idx];local valid=true
   for month=0,11 do
    local orders=routine.month[month].orders
    if #orders>1 then valid=false end
    for _,order in ipairs(orders) do
     if order.order and df.squad_order_trainst:is_instance(order.order) and order.min_count>0 and order.min_count<=#row.members then
      table.insert(row.training_months,month)
     else valid=false end
    end
   end
   row.schedule_known=valid and #s.orders==0
  end
  for ri,routine in ipairs(s.schedule.routine) do
   local definition=df.global.plotinfo.alerts.routines[ri]
   if definition and definition.name=='Off duty' then
    local idle=true
    for month=0,11 do if #routine.month[month].orders~=0 then idle=false end end
    if idle then table.insert(row.rest_options,ri) end
   end
   if definition and definition.name=='Staggered training' then
    local valid=true;local months={};local minimums={}
    for month=0,11 do
     local entry=routine.month[month]
     if #entry.orders>1 then valid=false end
     for _,a in ipairs(entry.order_assignments) do if a.assigned_order_idx~=-1 then valid=false end end
     for _,o in ipairs(entry.orders) do
      if not o.order or not df.squad_order_trainst:is_instance(o.order) or (o.min_count~=#s.positions and o.min_count~=2) then valid=false
      else table.insert(months,month);table.insert(minimums,o.min_count) end
      for _,selected in ipairs(o.positions) do if selected then valid=false end end
     end
    end
    local mask=table.concat(months,',')
    if valid and (mask=='0,1,2,6,7,8' or mask=='3,4,5,9,10,11') then
     table.insert(row.training_options,{routine_index=ri,months=months,minimums=minimums,min_count=2})
    end
   end
  end
  for _,room in ipairs(s.rooms) do if room.mode.train then
   table.insert(row.barracks_ids,room.building_id)
   local b=df.building.find(room.building_id)
   local usable=b and b:getType()==df.building_type.Civzone and b:getSubtype()==df.civzone_type.Barracks and b.spec_sub_flag.active
   if usable then
    local area=(b.x2-b.x1+1)*(b.y2-b.y1+1)
    usable=area>=9 and area<=400 and #row.members>0
    local reciprocal=false
    for _,a in ipairs(b.squad_room_info) do if a.squad_id==s.id and a.mode.train then reciprocal=true end end
    usable=usable and reciprocal
    if usable then
     local center={x=math.floor((b.x1+b.x2)/2),y=math.floor((b.y1+b.y2)/2),z=b.z}
     for _,member in ipairs(row.members) do if not dfhack.maps.canWalkBetween(locals[member.unit_id].pos,center) then usable=false end end
     for x=b.x1,b.x2 do for y=b.y1,b.y2 do
      local q={x=x,y=y,z=b.z};local flags=dfhack.maps.getTileFlags(q);local block=dfhack.maps.getTileBlock(q)
      local covered=false;for _,z in ipairs(dfhack.buildings.findCivzonesAt(q) or {}) do if z.id==b.id then covered=true end end
      if not covered or not flags or flags.hidden or flags.flow_size>0 or flags.water_table or not block
       or block.temperature_1[x%16][y%16]>=10100 or df.tiletype.attrs[dfhack.maps.getTileType(q)].shape~=df.tiletype_shape.FLOOR
       or not dfhack.maps.canWalkBetween(center,q) then usable=false end
     end end
    end
   end
   if usable then row.barracks_usable=true end
  end end
  -- Usable geometry is not evidence that dwarves have trained here.
  table.insert(out.squads,row)
 end end
 out.signature=json.encode({squads=out.squads,candidates=out.candidates,protected_ids=out.protected_ids,citizens=out.citizens,adults=out.adults,command_assignments=out.command_assignments})
 return out
end
local before=observe()
if p.mode=='inspect_return' then return before end
if p.mode=='inspect' then emit(before);return end
if (p.mode~='recruit' and p.mode~='train' and p.mode~='rest') or not p.allow_changes then error('Military mutation disabled') end
local function blocked(reason) emit({status='blocked',reason=reason}) end
if not before.paused then blocked('Recruitment requires paused game');return end
if before.signature~=p.signature then blocked('Military or workforce changed');return end
if p.mode=='rest' then
 local target;for _,s in ipairs(before.squads) do if s.id==p.squad_id then target=s end end
 if not target or target.current_routine~=p.source_routine or target.direct_orders~=0 then blocked('Active routine changed');return end
 local owned=false;for _,o in ipairs(target.training_options) do
  if o.routine_index==p.source_routine and table.concat(o.months,',')==table.concat(p.months,',') then
   owned=true;for _,n in ipairs(o.minimums) do if n~=2 then owned=false end end
  end
 end
 local idle=false;for _,i in ipairs(target.rest_options) do if i==p.routine_index then idle=true end end
 if not owned or not idle then blocked('Training configuration or rest preset changed');return end
 df.squad.find(p.squad_id).cur_routine_idx=p.routine_index
 emit({status='rest_configured',observation=observe()});return
end
if before.drink<math.max(30,before.citizens*10) then blocked('Drink reserve too low for recruitment');return end
if p.mode=='train' then
 local target;local total=0
 for _,s in ipairs(before.squads) do
  total=total+#s.members
  if s.membership_unresolved then blocked('Unresolved military roster');return end
  if s.id==p.squad_id then target=s end
 end
 if not target or #target.members<2 or not target.leader_present or not target.barracks_usable or target.direct_orders~=0
  or total>math.floor(math.min(before.adults,before.citizens)/4) then blocked('Training prerequisites unmet');return end
 local protected={};for _,id in ipairs(before.protected_ids) do protected[id]=true end
 local minimums={armor=1,helm=1,pants=1,gloves=2,shoes=2,shield=1,battle_axe=1}
 for _,m in ipairs(target.members) do
  if protected[m.unit_id] then blocked('Essential worker in squad');return end
  for k,v in pairs(minimums) do if m.equipped[k]<v then blocked('Iron equipment incomplete');return end end
 end
 local option;for _,o in ipairs(target.training_options) do if o.routine_index==p.routine_index then option=o end end
 if not option then blocked('Staggered preset changed');return end
 if target.current_routine~=p.routine_index and (not target.schedule_known or #target.training_months~=0) then blocked('Preserving active schedule');return end
 local squad=df.squad.find(p.squad_id)
 for _,month in ipairs(option.months) do squad.schedule.routine[p.routine_index].month[month].orders[0].min_count=2 end
 squad.cur_routine_idx=p.routine_index
 emit({status='configured',observation=observe()});return
end
local candidate=false
for _,u in ipairs(before.candidates) do if u.id==p.unit_id then candidate=true end end
if not candidate then blocked('Citizen is assigned, protected or ineligible');return end
local military_count=0;local target
for _,s in ipairs(before.squads) do
 military_count=military_count+#s.members
 if s.membership_unresolved then blocked('Unresolved squad membership');return end
 if s.id==p.squad_id then target=s end
end
if military_count+1>math.floor(math.min(before.adults,before.citizens)/4) then blocked('Civilian workforce reserve');return end
if not target or not target.leader_present or target.direct_orders~=0 or not target.schedule_known then blocked('Squad lacks a verified leader or idle schedule');return end
-- Recruitment is allowed only while off duty, before training/uniform commissioning.
if #target.training_months~=0 then blocked('Squad is not off duty');return end
local slot=false;for _,i in ipairs(target.open_positions) do if i==p.position then slot=true end end
if not slot or p.position<1 then blocked('Requested member slot unavailable');return end
local ok=dfhack.military.addToSquad(p.unit_id,p.squad_id,p.position)
emit({status=ok and 'submitted' or 'blocked',observation=observe()})
