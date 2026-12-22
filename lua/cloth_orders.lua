-- Plant and cloth work orders kept sensible (0.100.239; owner 2026-12-19 08:24: "Make sure ollama make sensible decisions
-- when it comes to plant and cloth orders"). Old standing orders (Brassvessels' 6 ProcessPlants and 12-14 WeaveCloth)
-- kept sending the weavers and threshers off for thread and plants the fort did not have: about twenty cancels an hour.
-- Once a game day every manager order that turns plants into thread, thread into cloth, or cloth into goods is weighed
-- against what is really there for it: whole, collected thread of its kind (no spider webs, none part-used) a loom can
-- walk to; thread plants a farmer's workshop can walk to; cloth of its kind. An order with nothing to work from is
-- closed (its count set to none, as a player clicks it down); one asking for more than there is is cut to what there is.
-- p: {save, site, act}
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local RESERVE=p.reserve or 10
local out={orders={},closed={},trimmed={},threads={silk=0,plant=0,yarn=0},cloth={silk=0,plant=0,yarn=0},plants=0}

-- 0.100.424: thread and cloth lying in a hospital's coffers are the doctors' own; no weaver may take them. Hallcages counted the
-- five threads in its hospital as yarn and rope reed in store, and its weaver was sent for them and called off week after week.
local function coffer(i) local h=dfhack.items.getHolderBuilding(i) return h~=nil and h:getType()==df.building_type.Box end
local function free(i)
 local f=i.flags
 return not (f.forbid or f.in_job or f.trader or f.owned or f.dump or f.removed or f.construction or f.in_building
  or f.garbage_collect or f.rotten or f.spider_web or coffer(i))
end
local function group_of(kind)
 for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
  if w:getSubtype()==kind and w:getBuildStage()==w:getMaxBuildStage() then
   return dfhack.maps.getWalkableGroup(xyz2pos(w.centerx,w.centery,w.z))
  end
 end
end
local function reach(i,g)
 if not g or g==0 then return true end
 local x,y,z=dfhack.items.getPosition(i)
 return x~=nil and dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==g
end
local function kind_of(i)
 local mi=dfhack.matinfo.decode(i)
 if not mi then return nil end
 if mi.material.flags.SILK then return 'silk' elseif mi.material.flags.YARN then return 'yarn' elseif mi.plant then return 'plant' end
end
local loom=group_of(df.workshop_type.Loom)
local farmer=group_of(df.workshop_type.Farmers)
local clothier=group_of(df.workshop_type.Clothiers)

for _,i in ipairs(df.global.world.items.other.THREAD) do
 if free(i) and (i.dimension or 0)>=15000 and reach(i,loom) then
  local k=kind_of(i) if k then out.threads[k]=out.threads[k]+1 end
 end
end
for _,i in ipairs(df.global.world.items.other.CLOTH) do
 if free(i) and (i.dimension or 0)>=10000 and reach(i,clothier) then
  local k=kind_of(i) if k then out.cloth[k]=out.cloth[k]+1 end
 end
end
for _,i in ipairs(df.global.world.items.other.PLANT) do
 if free(i) and reach(i,farmer) then
  local mi=dfhack.matinfo.decode(i)
  if mi and mi.plant and mi.plant.flags.THREAD then out.plants=out.plants+i:getStackSize() end
 end
end

local function cats(o)
 local mc=o.material_category
 local c={}
 if mc.silk then c[#c+1]='silk' end
 if mc.yarn then c[#c+1]='yarn' end
 if mc.plant or mc.cloth then c[#c+1]='plant' end
 return c
end
local function sum(t,c) if #c==0 then return t.silk+t.plant+t.yarn end local n=0 for _,k in ipairs(c) do n=n+t[k] end return n end

for _,o in ipairs(df.global.world.manager_orders.all) do
 local jt=df.job_type[o.job_type]
 local need,avail
 if jt=='ProcessPlants' then need='thread plants' avail=out.plants
 elseif jt=='WeaveCloth' then need='thread' avail=sum(out.threads,cats(o))
 elseif jt~='CustomReaction' and (o.material_category.cloth or o.material_category.silk or o.material_category.yarn) then
  -- Ten of each kind of cloth are kept for strange moods (owner, 2026-12-17: "keep 10 plant and silk cloth on hand");
  -- goods are made only from the cloth beyond them.
  local spare={silk=math.max(0,out.cloth.silk-RESERVE),plant=math.max(0,out.cloth.plant-RESERVE),yarn=math.max(0,out.cloth.yarn-RESERVE)}
  need='cloth beyond the ten kept' avail=sum(spare,cats(o))
 end
 if need then
  local rec={id=o.id,job=jt,left=o.amount_left,total=o.amount_total,needs=need,have=avail,
             repeats=(tonumber(o.frequency) or 0)~=0}
  table.insert(out.orders,rec)
  if p.act then
   -- 0.100.378: an order counted down to none stays on the list while its jobs wait, and each job called off was asked for
   -- again (yarn weaving stood at -1 of 1 and was called off 63 times). It is taken off with its jobs.
   if avail<=0 and o.amount_left<=0 and not rec.repeats then rec.spent=true table.insert(out.closed,rec)
   elseif avail<=0 and (o.amount_left>0 or rec.repeats) then
    local mc={} for k,v in pairs(o.material_category) do if v==true then mc[#mc+1]=k end end
    rec.order={job=jt,material_category=mc,frequency=df.workquota_frequency_type and df.workquota_frequency_type[o.frequency] or nil}
    if not rec.repeats then o.amount_left=0 end
    table.insert(out.closed,rec)
   elseif avail>0 and avail<o.amount_left then o.amount_left=avail rec.cut_to=avail table.insert(out.trimmed,rec) end
  end
 end
end
-- 0.100.239b: a repeating order is not stopped by setting its count to none: the game kept making its jobs and counted
-- below nothing (order 6 stood at -23). It is removed instead; the fort's own rules make thread and cloth again when
-- there is something to make them from.
-- Removed the way DFHack's own workorder tool removes one (manager_orders.all:erase, then delete), by its id.
for _,rec in ipairs(out.closed) do
 if rec.repeats or rec.spent then
  rec.removed=false
  if rec.spent then local link=df.global.world.jobs.list.next while link do local j=link.item link=link.next
   if j and j.order_id==rec.id and not dfhack.job.getWorker(j) then dfhack.job.removeJob(j) end end end
  for idx,o in ipairs(df.global.world.manager_orders.all) do
   if o.id==rec.id then df.global.world.manager_orders.all:erase(idx) o:delete() rec.removed=true break end
  end
 end
end
print('CLOTH_ORDERS_RESULT:'..json.encode(out))
