-- Stone blocks (0.100.0; the owner, 2026-12-08: "once a fortress has more than 42
-- dwarves, at least 1 dwarf should be always making blocks of any stone type; for every
-- extra 42 dwarves an additional dwarf, until we have 200 of at least 3 types of stone
-- blocks, to have available for construction").
-- `p`: save, site, act, masons (how many should be at it), goal (blocks of a kind),
-- kinds (how many kinds must reach the goal).
-- Reads the fort's stone blocks and boulders by kind (not ore, not stone the fort keeps
-- for its economy); keeps one repeating "make rock blocks" job at a mason's workshop for
-- each mason wanted, each of a kind still short, the kinds closest to the goal first;
-- withdraws them once enough kinds have reached it; and sees that there are dwarves
-- who may work stone.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={blocks={},boulders={},kinds_done=0,jobs=0,added=0,removed=0,retargeted=0,shops=0,
 masons=0,taught={},unplaced=0,targets={}}
local GOAL=tonumber(p.goal) or 200
local KINDS=tonumber(p.kinds) or 3
local WANT=tonumber(p.masons) or 0

local function stone_name(idx)
 local mi=dfhack.matinfo.decode(0,idx)
 return mi and dfhack.df2utf(mi:toString()) or tostring(idx)
end
local function usable_stone(idx)
 local mi=dfhack.matinfo.decode(0,idx)
 if not mi or not mi.inorganic then return false end
 local ino=mi.inorganic
 if not ino.material.flags.IS_STONE then return false end
 if #ino.metal_ore.mat_index>0 then return false end          -- Ore goes to the smelter.
 -- 0.100.446: so does coal. It has no reaction class to know it by (only CAN_GLAZE), so the look below never found any, and
 -- Hallcages cut some 160 boulders of coal, 1,300 bars of fuel, into blocks while 113 boulders of iron ore waited for fuel.
 if ino.id=='COAL_BITUMINOUS' or ino.id=='LIGNITE' then return false end
 -- Flux and coal are kept for the smelters (the fort's economic-stone list marks every
 -- kind, so it cannot tell).
 local keep=false
 pcall(function() for _,rc in ipairs(ino.material.reaction_class) do
  local c=rc.value if (c=='FLUX' and df.global.plotinfo.economic_stone[idx]==1) or c=='COAL' then keep=true end end end)
 if keep then return false end
 return true
end
local function free(i)
 local f=i.flags
 return not (f.forbid or f.in_building or f.in_job or f.trader or f.garbage_collect or f.removed or f.dump or f.hostile)
end
for _,i in ipairs(df.global.world.items.other.BLOCKS) do
 if i:getMaterial()==0 and free(i) then
  local k=i:getMaterialIndex()
  local mi=dfhack.matinfo.decode(0,k)
  if mi and mi.inorganic and mi.inorganic.material.flags.IS_STONE then out.blocks[k]=(out.blocks[k] or 0)+i:getStackSize() end
 end
end
-- 0.100.461: only stone a mason can walk to counts, as the quarry rule counts it.
local from for _,b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 if not from and b.type==df.workshop_type.Masons and b:getBuildStage()>=b:getMaxBuildStage() then from=xyz2pos(b.centerx,b.centery,b.z) end end
local function reached(i) if not from then return true end local x,y,z=dfhack.items.getPosition(i) return x and dfhack.maps.canWalkBetween(from,xyz2pos(x,y,z)) end
for _,i in ipairs(df.global.world.items.other.BOULDER) do
 if i:getMaterial()==0 and free(i) and reached(i) then
  local k=i:getMaterialIndex()
  if usable_stone(k) then out.boulders[k]=(out.boulders[k] or 0)+1 end
 end
end
-- Kinds at the goal, and the kinds to make next: those with boulders to hand, closest to
-- the goal first (so three kinds are finished sooner), then those with most boulders.
local cands={}
for k,n in pairs(out.boulders) do
 local have=out.blocks[k] or 0
 if have>=GOAL then out.kinds_done=out.kinds_done+1
 else table.insert(cands,{k=k,have=have,stone=n}) end
end
for k,n in pairs(out.blocks) do
 if n>=GOAL and not out.boulders[k] then out.kinds_done=out.kinds_done+1 end
end
table.sort(cands,function(a,b) if a.have~=b.have then return a.have>b.have end return a.stone>b.stone end)
out.done=out.kinds_done>=KINDS
-- 0.100.421 (the owner, 2026-12-22 22:29: "We should not throw away any stone but make it into usable blocks"): stone beyond what the
-- workshops keep loose (p.keep) is cut into blocks, whatever stock of blocks there is, by up to p.spare_masons at a time.
local usable,flux=0,0
for k,n in pairs(out.boulders) do usable=usable+n
 local ino=df.inorganic_raw.find(k) for _,rc in ipairs(ino.material.reaction_class) do if rc.value=='FLUX' then flux=flux+n end end end
