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
 local still=false
 for _,b in ipairs(df.global.world.buildings.all) do
  if b:getType()==df.building_type.Workshop and b:getSubtype()==df.workshop_type.Still
   and dfhack.maps.canWalkBetween(g.anchor,{x=b.centerx,y=b.centery,z=b.z}) then still=true;break end
 end
 local brewing=false
 for _,order in ipairs(df.global.world.manager_orders.all) do
  if (order.reaction_name=='BREW_DRINK_FROM_PLANT' or order.reaction_name=='BREW_DRINK_FROM_PLANT_GROWTH')
   and order.amount_left>0 and #order.item_conditions==0 and #order.order_conditions==0 then brewing=true;break end
 end
 -- Both alternatives need a still in progress or complete. A stale brewing
 -- order can earn no more than the shared incident budget before a hard stop.
 out.eligible=still and (gathering or brewing)
 out.gathering=gathering;out.brewing_order=brewing;out.still=still
 out.reason=out.eligible and 'Checked recovery work; bounded simulation only' or 'No reachable still and gathering/brewing work'
 return out
end
