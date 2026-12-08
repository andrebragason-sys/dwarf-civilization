-- The hospital's work (0.80.0). `p`: save, site, act, want (dwarves who may
-- diagnose, at least).
-- In 260 the fort had two hospitals, four doctors posted to them and a chief
-- medical dwarf, yet no dwarf had the diagnosis, surgery or bone-setting labors:
-- 96 wounded waited to be diagnosed and nothing else could follow. Every doctor
-- posted to a hospital, and the chief medical dwarf, may now do all the
-- hospital's work; more dwarves (the most skilled diagnosers, not soldiers,
-- nobles or miners) may diagnose until `want` can. A work detail that lets only
-- its chosen members do a medical labor takes them as members too.
-- Reads: who needs what (diagnosis, crutches, ...), the hospital supplies held
-- and wanted, crutches, splints and traction benches in the fort.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local site_id=df.global.plotinfo.site_id
local LABORS={'DIAGNOSE','SURGERY','BONE_SETTING','SUTURING','DRESSING_WOUNDS'}
local out={added={},needs={},labors={},hospitals={},wounded=0}
local citizens=dfhack.units.getCitizens(true,true)
local function name(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end
-- Work details that keep a medical labor to their own members.
local details,miners={},{}
for _,d in ipairs(df.global.plotinfo.labor_info.work_details) do
 if d.allowed_labors.MINE then for _,id in ipairs(d.assigned_units) do miners[id]=true end end
 for _,l in ipairs(LABORS) do
  if d.allowed_labors[l] and d.flags.mode==df.work_detail_mode.OnlySelectedDoesThis and not d.flags.no_modify then
   details[l]=details[l] or d
  end
 end
end
local function enable(u,labors)
 local any=false
 for _,l in ipairs(labors) do
  if not u.status.labors[l] then
   u.status.labors[l]=true;any=true
   local d=details[l]
   if d then
    local found=false
    for _,id in ipairs(d.assigned_units) do if id==u.id then found=true end end
    if not found then d.assigned_units:insert('#',u.id) end
   end
  end
 end
 return any
end
-- Doctors posted to a hospital, and the chief medical dwarf.
local doctors={}
for _,o in ipairs(df.global.world.occupations.all) do
 if o.site_id==site_id and o.unit_id>=0 and df.occupation_type[o.type]=='DOCTOR' then doctors[o.unit_id]=true end
end
for _,u in ipairs(dfhack.units.getUnitsByNobleRole('CHIEF_MEDICAL_DWARF') or {}) do doctors[u.id]=true end
for _,u in ipairs(citizens) do
 if doctors[u.id] and p.act and enable(u,LABORS) then table.insert(out.added,{name=name(u),role='doctor'}) end
end
-- More who may diagnose, until enough can. Only a diagnoser who is not a patient
-- counts (0.99.1: all sixteen lay wounded in the hospital themselves, 62 waited to be
-- diagnosed and nobody could), and only the hale are asked.
local function patient(u)
 local j=u.job.current_job
 if j and j.job_type==df.job_type.Rest then return true end
 local care=false
 pcall(function() for k,v in pairs(u.health.flags) do if v and tostring(k):find('^rq_') then care=true end end end)
 return care
end
local diagnosers=0
out.patient_diagnosers=0
for _,u in ipairs(citizens) do
 if u.status.labors.DIAGNOSE then
  if patient(u) then out.patient_diagnosers=out.patient_diagnosers+1 else diagnosers=diagnosers+1 end
 end
end
local others={}
-- In an emergency (p.emergency: a quarter of the fort waiting to be seen) soldiers and
-- miners may diagnose too (0.99.2: every hale adult was a soldier, a miner or a noble,
-- and nobody could be taught). Soldiers drill only part of the time; those who do not
-- go first, then the miners.
local function rank(u)
 if u.military.squad_id<0 and not miners[u.id] then return 0 end
 local sq=u.military.squad_id>=0 and df.squad.find(u.military.squad_id)
 local vol=sq and (pcall(function() return sq.alias end)) and sq.alias=='Volunteers'
 if vol then return 1 end
 if miners[u.id] and u.military.squad_id<0 then return 2 end
 return 3
end
for _,u in ipairs(citizens) do
 if not u.status.labors.DIAGNOSE and dfhack.units.isAdult(u) and not patient(u)
   and #(dfhack.units.getNoblePositions(u) or {})==0
   and ((u.military.squad_id==-1 and not miners[u.id]) or p.emergency) then
  table.insert(others,u)
 end
end
local sk=df.job_skill.DIAGNOSE
table.sort(others,function(a,b)
 local ra,rb=rank(a),rank(b)
 if ra~=rb then return ra<rb end
 local sa,sb=dfhack.units.getEffectiveSkill(a,sk),dfhack.units.getEffectiveSkill(b,sk)
 if sa~=sb then return sa>sb end
 return a.id<b.id
end)
local n=1
while p.act and diagnosers<(p.want or 2) and others[n] do
 enable(others[n],{'DIAGNOSE','SUTURING','DRESSING_WOUNDS'})
 table.insert(out.added,{name=name(others[n]),role='diagnoser'})
 diagnosers=diagnosers+1;n=n+1
end
for _,l in ipairs(LABORS) do
 local c=0 for _,u in ipairs(citizens) do if u.status.labors[l] then c=c+1 end end
 out.labors[l]=c
end
-- Hand out the hospital's work (0.99.6). The game gives medical jobs only to the
-- doctors posted to a hospital; in 262 all four and the chief medical dwarf lay wounded
-- themselves, and 64 diagnoses waited untaken for days while other dwarves who could
-- diagnose stood idle. A free medical job now goes to the nearest hale, idle dwarf
-- with the labor (handing one over by hand was tried first: the diagnosis was made).
out.dispatched={}
local JOB_LABOR={DiagnosePatient='DIAGNOSE',Surgery='SURGERY',SetBone='BONE_SETTING',
 PlaceInTraction='BONE_SETTING',ApplyCast='BONE_SETTING',ImmobilizeBreak='BONE_SETTING',
 Suture='SUTURING',DressWound='DRESSING_WOUNDS',CleanPatient='DRESSING_WOUNDS'}
if p.act and p.dispatch then
 local free={}
 for _,u in ipairs(citizens) do
  -- 0.100.1: a dwarf with a bruise who needs no care is fit to help (after the brawl of 263,
  -- 130 of 136 carried some wound and the hospital's work went untaken for an hour).
  if not u.job.current_job and not patient(u) and dfhack.units.isAdult(u)
    and not u.flags1.caged and not (u.flags1.chained or false) then
   table.insert(free,u)
  end
 end
 -- 0.99.10: no splint, no splinting; no traction bench, no traction (the doctor sent only cancels).
 local no_splint,no_bench=true,true
 for _,i in ipairs(df.global.world.items.other.SPLINT) do if not i.flags.in_job and not i.flags.forbid and not i.flags.in_inventory then no_splint=false break end end
 for _,b in ipairs(df.global.world.buildings.all) do if df.building_type[b:getType()]=='TractionBench' then no_bench=false break end end
 local link=df.global.world.jobs.list.next
 local given=0
 while link and given<(p.dispatch or 0) and #free>0 do
  local j=link.item
  local labor=j and JOB_LABOR[df.job_type[j.job_type] or '']
  local kind=j and df.job_type[j.job_type]
  if labor and ((kind=='ImmobilizeBreak' and no_splint) or (kind=='PlaceInTraction' and no_bench)) then labor=nil end
  if labor and not dfhack.job.getWorker(j) then
   local pat
   for _,r in ipairs(j.general_refs) do if df.general_ref_type[r:getType()]=='UNIT_PATIENT' then pat=df.unit.find(r.unit_id) end end
   if pat then
    local best,bd,bi
    for i,u in ipairs(free) do
     -- 0.99.9: one who already diagnoses may be taught the rest (bones, surgery) when needed.
     if (u.status.labors[labor] or u.status.labors.DIAGNOSE) and u.id~=pat.id and dfhack.maps.canWalkBetween(u.pos,pat.pos) then
      local d=math.max(math.abs(u.pos.x-pat.pos.x),math.abs(u.pos.y-pat.pos.y))+math.abs(u.pos.z-pat.pos.z)*3
      if not bd or d<bd then best,bd,bi=u,d,i end
     end
    end
    -- 0.99.9: no one who diagnoses is free: any hale, idle adult (not a noble) learns it.
    if not best then
     for i,u in ipairs(free) do
      if u.id~=pat.id and #(dfhack.units.getNoblePositions(u) or {})==0 and dfhack.maps.canWalkBetween(u.pos,pat.pos) then
       local d=math.max(math.abs(u.pos.x-pat.pos.x),math.abs(u.pos.y-pat.pos.y))+math.abs(u.pos.z-pat.pos.z)*3
       if not bd or d<bd then best,bd,bi=u,d,i end
      end
     end
    end
    if best and not best.status.labors[labor] then enable(best,{labor});out.taught=(out.taught or 0)+1 end
    if best and dfhack.job.addWorker(j,best) then
     best.job.current_job=j
     table.remove(free,bi)
     given=given+1
     table.insert(out.dispatched,{job=df.job_type[j.job_type],doctor=name(best),patient=name(pat)})
    end
   end
  end
  link=link.next
 end
end
-- Who needs what.
for _,u in ipairs(citizens) do
 local ok=pcall(function()
  local any=false
  for k,v in pairs(u.health.flags) do
   if v and tostring(k):find('^rq_') then out.needs[k]=(out.needs[k] or 0)+1;any=true end
  end
  if any then out.wounded=out.wounded+1 end
 end)
end
-- The hospitals' supplies, held and wanted.
for _,b in ipairs(df.global.plotinfo.main.fortress_site.buildings) do
 if df.abstract_building_type[b:getType()]=='HOSPITAL' then
  local c=b.contents
  local rec={name=dfhack.df2utf(dfhack.translation.translateName(b.name,true))}
  for _,k in ipairs({'splints','thread','cloth','crutches','powder','buckets','soap'}) do
   pcall(function() rec[k]={c['count_'..k],c['desired_'..k]} end)
  end
  table.insert(out.hospitals,rec)
 end
end
local function count(kind)
 local n=0
 for _,i in ipairs(df.global.world.items.other[kind]) do
  if not (i.flags.trader or i.flags.forbid or i.flags.garbage_collect) then n=n+1 end
 end
 return n
end
out.crutches,out.splints=count('CRUTCH'),count('SPLINT')
out.traction_benches=0
for _,b in ipairs(df.global.world.buildings.all) do
 if df.building_type[b:getType()]=='TractionBench' then out.traction_benches=out.traction_benches+1 end
end
print('MEDICAL_RESULT:'..json.encode(out))
