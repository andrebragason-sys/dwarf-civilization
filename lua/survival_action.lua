-- Bounded survival operations. No model-supplied commands or job definitions.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end
local function emit(v) print('SURVIVAL_RESULT:'..require('json').encode(v)) end
local s=snapshot()
local anchor
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==df.building_type.Wagon then anchor={x=b.centerx,y=b.centery,z=b.z}; break end
end
if not anchor then emit({status='blocked',reason='No embark anchor',choices={}}); return end
local empty=0;local drink=0;local brewable={PLANT=0,PLANT_GROWTH=0}
local citizens=dfhack.units.getCitizens(true,true)
for _,i in ipairs(df.global.world.items.all) do
 local t=df.item_type[i:getType()]
 if brewable[t] then
  local f=i.flags;local x,y,z=dfhack.items.getPosition(i);local q=x and {x=x,y=y,z=z}
  if not (f.in_job or f.in_building or f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.owned
    or f.rotten or f.on_fire or f.hostile) and q and dfhack.maps.canWalkBetween(anchor,q) then
   local mi=dfhack.matinfo.decode(i)
   if mi and mi.material then
    for _,product in ipairs(mi.material.reaction_product.id) do
     if product.value=='DRINK_MAT' then brewable[t]=brewable[t]+1;break end
    end
   end
  end
 end
 if i:getType()==df.item_type.DRINK then
  local f=i.flags;local x,y,z=dfhack.items.getPosition(i)
  if x and x>=0 and not (f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.rotten or f.on_fire or f.owned or f.hostile) then
   for _,u in ipairs(citizens) do
    if dfhack.maps.canWalkBetween(u.pos,{x=x,y=y,z=z}) then drink=drink+i:getStackSize();break end
   end
  end
 end
 if i:getType()==df.item_type.BARREL then
  local f=i.flags
  local x,y,z=dfhack.items.getPosition(i)
  if x and x>=0 and not (f.in_job or f.in_building or f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.owned or f.on_fire or f.hostile or f.rotten)
   and #dfhack.items.getContainedItems(i)==0 and dfhack.maps.canWalkBetween(anchor,{x=x,y=y,z=z}) then empty=empty+1 end
 end
end
local pending={};local still=false;local stills={};local orders={};local usable_still=false
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==df.building_type.Workshop and b:getSubtype()==df.workshop_type.Still then
  local complete=b:getBuildStage()==b:getMaxBuildStage()
  local reachable=dfhack.maps.canWalkBetween(anchor,{x=b.centerx,y=b.centery,z=b.z})
  still=true;usable_still=usable_still or (complete and reachable)
  table.insert(stills,{id=b.id,complete=complete,reachable=reachable}) end
