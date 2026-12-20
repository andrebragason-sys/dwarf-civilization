-- The character of the dwarves a district is for (0.100.178; owner 2026-12-17: "make variations that are dependent on
-- the character of the relevant dwarves (and make sure those stats get by ollama when it comes time to decide what to
-- build)"). `p`: save, site, group ('militia' | 'guilds' | 'faith').
--   militia: the militia commander and every soldier of a fighting squad (not the volunteers, not the fortress guard);
--   guilds : the five most skilled citizens in each chartered trade (masonry, smithing, crafts, weaving);
--   faith  : every citizen who worships a god, and each god with its worshippers and their average devotion.
-- For the group: how many, the average of each personality facet (0-100) and value (-50..50), and the named leaders'
-- own facets far from the middle. Only what the game shows a player on a dwarf's sheet.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local citizens=dfhack.units.getCitizens(true,true)
local function name(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end
local members,leaders={},{}
local out={group=p.group,count=0,traits={},values={},leaders={},gods={}}
local function skill(u,list) local n=0 for _,s in ipairs(list) do local ok,v=pcall(dfhack.units.getEffectiveSkill,u,df.job_skill[s]) if ok and v then n=n+v end end return n end
if p.group=='militia' then
 local ent=df.historical_entity.find(df.global.plotinfo.group_id)
 for _,id in ipairs(ent.squads) do local s=df.squad.find(id)
  local alias='' pcall(function() alias=s.alias end)
  if s and alias~='Volunteers' and alias~='Fortress guard' then
   for _,pos in ipairs(s.positions) do local hf=pos.occupant>=0 and df.historical_figure.find(pos.occupant)
    local u=hf and df.unit.find(hf.unit_id) if u and dfhack.units.isAlive(u) then members[#members+1]=u end end
  end
 end
 for _,u in ipairs(citizens) do for _,np in ipairs(dfhack.units.getNoblePositions(u) or {}) do
  if np.position.code=='MILITIA_COMMANDER' then leaders[#leaders+1]={u=u,role='militia commander'} end end end
elseif p.group=='guilds' then
 local TRADES={masons={'MASONRY','CUT_STONE','ENGRAVE_STONE'},smiths={'FORGE_WEAPON','FORGE_ARMOR','FORGE_FURNITURE','SMELT'},
  crafts={'STONECRAFT','WOODCRAFT','BONECARVE','GLASSMAKER'},weavers={'WEAVING','CLOTHESMAKING','SPINNING','DYER'}}
 local seen={}
 for trade,list in pairs(TRADES) do
  local ranked={}
  for _,u in ipairs(citizens) do local v=skill(u,list) if v>0 then ranked[#ranked+1]={u=u,v=v} end end
  table.sort(ranked,function(a,b) return a.v>b.v end)
  for i=1,math.min(5,#ranked) do local u=ranked[i].u if not seen[u.id] then seen[u.id]=true;members[#members+1]=u end
   if i==1 then leaders[#leaders+1]={u=u,role='master '..trade} end end
 end
elseif p.group=='faith' then
 local gods={}
 for _,u in ipairs(citizens) do
  local hf=df.historical_figure.find(u.hist_figure_id) local prays=false
  if hf then for _,l in ipairs(hf.histfig_links) do
   if df.histfig_hf_link_deityst:is_instance(l) then
    local g=df.historical_figure.find(l.target_hf)
    if g then local k=g.id local e=gods[k] or {name=dfhack.df2utf(dfhack.translation.translateName(g.name,true)),spheres={},n=0,devotion=0}
     if #e.spheres==0 then
      for _,path in ipairs({function() return g.info.spheres.spheres end,function() return g.info.metaphysical.spheres end}) do
       local ok,list=pcall(path)
       if ok and list and #e.spheres==0 then for _,sp in ipairs(list) do e.spheres[#e.spheres+1]=df.sphere_type[sp] end end
      end
     end
     e.n=e.n+1;e.devotion=e.devotion+(l.link_strength or 0);gods[k]=e;prays=true end
   end end end
  if prays then members[#members+1]=u end
 end
 for _,e in pairs(gods) do e.devotion=math.floor(e.devotion/math.max(1,e.n)) out.gods[#out.gods+1]=e end
 table.sort(out.gods,function(a,b) return a.n>b.n end)
 while #out.gods>6 do table.remove(out.gods) end
end
-- Averages.
local tsum,vsum,vn={},{},{}
for _,u in ipairs(members) do
 local soul=u.status.current_soul
 if soul then
  out.count=out.count+1
  for k,v in pairs(soul.personality.traits) do if type(k)=='string' then tsum[k]=(tsum[k] or 0)+v end end
  for _,v in ipairs(soul.personality.values) do local k=df.value_type[v.type] if k then vsum[k]=(vsum[k] or 0)+v.strength;vn[k]=(vn[k] or 0)+1 end end
 end
end
for k,s in pairs(tsum) do out.traits[k]=math.floor(s/math.max(1,out.count)+0.5) end
for k,s in pairs(vsum) do out.values[k]=math.floor(s/math.max(1,out.count)+0.5) end   -- Unheld values count as 0.
for _,l in ipairs(leaders) do
 local soul=l.u.status.current_soul local far={}
 if soul then for k,v in pairs(soul.personality.traits) do if type(k)=='string' and (v>=70 or v<=30) then far[k]=v end end end
 out.leaders[#out.leaders+1]={name=name(l.u),role=l.role,traits=far}
end
print('GROUP_RESULT:'..json.encode(out))
