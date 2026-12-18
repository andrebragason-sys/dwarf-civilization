-- Petitions read for the overseer's council (0.100.204; owner 2026-12-17: "make it so that ollama can handle the
-- petitions, our goal is that it can run the civilization independently"). `p`: save, site.
-- `p.watch`: ids seen before, to learn how each ended. Reads every petition waiting, with what the council needs to judge it: who asks and why, for a guildhall how many
-- of our dwarves work that trade, for a temple how many worship that god, and whether such a hall already stands.
-- Answering is done through the game's own Petitions screen (petitions_answer.lua), as a player does: the 0.74.0
-- answer by data edits never held (the game's Accept also makes the visitor one of our civilization, settled here,
-- and records the agreement in history; observed with the owner 2026-12-17 22:34).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={petitions={},ui_open=df.global.game.main_interface.petitions.open}
local civ=df.global.plotinfo.civ_id
local citizens=dfhack.units.getCitizens(true)
local function name_of(hf) return hf and dfhack.df2utf(dfhack.translation.translateName(hf.name,false)) or nil end
-- Our trades and faiths, counted once.
local trades,faith={},{}
for _,u in ipairs(citizens) do
 local pr=df.profession[u.profession] or '?' trades[pr]=(trades[pr] or 0)+1
 local hf=df.historical_figure.find(u.hist_figure_id)
 if hf then for _,l in ipairs(hf.histfig_links) do
  if l:getType()==df.histfig_hf_link_type.DEITY then faith[l.target_hf]=(faith[l.target_hf] or 0)+1 end end end
end
-- Halls that stand: the site's locations by kind (guildhalls by profession, temples by deity).
local site=df.world_site.find(df.global.plotinfo.site_id)
local halls={GUILDHALL={},TEMPLE={}}
for _,b in ipairs(site.buildings) do
 local t=df.abstract_building_type[b:getType()]
 if t=='GUILDHALL' then pcall(function() halls.GUILDHALL[df.profession[b.contents.profession]]=true end)
 elseif t=='TEMPLE' then pcall(function() halls.TEMPLE[tostring(b.deity_data.Deity)]=true end) end
end
for _,id in ipairs(df.global.plotinfo.petitions) do
 local a=df.agreement.find(id)
 local d=a and a.details[0]
 local kind=d and df.agreement_details_type[d.type]
 local rec={id=id,kind=kind}
 if kind=='Residency' then
  rec.reason=df.history_event_reason[d.data.Residency.reason]
  for _,pt in ipairs(a.parties) do for _,hid in ipairs(pt.histfig_ids) do
   local hf=df.historical_figure.find(hid)
   if hf then
    rec.name=name_of(hf)
    local cr=df.creature_raw.find(hf.race) rec.race=cr and cr.name[0] or nil
    rec.profession=df.profession[hf.profession]
    local u=df.unit.find(hf.unit_id)
    if u then
     rec.age=math.floor(dfhack.units.getAge(u) or 0)
     local best,bl=nil,-1
     for _,s in ipairs(u.status.current_soul and u.status.current_soul.skills or {}) do if s.rating>bl then best,bl=df.job_skill[s.id],s.rating end end
     rec.best_skill=best;rec.best_skill_level=bl
    end
   end
  end end
 elseif kind=='Location' then
  local L=d.data.Location
  rec.location=df.abstract_building_type[L.type]
  rec.tier=L.tier
  if rec.location=='GUILDHALL' then
   rec.guild=df.profession[L.profession]
   rec.our_dwarves_in_trade=trades[rec.guild] or 0
   rec.hall_stands=halls.GUILDHALL[rec.guild] or false
  elseif rec.location=='TEMPLE' then
   local deity=-1 pcall(function() deity=L.deity_data.Deity end)
   rec.deity=deity
   local hf=deity>=0 and df.historical_figure.find(deity)
   rec.god=name_of(hf)
   rec.our_worshippers=deity>=0 and (faith[deity] or 0) or #citizens
   rec.hall_stands=halls.TEMPLE[tostring(deity)] or false
  end
  -- 0.100.221: the members of the guild or religion that asks, counted from its own membership: by job title the
  -- craftsdwarves' guild (The Lacy Hall, 21 of our citizens) counted 0, and Vicu's religion (The Doctrine of Swamps,
  -- 74 of our citizens) counted 0, so the council refused them some thirty times.
  for _,party in ipairs(a.parties) do
   for _,eid in ipairs(party.entity_ids) do
    local e=df.historical_entity.find(eid)
    local t=e and df.historical_entity_type[e.type]
    if t=='Guild' or t=='Religion' then
     local n=0
     for _,u in ipairs(citizens) do
      local hf=df.historical_figure.find(u.hist_figure_id)
      if hf then for _,l in ipairs(hf.entity_links) do if l.entity_id==eid then n=n+1 break end end end
     end
     rec.asked_by=dfhack.df2utf(dfhack.translation.translateName(e.name,true))
     rec.asked_by_kind=t:lower()
     rec.members=n
     if rec.location=='GUILDHALL' then rec.our_dwarves_in_trade=math.max(rec.our_dwarves_in_trade or 0,n)
     elseif rec.location=='TEMPLE' then
      rec.our_worshippers=math.max(rec.our_worshippers or 0,n)
      if not rec.god then rec.god=rec.asked_by end
     end
    end
   end
  end
 end
 table.insert(out.petitions,rec)
