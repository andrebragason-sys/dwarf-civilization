-- Characters to follow (0.81.0). `p`: save, site, follow (unit ids already followed).
-- Finds abnormal behaviour the fort can see: a child who has killed, a citizen
-- or resident who has killed one of the fort's own (a crime on the record), a
-- dwarf gone berserk, insane, melancholy or raving. Only what the game shows
-- the player counts: a death on the record with its killer known, a mood that
-- shows. For each followed dwarf it also reports where they are and how they
-- are, for the storytellers.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={found={},followed={}}
local function name(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end
local function age(u) local ok,a=pcall(dfhack.units.getAge,u,true) return ok and a and math.floor(a) or nil end
local function ours(u) return u and (dfhack.units.isCitizen(u) or dfhack.units.isResident(u) or dfhack.units.isOwnCiv(u)) end
local function child(u) return dfhack.units.isChild(u) or dfhack.units.isBaby(u) end
local kills={}
-- Deaths on the record whose killer is known and is one of ours.
pcall(function()
 for _,inc in ipairs(df.global.world.incidents.all) do
  if inc.type==df.incident_type.Death and inc.criminal>=0 and inc.site==df.global.plotinfo.site_id then
   local victim,killer=df.unit.find(inc.victim),df.unit.find(inc.criminal)
   local known=true
   pcall(function() if inc.flags.discovered==false then known=false end end)
   -- Fair play: a body drained of blood is found, but nobody saw who did it.
   pcall(function() if df.death_type[inc.death_cause]=='DRAIN_BLOOD' then known=false end end)
   if known and killer and victim and ours(killer) and (dfhack.units.isCitizen(victim) or dfhack.units.isOwnCiv(victim)) and victim.id~=killer.id then
    local k=kills[killer.id] or {unit=killer,victims={}}
    table.insert(k.victims,{name=name(victim),year=inc.event_year,tick=inc.event_time})
    kills[killer.id]=k
   end
  end
 end
end)
for id,k in pairs(kills) do
 local u=k.unit
 table.insert(out.found,{id=id,hf=u.hist_figure_id,name=name(u),age=age(u),child=child(u),
  kind=child(u) and 'a child who has killed' or 'a killer of the fort\'s own',victims=k.victims})
end
-- Moods the fort can see.
local MOODS={Berserk='gone berserk',Insane='gone insane',Melancholy='lost to melancholy',Raving='stark raving mad'}
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local m=df.mood_type[u.mood]
 if m and MOODS[m] then
  table.insert(out.found,{id=u.id,hf=u.hist_figure_id,name=name(u),age=age(u),child=child(u),kind=MOODS[m]})
 end
end
-- How the followed are now.
for _,id in ipairs(p.follow or {}) do
 local u=df.unit.find(id)
 if u then
  local rec={id=id,name=name(u),age=age(u),child=child(u),alive=dfhack.units.isAlive(u),
   on_map=dfhack.units.isActive(u),mood=df.mood_type[u.mood],pos={x=u.pos.x,y=u.pos.y,z=u.pos.z}}
  pcall(function() rec.stress=u.status.current_soul.personality.stress end)
  pcall(function() rec.job=u.job.current_job and dfhack.job.getName(u.job.current_job) or nil end)
  pcall(function() rec.caged=u.flags1.caged;rec.chained=u.flags1.chained end)
  pcall(function() rec.profession=dfhack.units.getProfessionName(u) end)
  table.insert(out.followed,rec)
 end
end
print('FOLLOW_RESULT:'..json.encode(out))
