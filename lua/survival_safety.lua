-- Food/drink access by connected citizen group, not inaccessible fortress totals.
local function survival_safety()
 local citizens=dfhack.units.getCitizens(true,true)
 local result={year=df.global.cur_year,tick=df.global.cur_year_tick,needs={},groups={},citizen_ids={},dire_need_ids={},safe=true,food=0,drink=0,max_thirst=0,max_hunger=0}
 for _,u in ipairs(citizens) do
  table.insert(result.citizen_ids,u.id)
  table.insert(result.needs,{unit_id=u.id,hunger_timer=u.counters2.hunger_timer,thirst_timer=u.counters2.thirst_timer,dire_hunger=u.counters2.hunger_timer>=60000,dire_thirst=u.counters2.thirst_timer>=40000})
  result.max_thirst=math.max(result.max_thirst,u.counters2.thirst_timer)
  result.max_hunger=math.max(result.max_hunger,u.counters2.hunger_timer)
  if u.counters2.hunger_timer>=60000 or u.counters2.thirst_timer>=40000 then
   table.insert(result.dire_need_ids,u.id);result.safe=false
  end
  local group
  for _,g in ipairs(result.groups) do if dfhack.maps.canWalkBetween(u.pos,g.anchor) then group=g;break end end
  if not group then group={anchor={x=u.pos.x,y=u.pos.y,z=u.pos.z},citizens={},food=0,drink=0};table.insert(result.groups,group) end
  table.insert(group.citizens,u.id)
 end
 local raw_types={PLANT=true,PLANT_GROWTH=true}
 -- Prepared fish and butchered meat are edible item classes; their creature
 -- material flags are not a raw-plant edibility test. FISH_RAW is excluded.
 local prepared_types={FOOD=true,MEAT=true,FISH=true,CHEESE=true}
 -- 0.100.305: only the item lists that can hold food or drink, not every item in the world. Run every three seconds,
 -- the walk over all 46,000 items held the game still for a fifth of a second each time: a stall every few seconds.
 local lists={}
 for _,k in ipairs({'DRINK','FOOD','MEAT','FISH','CHEESE','PLANT','PLANT_GROWTH'}) do
  local v=df.global.world.items.other[k]
  if v then table.insert(lists,v) end
 end
 for _,list in ipairs(lists) do for _,i in ipairs(list) do
  local kind=df.item_type[i:getType()];local f=i.flags
  if (kind=='DRINK' or prepared_types[kind] or raw_types[kind]) and not
   (f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.hostile or f.on_fire or f.rotten or f.owned or f.in_job) then
   local edible=prepared_types[kind]
   if raw_types[kind] then local mi=dfhack.matinfo.decode(i);edible=mi and mi.material and mi.material.flags.EDIBLE_RAW end
   if edible or kind=='DRINK' then
    local x,y,z=dfhack.items.getPosition(i)
    if x and x>=0 then
     local counted=false
     for _,g in ipairs(result.groups) do if dfhack.maps.canWalkBetween(g.anchor,{x=x,y=y,z=z}) then
      local key=kind=='DRINK' and 'drink' or 'food';g[key]=g[key]+i:getStackSize()
      if not counted then result[key]=result[key]+i:getStackSize();counted=true end
     end end
    end
   end
  end
 end end
 if #citizens==0 then result.safe=false end
 for _,g in ipairs(result.groups) do
  g.minimum_food=math.max(2,#g.citizens*2);g.minimum_drink=math.max(2,#g.citizens*2)
  g.safe=g.food>=g.minimum_food and g.drink>=g.minimum_drink
  if not g.safe then result.safe=false end
 end
 table.sort(result.citizen_ids);table.sort(result.dire_need_ids)
 return result
end