end
-- What became of petitions seen before and gone from the list: accepted (the game cleared its not-accepted mark) or
-- not (denied, or left to expire).
out.gone={}
local waiting={} for _,id in ipairs(df.global.plotinfo.petitions) do waiting[id]=true end
for _,id in ipairs(p.watch or {}) do
 if not waiting[id] then
  local a=df.agreement.find(id)
  out.gone[tostring(id)]=a and (a.flags.petition_not_accepted and 'not_accepted' or 'accepted') or 'unknown'
 end
end
-- Halls that already carry a location (0.100.220): their corners, so a hall given to one guild is never offered to another.
out.located={}
for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 if b.location_id>=0 then table.insert(out.located,('%d,%d,%d'):format(b.x1,b.y1,b.z)) end
end
-- Temples to no god that stand (0.100.226): a granted temple with no free hall is one of these, dedicated.
out.open_temples={}
do
 local zoned={}
 for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do if b.location_id>=0 then zoned[b.location_id]=true end end
 for _,b in ipairs(site.buildings) do
  if df.abstract_building_type[b:getType()]=='TEMPLE' and zoned[b.id] then
   local d=-1 pcall(function() d=b.deity_data.Deity end)
   local dt=-1 pcall(function() dt=b.deity_type end)
   if d<0 or dt<0 then table.insert(out.open_temples,b.id) end
  end
 end
end
-- Guildhalls owed (0.100.219): accepted guildhall agreements for this site whose trade has no guildhall standing.
out.owed={}
do
 local seen={}
 for _,a in ipairs(df.global.world.agreements.all) do
  if not a.flags.petition_not_accepted then
   for _,d in ipairs(a.details) do
    if d.type==df.agreement_details_type.Location then
     local L=d.data.Location
     if L.site==df.global.plotinfo.site_id and df.abstract_building_type[L.type]=='GUILDHALL' then
      local pr='?' pcall(function() pr=df.profession[L.profession] end)
      if not halls.GUILDHALL[pr] and not seen[pr] then seen[pr]=true table.insert(out.owed,pr) end
     end
     -- 0.100.222: a temple granted is owed too, keyed 'TEMPLE:<deity_type>:<id>' (a religion or a god).
     if L.site==df.global.plotinfo.site_id and df.abstract_building_type[L.type]=='TEMPLE' then
      local dt,id=-1,-1 pcall(function() dt=L.deity_type id=L.deity_data.Deity end)
      local key=('TEMPLE:%d:%d'):format(dt,id)
      if id>=0 and not halls.TEMPLE[tostring(id)] and not seen[key] then seen[key]=true table.insert(out.owed,key) end
     end
    end
   end
  end
 end
end
print('PETITIONS_RESULT:'..json.encode(out))
