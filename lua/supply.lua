-- Stocks for drink and the well, and fixed work orders to fill them.
-- `p` comes from Python: save, site, orders (list of names from ORDERS below).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local ORDERS={
 brew_plants={job='CustomReaction',reaction='BREW_DRINK_FROM_PLANT'},
 brew_growths={job='CustomReaction',reaction='BREW_DRINK_FROM_PLANT_GROWTH'},
 barrels={job='MakeBarrel',material_category={'wood'}},
 wood_blocks={job='ConstructBlocks',material_category={'wood'}},
 bucket={job='MakeBucket',material_category={'wood'}},
 table={job='ConstructTable',material_category={'wood'}},
 chair={job='ConstructThrone',material_category={'wood'}},
 door={job='ConstructDoor',material_category={'wood'}},
 mechanism={job='ConstructMechanisms'},
 rope={job='MakeChain',material_category={'cloth'}},
}
local function usable(i)
 local f=i.flags
 return not (f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.rotten or f.on_fire or f.in_job or f.owned or f.hostile)
end
-- Residents eat and drink too (0.100.95): every mouth in the hold is counted, citizens and residents.
local out={plants=0,growths=0,drink=0,empty_barrels=0,blocks=0,citizens=#dfhack.units.getCitizens(false,true),
 still=false,carpenter=false,pending={}}
for _,i in ipairs(df.global.world.items.all) do
 local kind=df.item_type[i:getType()]
 if usable(i) then
  if kind=='PLANT' then out.plants=out.plants+i:getStackSize()
  elseif kind=='PLANT_GROWTH' then out.growths=out.growths+i:getStackSize()
  elseif kind=='DRINK' then out.drink=out.drink+i:getStackSize()
  elseif kind=='BLOCKS' then out.blocks=out.blocks+i:getStackSize()
  elseif (kind=='BARREL' or kind=='TOOL') and not i.flags.in_building and #dfhack.items.getContainedItems(i)==0 then
   if kind=='BARREL' or (i.getSubtype and dfhack.items.getSubtypeDef(i:getType(),i:getSubtype()) and
     dfhack.items.getSubtypeDef(i:getType(),i:getSubtype()).id=='ITEM_TOOL_LARGE_POT') then
    out.empty_barrels=out.empty_barrels+1
   end
  end
 end
end
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==df.building_type.Workshop and b:getBuildStage()==b:getMaxBuildStage() then
  if b:getSubtype()==df.workshop_type.Still then out.still=true end
  if b:getSubtype()==df.workshop_type.Carpenters then out.carpenter=true end
 end
