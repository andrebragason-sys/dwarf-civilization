-- Fortress offices filled directly through DFHack: no noble screen, no pause.
-- `p` comes from Python: save, site, mode ('inspect' | 'assign'), assign = {CODE=unit_id,...}.
-- An office is filled the way the game itself records it: the site government's
-- position assignment points at the dwarf's historical figure, and the figure
-- gets a matching entity position link (the same steps make-monarch uses).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local ent=df.historical_entity.find(df.global.plotinfo.group_id)
if not ent then print('NOBLES_RESULT:'..json.encode({status='no_government'})) return end
-- The skills each office uses, best first.
local SKILLS={
 MANAGER={'ORGANIZATION','RECORD_KEEPING','APPRAISAL'},
 BOOKKEEPER={'RECORD_KEEPING','ORGANIZATION','APPRAISAL'},
 BROKER={'APPRAISAL','NEGOTIATION','JUDGING_INTENT'},
 CHIEF_MEDICAL_DWARF={'DIAGNOSE','SURGERY','SET_BONE'},
 -- Justice (0.67.0): who reads a liar, keeps order and can hold a fight.
 SHERIFF={'JUDGING_INTENT','DISCIPLINE','MELEE_COMBAT'},
 CAPTAIN_OF_THE_GUARD={'DISCIPLINE','JUDGING_INTENT','MELEE_COMBAT'},
 -- The hammerer (0.100.2): a steady hand with a hammer.
 HAMMERER={'HAMMER','DISCIPLINE','MELEE_COMBAT'},
}
local function name(u) return dfhack.units.getReadableName(u) end
local positions={}
for _,pos in ipairs(ent.positions.own) do positions[pos.id]=pos end
local citizens={}
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 if u.hist_figure_id>=0 and dfhack.units.isAdult(u) then citizens[u.id]=u end
end
local holders={}
local offices={}
for idx,a in ipairs(ent.positions.assignments) do
 local pos=positions[a.position_id]
 if pos then
  local entry={code=pos.code,assignment=a.id,index=idx,holder=nil}
  if a.histfig>=0 then
   for _,u in pairs(citizens) do if u.hist_figure_id==a.histfig then entry.holder={id=u.id,name=name(u)} end end
   if not entry.holder then entry.holder={histfig=a.histfig,name='not a living citizen'} end
   holders[a.histfig]=(holders[a.histfig] or 0)+1
  end
  offices[pos.code]=entry
 end
end
local function vacate(a)
 local old=a.histfig>=0 and df.historical_figure.find(a.histfig)
 if old then
  for k,v in ipairs(old.entity_links) do
   if df.histfig_entity_link_positionst:is_instance(v) and v.assignment_id==a.id and v.entity_id==ent.id then
    old.entity_links:erase(k);break
   end
  end
 end
 a.histfig=-1
end
local result={status='ok',offices={},assigned={}}
if p.mode=='assign' then
 for code,unit_id in pairs(p.assign or {}) do
  local office=offices[code];local u=citizens[tonumber(unit_id)]
  if not office then table.insert(result.assigned,{code=code,error='no such office'})
  elseif not u then table.insert(result.assigned,{code=code,error='not an adult citizen'})
  else
   local a=ent.positions.assignments[office.index]
   local fig=df.historical_figure.find(u.hist_figure_id)
   if a.histfig~=fig.id then
    vacate(a)
    a.histfig=fig.id
    fig.entity_links:insert('#',{new=df.histfig_entity_link_positionst,entity_id=ent.id,link_strength=100,
     assignment_id=a.id,assignment_vector_idx=office.index,start_year=df.global.cur_year})
    office.holder={id=u.id,name=name(u)}
   end
   table.insert(result.assigned,{code=code,id=u.id,name=name(u)})
  end
 end
end
for code,office in pairs(offices) do
 local item={code=code,holder=office.holder}
 if SKILLS[code] then
  item.candidates={}
  for _,u in pairs(citizens) do
   local skills={}
   local total=0
   for i,s in ipairs(SKILLS[code]) do
    local level=dfhack.units.getEffectiveSkill(u,df.job_skill[s])
    skills[s]=level;total=total+level*(4-i)
   end
   table.insert(item.candidates,{id=u.id,name=name(u),profession=dfhack.units.getProfessionName(u),
    skills=skills,score=total,offices=holders[u.hist_figure_id] or 0})
  end
  table.sort(item.candidates,function(a,b) if a.score~=b.score then return a.score>b.score end return a.id<b.id end)
  while #item.candidates>6 do table.remove(item.candidates) end
 end
 table.insert(result.offices,item)
end
print('NOBLES_RESULT:'..json.encode(result))
