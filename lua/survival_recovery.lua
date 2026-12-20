-- Bounded recovery qualification. This does not certify sustainable supply.
local function survival_recovery(safety)
 local out={eligible=false,reason='Recovery prerequisites missing'}
 if #safety.groups~=1 or #safety.citizen_ids==0 or #safety.dire_need_ids>0
  or safety.max_thirst>=25000 or safety.max_hunger>=50000 then
  out.reason='Insufficient thirst/hunger headroom or separated citizens';return out
 end
 local g=safety.groups[1]
 if g.food<g.minimum_food then out.reason='Insufficient edible food';return out end
 local brewer=false;local herbalist=false
 for _,u in ipairs(dfhack.units.getCitizens(true,true)) do if dfhack.units.isAdult(u) then
  brewer=brewer or u.status.labors.BREWER;herbalist=herbalist or u.status.labors.HERBALIST
 end end
 if not brewer or not herbalist then out.reason='Brewing/gathering labor not enabled';return out end
 local gathering=false
 for _,plant in ipairs(df.global.world.plants.all) do
  local q=plant.pos
  if q.z==g.anchor.z and math.abs(q.x-g.anchor.x)<=60 and math.abs(q.y-g.anchor.y)<=60 then
   local f=dfhack.maps.getTileFlags(q)
   if f and not f.hidden and f.flow_size==0 and f.dig==df.tile_dig_designation.Default
    and df.tiletype.attrs[dfhack.maps.getTileType(q)].shape==df.tiletype_shape.SHRUB
    and dfhack.maps.canWalkBetween(g.anchor,q) then gathering=true;break end
  end
 end
 local still=false;local built=0
 for _,b in ipairs(df.global.world.buildings.all) do
  if b:getType()==df.building_type.Workshop and b:getSubtype()==df.workshop_type.Still
   and dfhack.maps.canWalkBetween(g.anchor,{x=b.centerx,y=b.centery,z=b.z}) then
   still=true
   if b.getBuildStage and b:getBuildStage()==b:getMaxBuildStage() then built=1 end
  end
 end
 local brewing=false;local validated=0;local brewed=0
 for _,order in ipairs(df.global.world.manager_orders.all) do
  if order.reaction_name=='BREW_DRINK_FROM_PLANT' or order.reaction_name=='BREW_DRINK_FROM_PLANT_GROWTH' then
   if order.amount_left>0 and #order.item_conditions==0 and #order.order_conditions==0 then brewing=true end
   if order.status and order.status.validated then validated=1 end
   if order.amount_total then brewed=brewed+order.amount_total-order.amount_left end
  end
 end
 local plants=0
 for _,i in ipairs(df.global.world.items.all) do
  local kind=df.item_type[i:getType()]
  if (kind=='PLANT' or kind=='PLANT_GROWTH') and not (i.flags.forbid or i.flags.rotten or i.flags.removed) then
   plants=plants+i:getStackSize()
  end
 end
 out.milestones={drink=g.drink,still_built=built,order_validated=validated,jobs_brewed=brewed,plants=plants}
 -- Both alternatives need a still in progress or complete. A stale brewing
 -- order can earn no more than the shared incident budget before a hard stop.
 out.eligible=still and (gathering or brewing)
 out.gathering=gathering;out.brewing_order=brewing;out.still=still
 out.reason=out.eligible and 'Checked recovery work; bounded simulation only' or 'No reachable still and gathering/brewing work'
 return out
end
