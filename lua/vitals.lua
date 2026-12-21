-- The fort's vital signs (0.96.0): how big the lists are that the game walks
-- every step. `p`: save, site, act (drop copies of tile jobs), top (how many job
-- kinds to name). In 261 the job list grew to 266,667 jobs, nearly all copies of
-- the same smoothing jobs, and the game crawled at a few steps a second.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={jobs=0,worked=0,kinds={},copies=0,dropped=0}
local TILE={Dig=true,CarveUpwardStaircase=true,CarveDownwardStaircase=true,CarveUpDownStaircase=true,
 CarveRamp=true,DigChannel=true,SmoothFloor=true,SmoothWall=true,DetailFloor=true,DetailWall=true}
local by,once,copies={},{},{}
-- Workshop work with no workshop (0.96.2): in 261, 89 chests, 84 doors and 42 cabinets
-- were queued against no workshop at all and could never be made, while the
-- stocks waited for them. A job of that kind with no workshop and nobody at it is dropped.
local SHOP={EngraveSlab=true,PrepareMeal=true,BrewDrink=true,CustomReaction=true,MakeCrafts=true,
 SmeltOre=true,MakeCharcoal=true,MakeBarrel=true,MakeBucket=true,MakeTool=true,MakeWeapon=true,MakeArmor=true,
 MakeShield=true,MakeHelm=true,MakePants=true,MakeGloves=true,MakeShoes=true,CutGems=true,EncrustWithGems=true,
 MillPlants=true,ProcessPlants=true,ProcessPlantsBag=true,MakeChain=true,MakeFlask=true,MakeGoblet=true}
