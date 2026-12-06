-- Synthetic-only native Lua fixture. All game APIs are shadowed by locals;
-- action APIs throw if called. No real game object is exposed to the observer.
local function fixture(name)
 local defs={DRINK=1,FISH=2,FISH_RAW=3,MEAT=4,PLANT=5,PLANT_GROWTH=6,FOOD=7,CHEESE=8}
 local items,citizens={},{}
 local df={item_type={},building_type={Workshop=1},workshop_type={Still=1},
  tile_dig_designation={Default=0},tiletype_shape={SHRUB=1},tiletype={attrs={[1]={shape=1}}},
  global={pause_state=true,cur_year=1,cur_year_tick=100,plotinfo={site_id=1},
   world={cur_savegame={save_dir='synthetic'},items={all=items,other={DRINK={}}},
    buildings={all={}},plants={all={}},manager_orders={all={}}}}}
 for kind,id in pairs(defs) do df.item_type[id]=kind end
 local function citizen(id,x,hunger,thirst,labors)
  return {id=id,pos={x=x,y=1,z=1},adult=true,status={labors=labors or {}},
   counters2={hunger_timer=hunger or 0,thirst_timer=thirst or 0}}
 end
 local function add(kind,count,x,flags,raw_edible)
  local item={id=#items+1,kind=kind,count=count,x=x,flags=flags or {},raw_edible=raw_edible}
  function item:getType()return defs[self.kind]end
  function item:getStackSize()return self.count end
  table.insert(items,item)
  if kind=='DRINK' then table.insert(df.global.world.items.other.DRINK,item) end
  return item
 end
 if name=='groups' then
  citizens={citizen(11,1),citizen(12,2)}
  add('FOOD',2,1);add('DRINK',2,2)
 elseif name=='needs_ok' then
  citizens={citizen(11,1,59999,39999)};add('FOOD',2,1);add('DRINK',2,1)
 elseif name=='hunger_limit' then
  citizens={citizen(11,1,60000,0)};add('FOOD',2,1);add('DRINK',2,1)
 elseif name=='thirst_limit' then
  citizens={citizen(11,1,0,40000)};add('FOOD',2,1);add('DRINK',2,1)
 elseif name=='raw_plants' then
  citizens={citizen(11,1)};add('PLANT',3,1,{},false);add('PLANT_GROWTH',2,1,{},true);add('DRINK',2,1)
 elseif name=='filtered' then
  citizens={citizen(11,1)}
  local flags={
   {forbid=true},{dump=true},{removed=true},{garbage_collect=true},{trader=true},
   {hostile=true},{on_fire=true},{rotten=true},{owned=true},{in_job=true},
  }
  for _,f in ipairs(flags) do add('FOOD',3,1,f,false);add('DRINK',3,1,f,false) end
 elseif name=='monitor_baseline' then
  citizens={citizen(11,1)};add('FOOD',2,1);add('DRINK',2,1)
 elseif name:match('recovery') then
  local thirst=name=='recovery_thirst_limit' and 25000 or 0
  local hunger=name=='recovery_hunger_limit' and 50000 or 0
  local labors={BREWER=true,HERBALIST=true}
  if name=='recovery_no_brewer' then labors={HERBALIST=true} end
  if name=='recovery_no_herbalist' then labors={BREWER=true} end
  if name=='recovery_separated' then citizens={citizen(11,1,hunger,thirst,labors),citizen(12,2,hunger,thirst,labors)}
  else citizens={citizen(11,1,hunger,thirst,labors)} end
  add('FOOD',2,1);add('DRINK',0,1)
  if name~='recovery_no_still' then
   table.insert(df.global.world.buildings.all,{centerx=1,centery=1,z=1,
    getType=function()return 1 end,getSubtype=function()return 1 end})
  end
  if name=='recovery_gathering' or name=='recovery_no_still' then
   df.global.world.plants={all={{pos={x=1,y=1,z=1}}}}
  end
  if name=='recovery_queued' or name=='recovery_bad_order' then
   local order={reaction_name='BREW_DRINK_FROM_PLANT',amount_left=1,item_conditions={},order_conditions={}}
   if name=='recovery_bad_order' then order.item_conditions={{}} end
   table.insert(df.global.world.manager_orders.all,order)
  end
  if name=='recovery_no_food' then items[1].flags.forbid=true end
 else -- prepared fish and butchered meat are edible regardless of raw flags
  citizens={citizen(11,1)};add('FISH',2,1,{},false);add('FISH_RAW',90,1,{},false)
  add('MEAT',3,1,{},false);add('DRINK',2,1)
 end
 local dfhack={
  isMapLoaded=function()return true end,
  world={isFortressMode=function()return true end},
  maps={canWalkBetween=function(a,b)return a.x==b.x end,
   getTileFlags=function()return {hidden=false,flow_size=0,dig=0}end,getTileType=function()return 1 end},
  units={getCitizens=function()return citizens end,isAdult=function(u)return u.adult end},
  items={getPosition=function(i)return i.x,1,1 end},
  matinfo={decode=function(i)return {material={flags={EDIBLE_RAW=i.raw_edible}}}end},
  gui={getCurFocus=function()return {'dwarfmode/Default'}end},
  run_command=function()error('Synthetic fixture forbids game commands')end,
  timeout=function()error('Synthetic fixture forbids timer actions')end,
 }
 local function require(name)
  if name=='plugins.autolabor' then
   return {isEnabled=function()return true end,autolabor_getMode=function()return 1 end}
  end
  return _G.require(name)
 end
 return df,dfhack,require,citizens
end

local cases={}
for _,name in ipairs({'prepared','raw_plants','filtered','groups','needs_ok','hunger_limit','thirst_limit',
 'recovery_gathering','recovery_queued','recovery_no_still','recovery_no_brewer',
 'recovery_no_herbalist','recovery_separated','recovery_thirst_limit','recovery_hunger_limit',
 'recovery_bad_order','recovery_no_food'}) do
 local df,dfhack,require,citizens=fixture(name)
 local safety,recovery_fn=(function()
  -- SAFETY_SOURCE_INSERT
  -- RECOVERY_SOURCE_INSERT
  return survival_safety(),survival_recovery
 end)()
 if name=='prepared' then
  assert(safety.food==5 and safety.drink==2 and safety.safe==true)
 elseif name=='raw_plants' then
  assert(safety.food==2 and safety.drink==2 and safety.safe==true)
 elseif name=='filtered' then
  assert(safety.food==0 and safety.drink==0 and safety.safe==false)
 elseif name=='groups' then
  assert(safety.food==2 and safety.drink==2 and #safety.groups==2 and safety.safe==false)
  assert(safety.groups[1].safe==false and safety.groups[2].safe==false)
 elseif name=='needs_ok' then
  assert(safety.safe==true and #safety.dire_need_ids==0)
 elseif name=='hunger_limit' then
  assert(safety.safe==false and #safety.dire_need_ids==1 and safety.dire_need_ids[1]==11)
 elseif name=='thirst_limit' then
  assert(safety.safe==false and #safety.dire_need_ids==1 and safety.dire_need_ids[1]==11)
 elseif name:match('recovery') then
  local recovery=recovery_fn(safety)
  if name=='recovery_gathering' then
   assert(recovery.eligible==true and recovery.gathering==true and recovery.still==true)
  elseif name=='recovery_queued' then
   assert(recovery.eligible==true and recovery.brewing_order==true and recovery.still==true)
  else assert(recovery.eligible==false) end
  table.insert(cases,{name=name,food=safety.food,drink=safety.drink,safe=safety.safe,
   recovery_eligible=recovery.eligible,reason=recovery.reason,passed=true})
  goto continue
 end
 table.insert(cases,{name=name,food=safety.food,drink=safety.drink,safe=safety.safe,
  citizen_ids=safety.citizen_ids,dire_need_ids=safety.dire_need_ids,passed=true})
 ::continue::
end

local function run_monitor(name,source)
 local df,dfhack,require,citizens=fixture(name)
 local captured
 local env=setmetatable({df=df,dfhack=dfhack,require=require,
  print=function(value)captured=value end},{__index=_G})
 env._G=env -- isolate monitor runtime metadata from the host Lua globals
 local chunk=assert(load(source,'synthetic-survival-monitor','t',env))
 chunk()
 local marker='MAINTENANCE_RESULT:'
 return require('json').decode(captured:match(marker..'(.*)'))
end
local function run_recovery_budget(source)
 local df,dfhack,require=fixture('recovery_gathering')
 local captured
 local env=setmetatable({df=df,dfhack=dfhack,require=require,
  print=function(value)captured=value end},{__index=_G})
 env._G=env
 local chunk=assert(load(source,'synthetic-recovery-budget','t',env))
 chunk()
 local marker='MAINTENANCE_RESULT:'
 local first=require('json').decode(captured:match(marker..'(.*)'))
 df.global.cur_year_tick=df.global.cur_year_tick+2400
 chunk()
 local expired=require('json').decode(captured:match(marker..'(.*)'))
 return first,expired
end
-- Progress restarts the stall window; a stall or the total limit still holds.
local function run_progress_budget(source)
 local df,dfhack,require=fixture('recovery_gathering')
 local captured
 local env=setmetatable({df=df,dfhack=dfhack,require=require,
  print=function(value)captured=value end},{__index=_G})
 env._G=env
 local chunk=assert(load(source,'synthetic-progress-budget','t',env))
 local drink=df.global.world.items.all[2]
 assert(drink.kind=='DRINK')
 local function at(tick,stock)
  df.global.cur_year_tick=100+tick;drink.count=stock;chunk()
  return require('json').decode(captured:match('MAINTENANCE_RESULT:(.*)'))
 end
 assert(at(0,0).emergency_hold==false)
 assert(at(2000,1).emergency_hold==false)
 local extended=at(4000,1)
 assert(extended.emergency_hold==false and extended.survival_safety.recovery.stalled_ticks==2000)
 -- Falling and regaining the same stock is not new progress.
 at(4100,0)
 local stalled=at(4400,1)
 assert(stalled.emergency_hold==true and stalled.hold_reason:match('no new progress'))
 env.dc_survival_recovery_budget=nil
 for step=0,8 do at(step*2000,1);env.dc_survival_recovery_budget.progressed=df.global.cur_year*403200+df.global.cur_year_tick end
 local capped=at(16800,1)
 assert(capped.emergency_hold==true and capped.hold_reason:match('total time limit'))
end
local baseline_source=[=[-- MONITOR_BASELINE_SOURCE]=]
local recovery_source=[=[-- MONITOR_RECOVERY_SOURCE]=]
local failed_source=[=[-- MONITOR_FAILED_SOURCE]=]
local override_source=[=[-- MONITOR_OVERRIDE_SOURCE]=]
local continuous_source=[=[-- MONITOR_CONTINUOUS_SOURCE]=]
local monitor=run_monitor('monitor_baseline',baseline_source)
assert(monitor.survival_safety.safe==true)
assert(#monitor.survival_safety.citizen_ids==1 and monitor.survival_safety.citizen_ids[1]==11)
assert(#monitor.survival_safety.missing_baseline_ids==1 and monitor.survival_safety.missing_baseline_ids[1]==99)
assert(monitor.emergency_hold==true and monitor.paused==true and #monitor.changes==0)
local recovery_monitor,recovery_expired=run_recovery_budget(recovery_source)
assert(recovery_monitor.survival_safety.recovery.eligible==true)
assert(recovery_monitor.emergency_hold==false and recovery_monitor.paused==true)
assert(recovery_monitor.survival_safety.recovery.elapsed_ticks==0)
assert(recovery_monitor.survival_safety.recovery.maximum_ticks==2400)
assert(#recovery_monitor.changes==0)
assert(recovery_expired.survival_safety.recovery.eligible==true)
assert(recovery_expired.survival_safety.recovery.elapsed_ticks==2400)
assert(recovery_expired.emergency_hold==true and recovery_expired.paused==true)
assert(#recovery_expired.changes==0)
run_progress_budget(recovery_source)
-- Short of drink, but every citizen can walk to open fresh water: time may move.
-- Salt water, or a thirsty dwarf, still holds.
local function run_water(source,salt,thirst)
 local df,dfhack,require,citizens=fixture(thirst and 'thirst_limit' or 'recovery_no_still')
 df.tile_liquid={Water=0,Magma=1}
 dfhack.maps.canWalkBetween=function() return true end
 dfhack.timeout=function() end -- the override path schedules its re-pause lease
 dfhack.maps.getTileFlags=function(q)
  if q.x==3 and q.y==1 and q.z==1 then return {hidden=false,flow_size=7,liquid_type=0,water_salt=salt} end
  return {hidden=false,flow_size=0,dig=0}
 end
 local captured
 local env=setmetatable({df=df,dfhack=dfhack,require=require,print=function(v)captured=v end},{__index=_G})
 env._G=env
 assert(load(source,'synthetic-water','t',env))()
 return require('json').decode(captured:match('MAINTENANCE_RESULT:(.*)'))
end
local fresh=run_water(failed_source,false,false)
assert(fresh.danger==false)
assert(fresh.emergency_hold==false and fresh.survival_safety.water.verified==true)
assert(run_water(failed_source,true,false).emergency_hold==true)
assert(run_water(failed_source,false,true).emergency_hold==true)
local continuous=run_water(continuous_source,false,true)
assert(continuous.paused==false and continuous.danger==true) -- no timeout lease was scheduled (timeout is a no-op here)
local carried=run_water(override_source,false,true)
assert(carried.emergency_hold==false and carried.danger==true and carried.overridden==true and carried.paused==false)
local failed_monitor=run_monitor('recovery_bad_order',failed_source)
assert(failed_monitor.survival_safety.recovery.eligible==false)
assert(failed_monitor.emergency_hold==true and failed_monitor.paused==true)
assert(#failed_monitor.changes==0)
local report={cases=cases,monitor={safe=monitor.survival_safety.safe,
 citizen_ids=monitor.survival_safety.citizen_ids,
 missing_baseline_ids=monitor.survival_safety.missing_baseline_ids,
 emergency_hold=monitor.emergency_hold,paused=monitor.paused,changes=monitor.changes,passed=true},
 recovery_monitor={eligible=recovery_monitor.survival_safety.recovery.eligible,
 emergency_hold=recovery_monitor.emergency_hold,paused=recovery_monitor.paused,
 elapsed_ticks=recovery_monitor.survival_safety.recovery.elapsed_ticks,
 maximum_ticks=recovery_monitor.survival_safety.recovery.maximum_ticks,
 changes=recovery_monitor.changes,passed=true},
 recovery_expired={eligible=recovery_expired.survival_safety.recovery.eligible,
 emergency_hold=recovery_expired.emergency_hold,paused=recovery_expired.paused,
 elapsed_ticks=recovery_expired.survival_safety.recovery.elapsed_ticks,
 changes=recovery_expired.changes,passed=true},
 failed_monitor={eligible=failed_monitor.survival_safety.recovery.eligible,
 emergency_hold=failed_monitor.emergency_hold,paused=failed_monitor.paused,
 changes=failed_monitor.changes,passed=true}}
print('SURVIVAL_SAFETY_FIXTURE_RESULT:'..require('json').encode(report))
