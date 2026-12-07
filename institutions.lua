-- The fort's institutions, as the game records them. `p`: save, site, cap, act.
-- Read only, except one setting: with `act`, the game's population caps are set
-- to `cap` (the owner's cap of 1000; the game's init said 300).
-- Reports: petitions waiting, residents admitted by petition, offices filled or
-- vacant (with each holder's leading traits), the halls (locations) and their
-- staff, crimes and punishments, restraints and zones. Fair play: all of this
-- is on the game's own screens (petitions, nobles, locations, justice).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local site_id=df.global.plotinfo.site_id
local out={petitions={},residents={total=0,by_reason={}},positions={},locations={},justice={},zones={},caps={}}
local function enum(e,v) local s=e[v];return s and tostring(s) or tostring(v) end
local function hfname(id)
 local hf=df.historical_figure.find(id)
 return hf and dfhack.df2utf(dfhack.translation.translateName(hf.name,false)) or nil
end

-- Population caps.
local dw=df.global.d_init.dwarf
out.caps.before={population=dw.population_cap,strict=dw.strict_population_cap,visitors=dw.visitor_cap}
if p.act and p.cap then
 if dw.population_cap~=p.cap then dw.population_cap=p.cap end
 if dw.strict_population_cap~=p.cap then dw.strict_population_cap=p.cap end
end
out.caps.now={population=dw.population_cap,strict=dw.strict_population_cap,visitors=dw.visitor_cap}

-- Petitions waiting, and residents admitted by earlier petitions.
local waiting={}
for _,id in ipairs(df.global.plotinfo.petitions) do waiting[id]=true end
for _,a in ipairs(df.agreement.get_vector()) do
 local d=a.details[0]
 if d then
  local kind=enum(df.agreement_details_type,d.type)
  if kind=='Residency' then
   local r=d.data.Residency
   if r.site==site_id then
    local hf=-1
    for _,pt in ipairs(a.parties) do if #pt.histfig_ids>0 then hf=pt.histfig_ids[0] end end
    local reason=enum(df.history_event_reason,r.reason)
    if waiting[a.id] then
     table.insert(out.petitions,{id=a.id,kind='residency',reason=reason,histfig=hf,name=hfname(hf),
      year=d.year,tick=d.year_tick})
    elseif not a.flags.petition_not_accepted and (r.end_year<0 or r.end_year>=df.global.cur_year) then
     out.residents.total=out.residents.total+1
     out.residents.by_reason[reason]=(out.residents.by_reason[reason] or 0)+1
    end
   end
  elseif kind=='Location' and waiting[a.id] then
   local l=d.data.Location
   local ent
   for _,pt in ipairs(a.parties) do if #pt.entity_ids>0 and not ent then ent=pt.entity_ids[0] end end
   local e=ent and df.historical_entity.find(ent)
   table.insert(out.petitions,{id=a.id,kind='location',location=enum(df.abstract_building_type,l.type),tier=l.tier,
    profession=enum(df.profession,l.profession),deity_type=l.deity_type,
    petitioner=e and dfhack.df2utf(dfhack.translation.translateName(e.name,true)) or nil,year=d.year,tick=d.year_tick})
  end
 end
end

-- Offices: filled or vacant, and the holder's leading traits.
local ent=df.historical_entity.find(df.global.plotinfo.group_id)
local TRAITS={'ANXIETY_PROPENSITY','ANGER_PROPENSITY','CHEER_PROPENSITY','GREGARIOUSNESS','ACTIVITY_LEVEL',
 'EXCITEMENT_SEEKING','IMAGINATION','ART_INCLINED','ORDERLINESS','PERFECTIONIST','CAUTION','CURIOUS',
 'ALTRUISM','GREED','PRIDE','VANITY','BRAVERY','TRADITION','VIOLENT','HATE_PROPENSITY','ABSTRACT_INCLINED'}
if ent then
 local held={}
 for _,a in ipairs(ent.positions.assignments) do
  if a.histfig>=0 then held[a.position_id]=(held[a.position_id] or 0)+1 end
  held['any'..a.position_id]=true
 end
 for _,pos in ipairs(ent.positions.own) do
  local rec={code=pos.code,filled=held[pos.id] or 0,slots=held['any'..pos.id] and 1 or 0,holders={}}
  for _,a in ipairs(ent.positions.assignments) do
   if a.position_id==pos.id and a.histfig>=0 then
    local hf=df.historical_figure.find(a.histfig)
    local u=hf and df.unit.find(hf.unit_id)
    local h={name=hfname(a.histfig)}
    if u and u.status.current_soul then
     h.traits={}
     local t=u.status.current_soul.personality.traits
     for _,k in ipairs(TRAITS) do local ok,v=pcall(function() return t[k] end) if ok and v then h.traits[k]=v end end
    end
    table.insert(rec.holders,h)
   end
  end
  table.insert(out.positions,rec)
 end
end

-- The halls the game knows as locations, and their staff.
local site=df.global.plotinfo.main.fortress_site
local staff={}
for _,o in ipairs(df.global.world.occupations.all) do
 if o.site_id==site_id then
  local s=staff[o.location_id] or {}
  table.insert(s,{type=enum(df.occupation_type,o.type),filled=o.histfig_id>=0,name=o.histfig_id>=0 and hfname(o.histfig_id) or nil})
  staff[o.location_id]=s
 end
end
if site then
 for _,b in ipairs(site.buildings) do
  table.insert(out.locations,{id=b.id,type=enum(df.abstract_building_type,b:getType()),
   name=dfhack.df2utf(dfhack.translation.translateName(b.name,true)),staff=staff[b.id] or {}})
 end
end

-- Justice: crimes in this fort, punishments waiting, restraints and cages built.
local crimes,unsolved,convicted=0,0,0
for _,c in ipairs(df.global.world.crimes.all) do
 if c.site==site_id then
  crimes=crimes+1
  -- Field names differ between versions: read what exists.
  local ok,sentenced=pcall(function() return c.flags.sentenced end)
  local ok2,convict=pcall(function() return c.convict_data.convicted end)
  if not ok2 then ok2,convict=pcall(function() return c.convicted_hf end) end
  if ok and sentenced then convicted=convicted+1
  elseif ok2 and type(convict)=='number' and convict<0 then unsolved=unsolved+1 end
 end
end
local o=df.global.world.buildings.other
out.justice={crimes=crimes,unsolved=unsolved,sentenced=convicted,punishments_waiting=#df.global.plotinfo.punishments,
 chains=#o.CHAIN,cages=#o.CAGE}

-- Zones by kind.
for _,z in ipairs(o.ACTIVITY_ZONE) do
 local k=enum(df.civzone_type,z:getSubtype())
 out.zones[k]=(out.zones[k] or 0)+1
end
print('INSTITUTIONS_RESULT:'..json.encode(out))
