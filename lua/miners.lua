-- Make sure the well's digging has miners. `p`: save, site, want (number), assign (bool).
-- A miner needs a pick, so a dwarf is added only while an unclaimed pick exists.
-- Added through the fortress's own mining work detail when there is one,
-- otherwise by switching the mining labor on directly.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local citizens=dfhack.units.getCitizens(true,true)
local miners,others,resting={},{},0
-- 0.100.411: one dwarf, one calling. The chosen cook was handed a pick within minutes, and the next one a scribe's desk.
local cook_of={} for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_KITCHEN) do for _,id in ipairs(w.profile.permitted_workers) do cook_of[id]=true end end
-- A miner lying wounded does not dig (0.87.0: after the elf siege of 261, eight of
-- nine miners rested and the hall of the dead stood half dug): they are not counted.
local function laid_up(u)
 local j=u.job.current_job
 if j and j.job_type==df.job_type.Rest then return true end
 local hurt=false
 pcall(function() hurt=u.health and (u.health.flags.rq_diagnosis or u.health.flags.needs_healthcare) end)
 return hurt
end
for _,u in ipairs(citizens) do
 if u.status.labors.MINE and laid_up(u) then resting=resting+1
 elseif u.status.labors.MINE then table.insert(miners,u)
 elseif dfhack.units.isAdult(u) and #(dfhack.units.getNoblePositions(u) or {})==0 and u.military.squad_id==-1 and not cook_of[u.id] then
  table.insert(others,u)
 end
end
local picks=0
for _,i in ipairs(df.global.world.items.other.WEAPON) do
 local def=dfhack.items.getSubtypeDef(i:getType(),i:getSubtype())
 local f=i.flags
 if def and def.skill_melee==df.job_skill.MINING and not (f.forbid or f.in_job or f.owned or f.trader or f.removed or f.garbage_collect)
  and not dfhack.items.getHolderUnit(i) then picks=picks+1 end
end
local out={miners=#miners,resting=resting,spare_picks=picks,added={}}
local detail
for _,d in ipairs(df.global.plotinfo.labor_info.work_details) do
 if d.allowed_labors.MINE then detail=d;break end
end
if p.assign then
 -- Best digger first: existing mining skill, then strength.
 table.sort(others,function(a,b)
  local sa,sb=dfhack.units.getEffectiveSkill(a,df.job_skill.MINING),dfhack.units.getEffectiveSkill(b,df.job_skill.MINING)
  if sa~=sb then return sa>sb end
  return a.body.physical_attrs.STRENGTH.value>b.body.physical_attrs.STRENGTH.value
 end)
 local n=1
 while #miners+#out.added<(p.want or 2) and out.spare_picks>#out.added and others[n] do
  local u=others[n];n=n+1
  if detail then
   local found=false
   for _,id in ipairs(detail.assigned_units) do if id==u.id then found=true end end
   if not found then detail.assigned_units:insert('#',u.id) end
  end
  u.status.labors.MINE=true
  table.insert(out.added,{id=u.id,name=dfhack.units.getReadableName(u),via=detail and 'work detail' or 'labor'})
 end
end
-- 0.100.389: the pick goes to the better digger. Hallcages gave its three picks to whoever landed; a legendary fisher held one
-- on the river bank while a migrant miner of ten years' skill stood idle for want of it.
out.swapped={}
if p.assign and detail and out.spare_picks==0 and #out.added==0 then
 local function skill(u) return dfhack.units.getEffectiveSkill(u,df.job_skill.MINING) end
 table.sort(miners,function(a,b) return skill(a)<skill(b) end)
 table.sort(others,function(a,b) return skill(a)>skill(b) end)
 local worst,best=miners[1],others[1]
 if worst and best and skill(best)>skill(worst)+2 then
  for k=#detail.assigned_units-1,0,-1 do if detail.assigned_units[k]==worst.id then detail.assigned_units:erase(k) end end
  detail.assigned_units:insert('#',best.id)
  worst.status.labors.MINE=false best.status.labors.MINE=true
  table.insert(out.swapped,{from=dfhack.units.getReadableName(worst),to=dfhack.units.getReadableName(best),skill=skill(best),was=skill(worst)})
 end
end
-- 0.100.393: a fort whose diggers were drawn away (fortress_bottleneck) keeps smoothing and gathering for those without a pick:
-- those two details go from everybody to a list of everybody else, looked at again each day as people come and go.
if p.assign and p.only_dig then
 local digs={} for _,u in ipairs(citizens) do if u.status.labors.MINE then digs[u.id]=true end end
 for _,d in ipairs(df.global.plotinfo.labor_info.work_details) do
  local mode=df.work_detail_mode and df.work_detail_mode[d.flags.mode]
  if not d.allowed_labors.MINE and (d.allowed_labors.ENGRAVER or d.allowed_labors.STONECUTTER or d.allowed_labors.HERBALIST)   -- smoothing is the stonecutters (0.100.401)
     and (mode=='EverybodyDoesThis' or (mode=='OnlySelectedDoesThis' and #d.assigned_units>#citizens/2)) then
   d.assigned_units:resize(0)
   for _,u in ipairs(citizens) do if not digs[u.id] and dfhack.units.isAdult(u) then d.assigned_units:insert('#',u.id) end end
   d.flags.mode=df.work_detail_mode.OnlySelectedDoesThis
   for _,u in ipairs(citizens) do if digs[u.id] then for k,on in pairs(d.allowed_labors) do if on then u.status.labors[k]=false end end end end
   out.only_dig=(out.only_dig or 0)+1
  end
 end
end
print('MINERS_RESULT:'..json.encode(out))