end
-- Our orders and whether the game has started them: a watchdog in Python
-- notices orders that stay approved but never become active.
out.orders={}
for name,spec in pairs(ORDERS) do
 for _,o in ipairs(df.global.world.manager_orders.all) do
  if (o.amount_left>0 or o.amount_total==0) and df.job_type[o.job_type]==spec.job
   and (not spec.reaction or o.reaction_name==spec.reaction) then
   out.pending[name]=(out.pending[name] or 0)+o.amount_left
   -- 0.100.439: DFHack's ready-made brewing orders go on until 3,000 drinks are in store, whatever the fort's size: Hallcages kept
   -- 3,000 for 83 dwarves, five to a barrel, and 333 barrels stood on its floors. The most is what the fort wants to keep.
   if p.drink_most and name:find('brew') then for _,c in ipairs(o.item_conditions) do
    if c.item_type==df.item_type.DRINK and c.compare_type==df.logic_condition_type.AtMost and c.compare_val~=p.drink_most then
     if not out.drink_most_was then out.drink_most_was=c.compare_val end c.compare_val=p.drink_most end end end
   -- An order whose own conditions hold it back is waiting as it should: it is never switched on by hand.
   table.insert(out.orders,{id=o.id,name=name,left=o.amount_left,validated=o.status.validated,active=o.status.active,
    held=(not o.status.active and #o.item_conditions>0) or nil})
  end
 end
end
-- The well's other parts: a chain or rope, and a mechanism.
out.chains,out.mechanisms=0,0
for _,i in ipairs(df.global.world.items.other.CHAIN) do
 if usable(i) and not i.flags.in_building then out.chains=out.chains+1 end
end
for _,i in ipairs(df.global.world.items.other.TRAPPARTS) do
 if usable(i) and not i.flags.in_building then out.mechanisms=out.mechanisms+1 end
end
out.mechanic,out.clothier=false,false
for _,b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 if b:getBuildStage()==b:getMaxBuildStage() then
  if b:getSubtype()==df.workshop_type.Mechanics then out.mechanic=true end
  if b:getSubtype()==df.workshop_type.Clothiers then out.clothier=true end
 end
end
out.hard_boulders=0
for _,i in ipairs(df.global.world.items.other.BOULDER) do
 if usable(i) then
  local mi=dfhack.matinfo.decode(i)
  if mi and mi.material and mi.material.flags.IS_STONE and not mi.material.flags.IS_GLASS then out.hard_boulders=out.hard_boulders+1 end
 end
end
out.buckets=0
for _,i in ipairs(df.global.world.items.other.BUCKET) do
 if usable(i) and not i.flags.in_building then out.buckets=out.buckets+1 end
end
out.manager=#dfhack.units.getUnitsByNobleRole('MANAGER')>0
-- Free items for the stock table: not placed, not claimed, not forbidden.
-- `p.count` maps a stock name to item types; stacks count by size.
out.free={}
-- A type may name a tool's kind: 'TOOL:ITEM_TOOL_BOOKCASE' (0.77.0).
local function tool_index(id)
 for idx,d in ipairs(df.global.world.raws.itemdefs.tools) do if d.id==id then return idx end end
 return -2
end
for name,types in pairs(p.count or {}) do
 local n=0
 for _,spec in ipairs(types) do
  -- 'EMPTY:' (0.100.179): only containers with nothing in them count. 539 barrels were counted as free with 538 of
  -- them full, so no barrel was made while the brewers and cooks had one empty barrel between them.
  local empty=false
  if spec:sub(1,6)=='EMPTY:' then empty=true;spec=spec:sub(7) end
  -- '@class' (0.100.192): only items of one kind of material: CLOTH@silk, CLOTH@plant, CLOTH@yarn, THREAD@plant,
  -- PLANT@thread (thread plants), BAR@metal.
  local cls
  spec,cls=spec:match('^([^@]+)@?(.*)$')
  if cls=='' then cls=nil end
  local function of_class(i)
   if not cls then return true end
   local mi=dfhack.matinfo.decode(i)
   if not mi then return false end
   if cls=='silk' then return mi.material.flags.SILK
   elseif cls=='yarn' then return mi.material.flags.YARN
   elseif cls=='plant' then return mi.plant~=nil and not mi.material.flags.SILK
   elseif cls=='thread' then return mi.plant~=nil and mi.plant.flags.THREAD
   elseif cls=='metal' then return mi.inorganic~=nil
   -- 0.100.278: plaster powder, and gypsum (any stone of the GYPSUM reaction class) for it.
   elseif cls=='plaster' then return mi.inorganic~=nil and mi.inorganic.id=='PLASTER'
   elseif cls=='gypsum' then
    for _,c in ipairs(mi.material.reaction_class) do if c.value=='GYPSUM' then return true end end
    return false
   end
   return false
  end
  local t,sub=spec:match('^([^:]+):?(.*)$')
  local subidx=sub~='' and tool_index(sub) or nil
  local kind=df.items_other_id[t] and t or 'IN_PLAY'
  for _,i in ipairs(df.global.world.items.other[kind]) do
   if df.item_type[i:getType()]==t and (not subidx or i:getSubtype()==subidx) and usable(i) and not i.flags.in_building and not i.flags.construction
     and not (empty and #dfhack.items.getContainedItems(i)>0) and of_class(i)
     -- 0.100.226: a thread counts only whole and collected (a loom needs 15000; part-used threads, and 10790 spider
     -- webs still hanging in the caverns counted as silk thread, sent the weavers to cancel again and again)
     and not (t=='THREAD' and ((i.dimension or 0)<15000 or i.flags.spider_web))
     -- 0.100.424: nor what lies in a hospital's coffers, which only the doctors may use
     and not ((t=='THREAD' or t=='CLOTH') and (function() local h=dfhack.items.getHolderBuilding(i) return h~=nil and h:getType()==df.building_type.Box end)()) then
    n=n+i:getStackSize()
   end
  end
 end
 out.free[name]=n
end
out.logs=0
for _,i in ipairs(df.global.world.items.other.WOOD) do if usable(i) then out.logs=out.logs+1 end end
if p.recheck then dfhack.run_command('orders','recheck');out.rechecked=true end
-- Fallback for orders the game never starts: switch them on directly.
out.activated={}
for _,id in ipairs(p.activate or {}) do
 for _,o in ipairs(df.global.world.manager_orders.all) do
  if o.id==id and o.status.validated and not o.status.active then o.status.active=true;table.insert(out.activated,id) end
 end
end
-- 0.100.334: every order still waiting for the manager's approval, by id (the manager at Brassvessels worked as a miner
-- and approved nothing for hours: 32 orders waited, wool, milk, gems, instruments, toys and clay among them).
out.unvalidated={}
for _,o in ipairs(df.global.world.manager_orders.all) do
 if not o.status.validated and o.amount_left>0 then table.insert(out.unvalidated,o.id) end
end
out.validated=0
if p.validate then
 for _,o in ipairs(df.global.world.manager_orders.all) do
  if not o.status.validated then o.status.validated=true;out.validated=out.validated+1 end
 end
end
out.placed={}
for _,want in ipairs(p.orders or {}) do
 local spec=ORDERS[want.name]
 if not spec then error('Unknown supply order') end
 local amount=math.max(1,math.min(20,math.floor(tonumber(want.amount) or 1)))
 local order={job=spec.job,amount_total=amount,reaction=spec.reaction,material_category=spec.material_category}
 dfhack.run_command('workorder',json.encode(order))
 table.insert(out.placed,{name=want.name,amount=amount})
end
print('SUPPLY_RESULT:'..json.encode(out))