end
for _,o in ipairs(df.global.world.manager_orders.all) do
 if o.amount_left>0 or o.amount_total==0 then
  pending[df.job_type[o.job_type]]=true
  if o.reaction_name~='' then pending[o.reaction_name]=true end
  table.insert(orders,{id=o.id,job=df.job_type[o.job_type],reaction=o.reaction_name,left=o.amount_left,
   validated=o.status.validated,active=o.status.active,
   item_condition_count=#o.item_conditions,order_condition_count=#o.order_conditions})
 end
end
local shrubs={};local designated=0
for x=anchor.x-15,anchor.x+15 do for y=anchor.y-15,anchor.y+15 do
 local q={x=x,y=y,z=anchor.z};local f,o=dfhack.maps.getTileFlags(q)
 if f and not f.hidden and f.flow_size==0 and o.building==0 and
  df.tiletype.attrs[dfhack.maps.getTileType(q)].shape==df.tiletype_shape.SHRUB
  and dfhack.maps.canWalkBetween(anchor,q) then
  if f.dig==df.tile_dig_designation.No then table.insert(shrubs,q) else designated=designated+1 end
 end
end end
local gather_candidates={}
for i=1,math.min(8,#shrubs) do table.insert(gather_candidates,shrubs[i]) end
-- A GatherPlants job is linked into the world's live job list with its target
-- coordinate in job.pos. The plant tile designation can be consumed when the
-- job is created, so check the live job list before calling the target idle.
local gather_jobs_by_position={}
local jobs=df.global.world.jobs and df.global.world.jobs.list
if jobs and df.job_type.GatherPlants then
 for _,job in require('utils').listpairs(jobs) do
  if job and job.job_type==df.job_type.GatherPlants and job.pos then
   local key=job.pos.x..','..job.pos.y..','..job.pos.z
   gather_jobs_by_position[key]=job.id or true
  end
 end
end
local gather_observations={}
for _,q in ipairs(p.gather_targets or {}) do
 local f=dfhack.maps.getTileFlags(q)
 local state='unknown'
 local key=q.x..','..q.y..','..q.z
 local job_id=gather_jobs_by_position[key]
 if f and not f.hidden then
  if df.tiletype.attrs[dfhack.maps.getTileType(q)].shape~=df.tiletype_shape.SHRUB then state='absent'
  elseif job_id then state='queued'
  elseif f.dig==df.tile_dig_designation.Default then state='designated'
  else state='undesignated' end
 end
 table.insert(gather_observations,{x=q.x,y=q.y,z=q.z,state=state,job_id=job_id})
end
local site
if not still then
 for x=anchor.x-10,anchor.x+10 do
  for y=anchor.y-10,anchor.y+10 do
   local valid=true
   for dx=0,2 do for dy=0,2 do
    local q={x=x+dx,y=y+dy,z=anchor.z};local f,o=dfhack.maps.getTileFlags(q)
    if not f or f.hidden or f.flow_size>0 or f.water_table or o.building~=0 or
     f.dig~=df.tile_dig_designation.No or df.tiletype.attrs[dfhack.maps.getTileType(q)].shape~=df.tiletype_shape.FLOOR
     or not dfhack.maps.canWalkBetween(anchor,q) then valid=false end
   end end
   if valid then site={x=x,y=y,z=anchor.z}; break end
  end
  if site then break end
 end
end
local choices={}
local water=observe_water(anchor)
local blockers={}
if s.manager_count==0 then table.insert(blockers,'No living manager assigned; manager-order recovery unavailable') end
if water.liquid_tiles==0 and water.frozen_tiles>0 then table.insert(blockers,'Nearby surveyed water is frozen; buckets alone cannot restore drinking water') end
if water.reachable_empty_buckets==0 then table.insert(blockers,'No reachable empty bucket observed for patient water delivery') end
if #water.shore_candidates==0 and #water.wells==0 then table.insert(blockers,'No reachable shore candidate or well observed in the bounded survey') end
local function add(id,reason) table.insert(choices,{id=id,reason=reason}) end
if water.reachable_empty_buckets<2 and not pending.MakeBucket and s.manager_count>0
 and (s.workshops.Carpenters or 0)>0 and (s.inventory.WOOD or 0)>=12 then
 add('make_buckets','Queue two wooden buckets for water delivery; this does not create or certify a water source')
end
local seedwatch=require('plugins.seedwatch')
if not seedwatch.isEnabled() then add('protect_seeds','Enable installed seedwatch to protect seed stocks from cooking') end
if drink<math.max(30,s.citizens*10) then
 if not still and site and p.surface_workshops and (s.inventory.WOOD or 0)>10 then add('build_still','No still; checked 3x3 reachable surface footprint available') end
 if empty<2 and not pending.MakeBarrel and s.manager_count>0 and (s.workshops.Carpenters or 0)>0 and (s.inventory.WOOD or 0)>=13 then add('make_barrels','Need empty brewing containers; queue three wooden barrels') end
 if brewable.PLANT+brewable.PLANT_GROWTH<5 and designated<5 and #shrubs>0 then add('gather_plants','Low reachable brewable ingredients; designate up to eight reachable shrubs near the embark. Harvest is not guaranteed brewable') end
 if brewable.PLANT>0 and empty>0 and usable_still and s.manager_count>0
  and not pending.BREW_DRINK_FROM_PLANT then add('brew_plants','Queue up to five plant brewing jobs bounded by reachable brewable stacks and empty barrels') end
 if brewable.PLANT_GROWTH>0 and empty>0 and usable_still and s.manager_count>0
  and not pending.BREW_DRINK_FROM_PLANT_GROWTH then add('brew_fruit','Queue up to five fruit brewing jobs bounded by reachable brewable stacks and empty barrels') end
end
if p.mode=='inspect' then emit({status='observed',choices=choices,drink=drink,total_drink=s.supplies.DRINK or 0,
 manager_count=s.manager_count,
 gather_candidates=gather_candidates,gather_observations=gather_observations,
 paused=s.paused,citizens=s.citizens,minimum_drink_reserve=math.max(2,s.citizens*2),
 drink_caveat='Reachable by at least one living citizen; access for every citizen is not established',
 empty_barrels=empty,plant_stock=s.supplies.PLANT or 0,designated_shrubs=designated,pending=pending,
 stills=stills,orders=orders,brewable_stacks=brewable,seedwatch_enabled=seedwatch.isEnabled(),water=water,blockers=blockers}); return end
if p.mode~='execute' then error('Unknown survival mode') end
local allowed=false
for _,c in ipairs(choices) do if c.id==p.action then allowed=true end end
if not allowed then emit({status='blocked',reason='Action prerequisites changed'});return end
if p.action=='protect_seeds' then
 dfhack.run_command('enable','seedwatch');emit({status=seedwatch.isEnabled() and 'verified' or 'uncertain'});return
end
if p.action=='build_still' then
 local b,err=dfhack.buildings.constructBuilding{type=df.building_type.Workshop,subtype=df.workshop_type.Still,pos=site}
 if not b then error(err or 'Could not place still') end
 emit({status='queued',building_id=b.id});return
end
if p.action=='gather_plants' then
 local targets=p.gather_targets or {}
 if #targets<1 or #targets>8 then error('Missing bounded gathering intent') end
 -- Recheck every intended target before writing any designation. Do not
 -- silently choose new plants if the world changed during inference.
 local seen={}
 for _,q in ipairs(targets) do
  local key=q.x..','..q.y..','..q.z
  local valid=false
  for _,candidate in ipairs(shrubs) do
   if q.x==candidate.x and q.y==candidate.y and q.z==candidate.z then valid=true;break end
  end
  if not valid or seen[key] then emit({status='blocked',reason='Gathering targets changed; no designations sent'});return end
  seen[key]=true
 end
 for _,q in ipairs(targets) do dfhack.maps.getTileFlags(q).dig=df.tile_dig_designation.Default
  dfhack.maps.getTileBlock(q).flags.designated=true end
 emit({status='designated',count=#targets,targets=targets});return
end
local before={};for _,o in ipairs(df.global.world.manager_orders.all) do before[o.id]=true end
if p.action=='make_barrels' then
 dfhack.run_command('workorder',require('json').encode({job='MakeBarrel',amount_total=3,material_category={'wood'}}))
elseif p.action=='make_buckets' then
 dfhack.run_command('workorder',require('json').encode({job='MakeBucket',amount_total=2,material_category={'wood'}}))
elseif p.action=='brew_plants' or p.action=='brew_fruit' then
 local reaction=p.action=='brew_fruit' and 'BREW_DRINK_FROM_PLANT_GROWTH' or 'BREW_DRINK_FROM_PLANT'
 local found=false
 for _,r in ipairs(df.global.world.raws.reactions.reactions) do if r.code==reaction then found=true end end
 if not found then error('Installed brewing reaction not found') end
 local count=math.min(5,empty,p.action=='brew_fruit' and brewable.PLANT_GROWTH or brewable.PLANT)
 dfhack.run_command('workorder',require('json').encode({job='CustomReaction',reaction=reaction,amount_total=count}))
end
local ids={};for _,o in ipairs(df.global.world.manager_orders.all) do if not before[o.id] then table.insert(ids,o.id) end end
emit({status=#ids==1 and 'queued' or 'uncertain',order_ids=ids})