usable=usable-math.min(flux,tonumber(p.keep_flux) or 60)   -- the smelters' share of the flux
out.usable=usable
local over=math.max(0,usable-(tonumber(p.keep) or 80))
local spare_want=over>0 and math.min(tonumber(p.spare_masons) or 0,math.ceil(over/15)) or 0
out.surplus=over
-- 0.100.461 (the owner, 2026-12-23: "some process building endless interconnected 7x7 rooms"): the masons for the stock of three
-- kinds cut only stone beyond what is kept loose, like the others. Hallcages' rock is nearly all of one kind, so three kinds never
-- reached the goal: they cut 5,200 blocks nobody needed, down to the last boulder, and 83 quarries were dug to give them more.
local want=(out.done or over<=0) and 0 or math.min(WANT,math.ceil(over/15))
-- Only as many kinds as are still needed toward the goal, one mason each (more masons
-- than kinds share the nearest kinds).
local targets={}
for i=1,want do
 local c=cands[((i-1)%math.max(1,math.min(#cands,KINDS-out.kinds_done)))+1]
 if c then table.insert(targets,c.k) end
end
if spare_want>#targets then
 local most={} for k,n in pairs(out.boulders) do most[#most+1]={k=k,n=n} end
 table.sort(most,function(a,b) if a.n~=b.n then return a.n>b.n end return a.k<b.k end)
 local i=1 while #targets<spare_want and #most>0 do table.insert(targets,most[(i-1)%math.min(#most,4)+1].k) i=i+1 end
end
want=#targets
for _,k in ipairs(targets) do table.insert(out.targets,stone_name(k)) end

-- Our jobs: repeating rock-block jobs at mason's workshops.
local shops={}
for _,b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 if b.type==df.workshop_type.Masons and b:getBuildStage()>=b:getMaxBuildStage() then table.insert(shops,b) end
end
out.shops=#shops
local ours={}
for _,b in ipairs(shops) do
 for _,j in ipairs(b.jobs) do
  if j.job_type==df.job_type.ConstructBlocks and j.flags['repeat'] and j.mat_type==0 then table.insert(ours,{job=j,shop=b}) end
 end
end
local function set_mat(j,k)
 j.mat_type=0;j.mat_index=k
 for _,ji in ipairs(j.job_items.elements) do ji.mat_type=0;ji.mat_index=k end
end
-- Keep the ones whose kind is still wanted; retarget or withdraw the rest.
local wanted_left={}
for _,k in ipairs(targets) do wanted_left[#wanted_left+1]=k end
local function take(k) for i,v in ipairs(wanted_left) do if v==k then table.remove(wanted_left,i) return true end end return false end
local spare={}
for _,o in ipairs(ours) do
 if not take(o.job.mat_index) then table.insert(spare,o) end
end
for _,o in ipairs(spare) do
 local k=wanted_left[1]
 if k and p.act and not dfhack.job.getWorker(o.job) then
  set_mat(o.job,k);table.remove(wanted_left,1);out.retargeted=out.retargeted+1
 elseif p.act and not dfhack.job.getWorker(o.job) then
  if pcall(dfhack.job.removeJob,o.job) then out.removed=out.removed+1 end
 elseif p.act then
  o.job.flags['repeat']=false  -- Busy: finishes this block, then stops.
 end
end
-- New jobs for the kinds still without one, each at the least busy workshop.
for _,k in ipairs(wanted_left) do
 if not p.act or #shops==0 then break end
 table.sort(shops,function(a,b) return #a.jobs<#b.jobs end)
 local ws=shops[1]
 if #ws.jobs>=10 then out.unplaced=out.unplaced+1 break end
 local job=df.job:new()
 job.job_type=df.job_type.ConstructBlocks
 job.mat_type=0;job.mat_index=k
 job.pos:assign({x=ws.centerx,y=ws.centery,z=ws.z})
 local ji=df.job_item:new()
 ji.item_type=df.item_type.BOULDER;ji.item_subtype=-1;ji.mat_type=0;ji.mat_index=k
 ji.quantity=1;ji.min_dimension=-1;ji.vector_id=df.job_item_vector_id.BOULDER
 job.job_items.elements:insert('#',ji)
 job.flags['repeat']=true
 dfhack.job.linkIntoWorld(job,true)
 if dfhack.job.assignToWorkshop(job,ws) then out.added=out.added+1
 else pcall(dfhack.job.removeJob,job);out.unplaced=out.unplaced+1 end
end
for _,b in ipairs(shops) do
 for _,j in ipairs(b.jobs) do
  if j.job_type==df.job_type.ConstructBlocks and j.flags['repeat'] and j.mat_type==0 then out.jobs=out.jobs+1 end
 end
end
-- Hands for the work: enough hale adults who may work stone (not nobles or soldiers).
local masons,pool={},{}
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 if dfhack.units.isAdult(u) then
  if u.status.labors.MASON then table.insert(masons,u)
  elseif #u.body.wounds==0 and u.military.squad_id<0 and #(dfhack.units.getNoblePositions(u) or {})==0 then table.insert(pool,u) end
 end
end
out.masons=#masons
local hale=0 for _,u in ipairs(masons) do if #u.body.wounds==0 then hale=hale+1 end end
table.sort(pool,function(a,b) return dfhack.units.getEffectiveSkill(a,df.job_skill.MASONRY)>dfhack.units.getEffectiveSkill(b,df.job_skill.MASONRY) end)
local k=1
while p.act and want>0 and hale<want+1 and pool[k] do
 pool[k].status.labors.MASON=true
 table.insert(out.taught,dfhack.df2utf(dfhack.units.getReadableName(pool[k])))
 hale=hale+1;out.masons=out.masons+1;k=k+1
end
local named={}
for k2,n in pairs(out.blocks) do named[stone_name(k2)]=n end
out.blocks=named
local bnamed={}
for k2,n in pairs(out.boulders) do bnamed[stone_name(k2)]=n end
out.boulders=bnamed
print('MASONRY_RESULT:'..json.encode(out))
