-- Enough brewers for the stills. `p`: save, site, want (number).
-- The fort's "DC: Food supply" work detail lets only its chosen members brew,
-- and it chose two when the fort was seven dwarves. Stills then stood idle
-- with full queues while drink fell. Brewers are added (never removed) until
-- `want` citizens can brew: through that detail when it exists, and the
-- brewing labor itself, as miners.lua does for miners.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local miners={}
local detail
for _,d in ipairs(df.global.plotinfo.labor_info.work_details) do
 if d.allowed_labors.MINE then for _,id in ipairs(d.assigned_units) do miners[id]=true end end
 if d.allowed_labors.BREWER and d.flags.mode==df.work_detail_mode.OnlySelectedDoesThis and not d.flags.no_modify and not detail then
  detail=d
 end
end
local brewers,others={},{}
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 if u.status.labors.BREWER then table.insert(brewers,u)
 elseif dfhack.units.isAdult(u) and #(dfhack.units.getNoblePositions(u) or {})==0
  and u.military.squad_id==-1 and not miners[u.id] then
  table.insert(others,u)
 end
end
-- Best brewer first: brewing skill, then the dwarves who are not already
-- craftsmen of something else (lowest total skill), so no smith is taken.
local function total(u)
 local t=0
 for _,s in ipairs(u.status.current_soul and u.status.current_soul.skills or {}) do t=t+s.rating end
 return t
end
table.sort(others,function(a,b)
 local sa,sb=dfhack.units.getEffectiveSkill(a,df.job_skill.BREWING),dfhack.units.getEffectiveSkill(b,df.job_skill.BREWING)
 if sa~=sb then return sa>sb end
 local ta,tb=total(a),total(b)
 if ta~=tb then return ta<tb end
 return a.id<b.id
end)
local out={brewers=#brewers,want=p.want,added={}}
local n=1
while #brewers+#out.added<(p.want or 2) and others[n] do
 local u=others[n];n=n+1
 if detail then
  local found=false
  for _,id in ipairs(detail.assigned_units) do if id==u.id then found=true end end
  if not found then detail.assigned_units:insert('#',u.id) end
 end
 u.status.labors.BREWER=true
 table.insert(out.added,dfhack.df2utf(dfhack.units.getReadableName(u)))
end
print('BREWERS_RESULT:'..json.encode(out))
