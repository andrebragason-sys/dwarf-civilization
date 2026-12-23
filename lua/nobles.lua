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
 -- The dungeon master (0.100.246): the fort's best animal trainer, who lets it tame wild beasts.
 -- The messenger (0.100.474): one who can plead a cause at a foreign court.
 MESSENGER={'NEGOTIATION','PERSUASION','JUDGING_INTENT'},
 DUNGEON_MASTER={'ANIMALTRAIN','ANIMALCARE','DISSECT_VERMIN'},
}
local function name(u) return dfhack.units.getReadableName(u) end
-- The officers of justice (0.100.8; the owner, 2026-12-09: interrogation pits the captain's
-- social skills against the suspect's, so choose a dwarf with high social skills; and keep
-- strong soldiers out of the sheriff's, captain's and hammerer's offices, or they beat
-- convicts to death). The score: social skills (reading intent counts double), less a
-- penalty for great strength, a fighting squad and fighting skill.
local JUSTICE={SHERIFF=true,CAPTAIN_OF_THE_GUARD=true,HAMMERER=true}
local SOCIAL={'JUDGING_INTENT','JUDGING_INTENT','INTIMIDATION','FLATTERY','CONSOLE','PACIFY','PERSUASION'}
local function fighting_squad(u)
 if u.military.squad_id<0 then return false end
 local sq=df.squad.find(u.military.squad_id)
 local ok,a=pcall(function() return sq.alias end)
 return not (ok and (a=='Fortress guard' or a=='Volunteers'))
end
function justice_score(code,u)
 local skills={}
 local total=0
 local list=code=='HAMMERER' and {'HAMMER','DISCIPLINE','JUDGING_INTENT'} or SOCIAL
 for _,s in ipairs(list) do
  local level=df.job_skill[s] and dfhack.units.getEffectiveSkill(u,df.job_skill[s]) or 0
  skills[s]=level;total=total+level
 end
 local strength=0
 pcall(function() strength=u.body.physical_attrs.STRENGTH.value end)
 skills.STRENGTH=strength
 total=total-math.max(0,math.floor((strength-1250)/100))*2
 local melee=0
 for _,s in ipairs({'MELEE_COMBAT','WRESTLING','STRIKING','AXE','SWORD','MACE','HAMMER','SPEAR'}) do
  if df.job_skill[s] and not (code=='HAMMERER' and s=='HAMMER') then melee=math.max(melee,dfhack.units.getEffectiveSkill(u,df.job_skill[s])) end
 end
 skills.MELEE=melee
 total=total-melee
 if fighting_squad(u) then total=total-20;skills.SOLDIER=1 end
 return total,skills
end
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
-- 0.100.474: any number of messengers may be named, so the office has no seat until the first is: one is made, as the nobles' screen does.
local mpos,midx for i,pos in ipairs(ent.positions.own) do if pos.code=='MESSENGER' then mpos,midx=pos,i end end
if mpos and not offices.MESSENGER then
 if p.mode=='assign' and (p.assign or {}).MESSENGER then
  local a=df.entity_position_assignment:new()
  a.id=ent.positions.next_assignment_id ent.positions.next_assignment_id=a.id+1
  a.histfig=-1 a.histfig2=-1 a.position_id=mpos.id a.position_vector_idx=midx a.squad_id=-1 a.ab_id=-1 a.st_id=-1 a.assigned_army_controller_id=-1
  a.vassal_of_entity_id=-1 a.vassal_of_position_profile_id=-1
  ent.positions.assignments:insert('#',a)
  offices.MESSENGER={code='MESSENGER',assignment=a.id,index=#ent.positions.assignments-1}
 else offices.MESSENGER={code='MESSENGER'} end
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
   if JUSTICE[code] then total,skills=justice_score(code,u)
   else
   for i,s in ipairs(SKILLS[code]) do
    local level=dfhack.units.getEffectiveSkill(u,df.job_skill[s])
    skills[s]=level;total=total+level*(4-i)
   end
   end
   if office.holder and office.holder.id==u.id then item.holder_score=total end
   table.insert(item.candidates,{id=u.id,name=name(u),profession=dfhack.units.getProfessionName(u),
    skills=skills,score=total,offices=holders[u.hist_figure_id] or 0})
  end
  table.sort(item.candidates,function(a,b) if a.score~=b.score then return a.score>b.score end return a.id<b.id end)
  while #item.candidates>6 do table.remove(item.candidates) end
 end
 table.insert(result.offices,item)
end
print('NOBLES_RESULT:'..json.encode(result))
