-- Read-only exact-material supply evidence. Never equates loose stock with wearing it.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end
local json=require('json')
local specs={
 {'armor','ARMOR','MakeArmor','ITEM_ARMOR_BREASTPLATE'},
 {'helm','HELM','MakeHelm','ITEM_HELM_HELM'},
 {'pants','PANTS','MakePants','ITEM_PANTS_GREAVES'},
 {'gloves','GLOVES','MakeGloves','ITEM_GLOVES_GAUNTLETS'},
 {'shoes','SHOES','MakeShoes','ITEM_SHOES_BOOTS'},
 {'shield','SHIELD','MakeShield','ITEM_SHIELD_SHIELD'},
 {'battle_axe','WEAPON','MakeWeapon','ITEM_WEAPON_AXE_BATTLE'}}
local function observe()
 local citizens=dfhack.units.getCitizens(true,true)
 local o={supported=true,manager_present=#dfhack.units.getUnitsByNobleRole('MANAGER')>0,
  citizens=#citizens,drink=0,forge_ready=false,forge_ids={},iron_bars=0,fuel=0,
  stock={},pending={},stock_ids={},reserved_ids={},orders={},order_ids={},
  allocated_items={},excluded_items={},allocation_conflicts={},
  inventory_ambiguous=false,paused=df.global.pause_state,year=df.global.cur_year,tick=df.global.cur_year_tick}
 local iron=dfhack.matinfo.find('INORGANIC:IRON')
 local coal=dfhack.matinfo.find('COAL:COKE')
 local charcoal=dfhack.matinfo.find('COAL:CHARCOAL')
 local function material(item,mat) return mat and item:getMaterial()==mat.type and item:getMaterialIndex()==mat.index end
 if not iron then o.supported=false end
 local resolved={}
 for _,s in ipairs(specs) do
  local slot,kind,job,token=table.unpack(s)
  o.stock[slot]=0;o.pending[slot]=0;o.stock_ids[slot]={};o.reserved_ids[slot]={}
  local subtype
  local defs=df['itemdef_'..kind:lower()..'st']
  if defs then for _,def in ipairs(defs.get_vector()) do if def.id==token then subtype=def.subtype;break end end end
  if subtype==nil or df.job_type[job]==nil or df.item_type[kind]==nil then o.supported=false
  else table.insert(resolved,{slot=slot,kind=df.item_type[kind],job=df.job_type[job],subtype=subtype}) end
 end
 local function reachable(q)
  if not q or q.x<0 then return false end
  for _,u in ipairs(citizens) do if dfhack.maps.canWalkBetween(u.pos,q) then return true end end
  return false
 end
 local function safe(f)
  return not (f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.hostile or f.on_fire or f.rotten or f.artifact
   or f.melt or f.encased or f.spider_web or f.construction or f.dead_dwarf)
 end
 local locals={};local militia={};local uniform_claims={}
 for _,u in ipairs(citizens) do locals[u.id]=u end
 local function claim(id,unit_id)
  if id<0 then return end
  if uniform_claims[id] and uniform_claims[id]~=unit_id then uniform_claims[id]=-1
  else uniform_claims[id]=unit_id end
 end
 -- Read the same native uniform references used by installed uniform-unstick.
 -- Never clear, steal or reassign an existing claim.
 for _,squad in ipairs(df.global.world.squads.all) do if squad.entity_id==df.global.plotinfo.group_id then
  for index,position in ipairs(squad.positions) do
   local hf=position.occupant~=-1 and df.historical_figure.find(position.occupant)
   local u=hf and locals[hf.unit_id]
   local valid=u and u.military.squad_id==squad.id and u.military.squad_position==index
   if valid then militia[u.id]=u end
   for _,specs_in_slot in ipairs(position.equipment.uniform) do
    for _,spec in ipairs(specs_in_slot) do
     for _,id in ipairs(spec.assigned) do claim(id,valid and u.id or -1) end
    end
   end
   for _,id in ipairs(position.equipment.assigned_items) do claim(id,valid and u.id or -1) end
  end
 end end
 local material_ids={}
 for _,i in ipairs(df.global.world.items.all) do
  local f=i.flags;local kind=i:getType()
  local x,y,z=dfhack.items.getPosition(i)
  local access=x and reachable({x=x,y=y,z=z})
  local free=safe(f) and not (f.in_job or f.in_building or f.in_inventory or f.owned)
  if kind==df.item_type.DRINK and safe(f) and access then o.drink=o.drink+i:getStackSize() end
  if kind==df.item_type.BAR and free and access then
   if material(i,iron) then o.iron_bars=o.iron_bars+i:getStackSize();table.insert(material_ids,i.id)
   elseif material(i,coal) or material(i,charcoal) then o.fuel=o.fuel+i:getStackSize();table.insert(material_ids,i.id) end
  end
  if material(i,iron) and not f.removed and not f.garbage_collect then
   for _,s in ipairs(resolved) do if kind==s.kind and i:getSubtype()==s.subtype then
    local holder=dfhack.items.getHolderUnit(i)
    local owner=dfhack.items.getOwner(i)
    local assigned=uniform_claims[i.id]
    local target=assigned or (owner and owner.id) or (holder and holder.id)
    local conflict=assigned==-1 or (target and owner and owner.id~=target) or (target and holder and holder.id~=target)
    local u=target and militia[target]
    local fits=(s.slot=='shield' or s.slot=='battle_axe' or i:getMakerRace()==(u and u.race or df.global.plotinfo.race_id))
    local usable=safe(f) and fits and i:getWear()==0 and not (f.in_job or f.in_building)
    if conflict then
     o.inventory_ambiguous=true
     table.insert(o.allocation_conflicts,{id=i.id,slot=s.slot,reason='Conflicting uniform, holder or owner'})
    elseif u and usable and x and dfhack.maps.canWalkBetween(u.pos,{x=x,y=y,z=z}) then
     table.insert(o.allocated_items,{id=i.id,slot=s.slot,unit_id=u.id})
    elseif u or assigned then
     o.inventory_ambiguous=true
     table.insert(o.allocation_conflicts,{id=i.id,slot=s.slot,reason='Assigned kit unavailable or unresolved'})
    elseif target then
     table.insert(o.excluded_items,{id=i.id,slot=s.slot,reason='Claimed by non-militia unit',unit_id=target})
    elseif free and access and usable then
     o.stock[s.slot]=o.stock[s.slot]+1;table.insert(o.stock_ids[s.slot],i.id)
    elseif f.in_inventory or f.owned or f.in_job or f.in_building then
     o.inventory_ambiguous=true
     table.insert(o.allocation_conflicts,{id=i.id,slot=s.slot,reason='Unresolved reservation'})
    else
     table.insert(o.excluded_items,{id=i.id,slot=s.slot,reason='Unavailable loose item'})
    end
    if not (free and access and usable and not target) then table.insert(o.reserved_ids[s.slot],i.id) end
   end end
  end
 end
 for _,b in ipairs(df.global.world.buildings.all) do
  if b:getType()==df.building_type.Workshop and b:getSubtype()==df.workshop_type.MetalsmithsForge
   and b:getBuildStage()==b:getMaxBuildStage() and reachable({x=b.centerx,y=b.centery,z=b.z}) then
   table.insert(o.forge_ids,b.id)
  end
 end
 o.forge_ready=#o.forge_ids>0
 for _,order in ipairs(df.global.world.manager_orders.all) do
  table.insert(o.order_ids,order.id)
  if iron and order.mat_type==iron.type and order.mat_index==iron.index then
   for _,s in ipairs(resolved) do if order.job_type==s.job and order.item_subtype==s.subtype then
    table.insert(o.orders,{id=order.id,slot=s.slot,amount_left=order.amount_left,amount_total=order.amount_total})
    if order.amount_left>0 or order.amount_total==0 then o.pending[s.slot]=o.pending[s.slot]+1 end
   end end
  end
 end
 table.sort(o.order_ids);table.sort(o.forge_ids);table.sort(material_ids)
 table.sort(o.orders,function(a,b)return a.id<b.id end)
 local signature={o.year,o.tick,o.citizens,o.drink,o.supported,o.manager_present,o.iron_bars,o.fuel,o.forge_ids,o.order_ids,material_ids,o.inventory_ambiguous}
 for _,s in ipairs(specs) do
  table.sort(o.stock_ids[s[1]]);table.sort(o.reserved_ids[s[1]])
  table.insert(signature,o.stock_ids[s[1]]);table.insert(signature,o.reserved_ids[s[1]])
 end
 for _,order in ipairs(o.orders) do table.insert(signature,{order.id,order.slot,order.amount_left,order.amount_total}) end
 for _,key in ipairs({'allocated_items','excluded_items','allocation_conflicts'}) do
  table.sort(o[key],function(a,b)return a.id<b.id end)
  for _,item in ipairs(o[key]) do table.insert(signature,{key,item.id,item.slot,item.unit_id or -1,item.reason or ''}) end
 end
 o.signature=json.encode(signature)
 return o
end
if p.mode=='inspect_return' then return observe() end
print('IRON_RESULT:'..json.encode(observe()))
