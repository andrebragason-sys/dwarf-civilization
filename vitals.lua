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
local link=df.global.world.jobs.list.next
while link do
 local j=link.item
 if j then
  out.jobs=out.jobs+1
  local kind=df.job_type[j.job_type] or tostring(j.job_type)
  by[kind]=(by[kind] or 0)+1
  local worker=dfhack.job.getWorker(j)
  if worker then out.worked=out.worked+1 end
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
