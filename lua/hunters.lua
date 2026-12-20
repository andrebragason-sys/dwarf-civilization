-- Hunters (0.100.65; production chain 4: crossbows and bolts put to use). Hunting is a civilian's
-- labour, as the player enables it: a hunter takes a crossbow and bolts from the stockpiles and
-- brings game to the butcher (meat, fat for soap, hides, bones). `p`: save, site, want (hunters
-- wanted, by the fort's size), act. The best of those not in a squad, not nobles and not miners
-- (crossbow, ambush and observation skill) hunt; anyone beyond the count stops.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local HUNT=df.unit_labor.HUNT
local nobles={}
local ent=df.historical_entity.find(df.global.plotinfo.group_id)
if ent then for _,a in ipairs(ent.positions.assignments) do if a.histfig>=0 then nobles[a.histfig]=true end end end
local function skill(u,s) return df.job_skill[s] and dfhack.units.getEffectiveSkill(u,df.job_skill[s]) or 0 end
local pool,hunting={},{}
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 if dfhack.units.isAdult(u) then
  if u.status.labors[HUNT] then table.insert(hunting,u) end
  if u.military.squad_id<0 and not nobles[u.hist_figure_id] and not u.status.labors.MINE
    and not (u.status.current_soul and u.status.current_soul.personality.stress>=50000) then
   table.insert(pool,{u=u,score=3*skill(u,'CROSSBOW')+skill(u,'SNEAK')+skill(u,'SITUATIONAL_AWARENESS')})
  end
 end
end
table.sort(pool,function(a,b) if a.score~=b.score then return a.score>b.score end return a.u.id<b.u.id end)
local chosen={}
for i=1,math.min(p.want or 0,#pool) do chosen[pool[i].u.id]=pool[i].u end
local out={hunters={},started={},stopped={}}
for _,u in ipairs(hunting) do
 if not chosen[u.id] and p.act then u.status.labors[HUNT]=false;table.insert(out.stopped,dfhack.df2utf(dfhack.units.getReadableName(u))) end
end
for id,u in pairs(chosen) do
 if not u.status.labors[HUNT] and p.act then u.status.labors[HUNT]=true;table.insert(out.started,dfhack.df2utf(dfhack.units.getReadableName(u))) end
 table.insert(out.hunters,dfhack.df2utf(dfhack.units.getReadableName(u)))
end
print('HUNTERS_RESULT:'..json.encode(out))
