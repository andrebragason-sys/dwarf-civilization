-- Make sure the well's digging has miners. `p`: save, site, want (number), assign (bool).
-- A miner needs a pick, so a dwarf is added only while an unclaimed pick exists.
-- Added through the fortress's own mining work detail when there is one,
-- otherwise by switching the mining labor on directly.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local citizens=dfhack.units.getCitizens(true,true)
local miners,others={},{}
for _,u in ipairs(citizens) do
 if u.status.labors.MINE then table.insert(miners,u)
 elseif dfhack.units.isAdult(u) and #(dfhack.units.getNoblePositions(u) or {})==0 and u.military.squad_id==-1 then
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
local out={miners=#miners,spare_picks=picks,added={}}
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
print('MINERS_RESULT:'..json.encode(out))