local orphans={}
out.orphans=0
local link=df.global.world.jobs.list.next
while link do
 local j=link.item
 if j then
  out.jobs=out.jobs+1
  local kind=df.job_type[j.job_type] or tostring(j.job_type)
  by[kind]=(by[kind] or 0)+1
  local worker=dfhack.job.getWorker(j)
  if worker then out.worked=out.worked+1 end
  if not worker and (SHOP[kind] or (kind:match('^Construct') and kind~='ConstructBuilding')) and not dfhack.job.getHolder(j) then
   out.orphans=out.orphans+1;orphans[#orphans+1]=j
  end
  -- The same kind of job on the same tile twice: a copy.
  if TILE[kind] then
   local k=((j.job_type*512+j.pos.z)*512+j.pos.y)*512+j.pos.x
   if once[k] then out.copies=out.copies+1;if not worker then copies[#copies+1]=j end else once[k]=true end
  end
 end
 link=link.next
end
local list={}
for k,n in pairs(by) do list[#list+1]={kind=k,count=n} end
table.sort(list,function(a,b) return a.count>b.count end)
for i=1,math.min(#list,tonumber(p.top) or 6) do out.kinds[i]=list[i] end
if p.act then
 for _,j in ipairs(copies) do if pcall(dfhack.job.removeJob,j) then out.dropped=out.dropped+1 end end
end
out.orphans_dropped=0
if p.act_orphans then
 for _,j in ipairs(orphans) do if pcall(dfhack.job.removeJob,j) then out.orphans_dropped=out.orphans_dropped+1 end end
end
-- Things left in a workshop (0.97.3): brought for a job that is gone, and held there
-- where nobody can use them (230 barrels and all the fort's drink sat in two
-- kitchens). They are set down on the workshop's floor; loose drink goes back
-- into a barrel first. Workshops with ten or more such things only.
-- 0.100.343: also a workshop holding a filled container (the soap maker cancelled 'Needs 1 lye' while all six
-- buckets of lye the fort had sat in the ashery where they were made, and nobody carried them out), or five or
-- more things (mechanisms, chains and crowns waited so in their workshops).
out.stranded=0;out.released=0
for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 local loose={}
 for _,ci in ipairs(w.contained_items) do
  if ci.use_mode==0 and not ci.item.flags.in_job then loose[#loose+1]=ci.item end
 end
 out.stranded=out.stranded+#loose
 local filled=false
 for _,it in ipairs(loose) do if #dfhack.items.getContainedItems(it)>0 then filled=true end end
 if filled then out.filled_held=(out.filled_held or 0)+1 end
 if p.act_stranded and (#loose>=5 or filled) then
  local pos=xyz2pos(w.centerx,w.centery,w.z)
  local drinks,empty={},{}
  for _,it in ipairs(loose) do
   if it:getType()==df.item_type.DRINK then drinks[#drinks+1]=it
   elseif it:getType()==df.item_type.BARREL and #dfhack.items.getContainedItems(it)==0 then empty[#empty+1]=it end
  end
  for _,it in ipairs(loose) do
   if it:getType()~=df.item_type.DRINK and pcall(dfhack.items.moveToGround,it,pos) then out.released=out.released+1 end
  end
  for k,d in ipairs(drinks) do
   local b=empty[((k-1)%math.max(1,#empty))+1]
   if b and pcall(dfhack.items.moveToContainer,d,b) then out.released=out.released+1 end
  end
 end
end
-- Woodcutters (0.99.10): in 262 the fort's Woodcutters detail kept its labor to two
-- chosen members who were gone or no longer cut; nobody felled a tree, the logs ran out,
-- and splints, buckets, crutches and beds waited ("Needs logs") while the wounded did.
-- The detail is kept at a few living, hale members (the most skilled first, not nobles,
-- soldiers or miners), each with the labor.
out.woodcutters=0;out.woodcutters_added={}
if p.act_woodcutters then pcall(function()
 local citizens=dfhack.units.getCitizens(true,true)
 local want=math.max(2,math.min(4,math.floor(#citizens/40)))
 local alive,miner={},{}
 for _,u in ipairs(citizens) do alive[u.id]=u end
 for _,d in ipairs(df.global.plotinfo.labor_info.work_details) do
  if d.allowed_labors.MINE then for _,id in ipairs(d.assigned_units) do miner[id]=true end end
 end
 for _,d in ipairs(df.global.plotinfo.labor_info.work_details) do
  if d.allowed_labors.CUTWOOD and d.flags.mode==df.work_detail_mode.OnlySelectedDoesThis then
   for i=#d.assigned_units-1,0,-1 do
    local u=alive[d.assigned_units[i]]
    if not u then d.assigned_units:erase(i)
    else
     u.status.labors.CUTWOOD=true
     -- One waiting on the doctors does not count (0.100.0): the brawl of 263 left all three
     -- woodcutters wounded, and nobody felled a tree while the beds waited for logs.
     local care=false
     pcall(function() for k,v in pairs(u.health.flags) do if v and tostring(k):find('^rq_') then care=true end end end)
     if not care then out.woodcutters=out.woodcutters+1 end
    end
   end
   local pool={}
   for _,u in ipairs(citizens) do
    local taken=false
    for _,id in ipairs(d.assigned_units) do if id==u.id then taken=true end end
    if not taken and dfhack.units.isAdult(u) and #u.body.wounds==0 and u.military.squad_id<0 and not miner[u.id]
      and #(dfhack.units.getNoblePositions(u) or {})==0 then table.insert(pool,u) end
   end
   table.sort(pool,function(a,b)
    local sa,sb=dfhack.units.getEffectiveSkill(a,df.job_skill.WOODCUTTING),dfhack.units.getEffectiveSkill(b,df.job_skill.WOODCUTTING)
    if sa~=sb then return sa>sb end return a.id<b.id end)
   local k=1
   while out.woodcutters<want and pool[k] and #d.assigned_units<want+3 do
    d.assigned_units:insert('#',pool[k].id);pool[k].status.labors.CUTWOOD=true
    table.insert(out.woodcutters_added,dfhack.df2utf(dfhack.units.getReadableName(pool[k])))
    out.woodcutters=out.woodcutters+1;k=k+1
   end
   break
  end
 end
end) end
-- The other long lists.
out.items=#df.global.world.items.all
out.units=#df.global.world.units.active
out.animals=0;out.dead=0
for _,u in ipairs(df.global.world.units.active) do
 if not dfhack.units.isAlive(u) then out.dead=out.dead+1
 elseif dfhack.units.isAnimal(u) and dfhack.units.isFortControlled(u) then out.animals=out.animals+1 end
end
pcall(function() out.flows=#df.global.world.flows end)
pcall(function() out.reports=#df.global.world.status.reports end)
out.citizens=#dfhack.units.getCitizens(true,true)
out.tick=df.global.cur_year_tick;out.year=df.global.cur_year;out.paused=df.global.pause_state
print('VITALS_RESULT:'..json.encode(out))
