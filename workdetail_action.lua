-- Reviewed custom work details only. Never rewrite builtin or auto: details.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end
local json=require('json')
local function emit(v) print('WORKDETAIL_RESULT:'..json.encode(v)) end
local templates={food={'BREWER','PLANT','HERBALIST','HAUL_FOOD'},
 furniture={'CARPENTER','STONE_CARVER','MASON'}}
local names={food='DC: Food supply',furniture='DC: Furniture'}
local function observe()
 local out={details={},candidates={},enabled={},citizen_ids={},paused=df.global.pause_state,
  mode=require('plugins.autolabor').autolabor_getMode()}
 local reserved={}
 for i,d in ipairs(df.global.plotinfo.labor_info.work_details) do
  local entry={index=i,name=dfhack.df2utf(d.name),mode=d.flags.mode,
   locked=d.flags.no_modify,selected_only=d.flags.mode==df.work_detail_mode.OnlySelectedDoesThis,labors={},assigned={}}
  for k,v in pairs(d.allowed_labors) do if type(k)=='string' and v==true then table.insert(entry.labors,k) end end
  table.sort(entry.labors)
  for _,id in ipairs(d.assigned_units) do
   table.insert(entry.assigned,id)
   if (not d.flags.no_modify and not d.name:find('^auto:') and not d.name:find('^DC: '))
    or d.allowed_labors.MINE or d.allowed_labors.CUTWOOD or d.allowed_labors.HUNT then reserved[id]=true end
  end
  table.insert(out.details,entry)
 end
 for _,role in ipairs({'MANAGER','BOOKKEEPER'}) do
  for _,u in ipairs(dfhack.units.getUnitsByNobleRole(role)) do reserved[u.id]=true end
 end
 for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
  table.insert(out.citizen_ids,u.id)
  local checks={}
  for _,list in pairs(templates) do for _,labor in ipairs(list) do checks[labor]=u.status.labors[labor] end end
  table.insert(out.enabled,{id=u.id,labors=checks})
  if dfhack.units.isAdult(u) and not reserved[u.id] then
   table.insert(out.candidates,{id=u.id,profession=dfhack.units.getProfessionName(u,true)})
  end
 end
 out.signature=json.encode(out.details)
 return out
end
local before=observe()
if p.mode=='inspect' then emit(before);return end
if p.mode~='apply' or not p.allow_changes then error('Work-detail changes disabled') end
local function blocked(reason) emit({status='blocked',reason=reason}) end
if not before.paused then blocked('Management requires paused game');return end
if before.mode~=1 then blocked('Requires verified modern labor manager');return end
if p.signature~=before.signature then blocked('Work details changed during planning');return end
local labors=templates[p.template];local name=names[p.template]
if not labors then error('Unknown reviewed work template') end
if #p.unit_ids<1 or #p.unit_ids>2 then error('One or two workers required') end
local allowed={};for _,u in ipairs(before.candidates) do allowed[u.id]=true end
local seen={};for _,id in ipairs(p.unit_ids) do
 if not allowed[id] or seen[id] then blocked('Worker eligibility changed');return end
 seen[id]=true
end
local details=df.global.plotinfo.labor_info.work_details
local detail
for _,d in ipairs(details) do
 if d.name==name then
  if detail or d.flags.no_modify then blocked('Ambiguous or protected detail');return end
  detail=d
 end
end
-- Ownership is established by the caller's saved creation record, not name alone.
if detail and not p.owned then blocked('Existing detail is not owned by this controller');return end
if not detail then
 detail=df.work_detail:new()
 detail.name=name
 detail.icon=0
 detail.flags.mode=df.work_detail_mode.OnlySelectedDoesThis
 for _,labor in ipairs(labors) do detail.allowed_labors[labor]=true end
 details:insert('#',detail)
else
 -- A human-edited definition is retained instead of silently replaced.
 local expected={};for _,labor in ipairs(labors) do expected[labor]=true end
 for k,v in pairs(detail.allowed_labors) do
  if type(k)=='string' and type(v)=='boolean' and v~=(not not expected[k]) then blocked('Detail definition was edited');return end
 end
 if detail.flags.mode~=df.work_detail_mode.OnlySelectedDoesThis then blocked('Detail mode was edited');return end
end
local affected={}
for _,id in ipairs(detail.assigned_units) do affected[id]=true end
detail.assigned_units:resize(0)
table.sort(p.unit_ids)
for _,id in ipairs(p.unit_ids) do detail.assigned_units:insert('#',id);affected[id]=true end
for id in pairs(affected) do local u=df.unit.find(id);if u then dfhack.units.setAutomaticProfessions(u) end end
local enabled={}
for _,id in ipairs(p.unit_ids) do
 local u=df.unit.find(id);local checks={}
 for _,labor in ipairs(labors) do checks[labor]=u.status.labors[labor] end
 table.insert(enabled,{id=id,labors=checks})
end
emit({status='applied',observation=observe(),enabled=enabled})
