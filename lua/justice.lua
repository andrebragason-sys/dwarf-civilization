-- Justice (0.100.2; the owner, 2026-12-08: "make sure the dungeon is always on its own
-- floor ... build your plan to fix the justice system ... appoint a hammerer when we hit
-- a metric that makes sense, and that job becomes available").
-- `p`: save, site, mode:
--   'survey'  p.cx, p.cy, p.zs (levels to try, in order), p.r: the first level with no
--             open ground within r of the stair (a floor for the jail alone) whose level
--             below has the stair at its centre.
--   'state'   the record: open cases by kind, sentences waiting, prisoners held, the
--             restraints and dungeon zones, the officers and whether they can serve, and
--             whether the hammerer's office exists and is free. With p.retire_z: dungeon
--             zones on any other level (the old jail) and their chains are taken down, so
--             the jail stands on its own floor alone (only while nobody is held there).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={mode=p.mode}
local function shape(x,y,z)
 local tt=dfhack.maps.getTileType(x,y,z)
 return tt and df.tiletype_shape[df.tiletype.attrs[tt].shape]
end

-- Who might not be what they seem (0.100.5; the owner: spies, vampires and outlaws come
-- under false names). Only what a player can see on the unit list and the character
-- sheet: never a unit's true identity, which only an interrogation may bring out.
--   * a name not in the language of its bearer's people (an elf with a goblin name);
--   * a performer or scholar who goes armed;
--   * a practised liar or schemer (LYING, INTRIGUE) among visitors and newcomers;
--   * a dwarf of the fort never once seen to eat, drink or sleep in a week of watching
--     (the sign of the undead; five dwarves had been found drained of blood).
_G.claude_needs_seen=_G.claude_needs_seen or {}
local W_ROLE=(df.inv_item_role_type and df.inv_item_role_type.Weapon) or 1
local S_ROLE=(df.inv_item_role_type and df.inv_item_role_type.Strapped) or 10
local ARTS={BARD=true,POET=true,DANCER=true,SCHOLAR=true,PHILOSOPHER=true,HISTORIAN=true,ASTRONOMER=true,MATHEMATICIAN=true,
 NATURALIST=true,CHEMIST=true,GEOGRAPHER=true,SCRIBE=true,MONK=true,PERFORMER=true,MUSICIAN=true}
local NEEDS={Eat=true,Drink=true,DrinkItem=true,Sleep=true,EatItem=true}
local function people()
 local list={}
 for _,u in ipairs(df.global.world.units.active) do
  if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not dfhack.units.isAnimal(u)
    and (dfhack.units.isCitizen(u) or dfhack.units.isResident(u) or dfhack.units.isVisitor(u)) then table.insert(list,u) end
 end
 return list
end
local now=df.global.cur_year*403200+df.global.cur_year_tick
-- Suspicion is built, not declared (0.100.8; the owner: "the suspicion needs to build over
-- time ... based on dwarves observing oddities ... and how well [they] have skills in areas
-- that would deduct discrepancies"). Each look (a quarter day), every citizen awake within
-- ten tiles of someone odd adds to the suspicion: one point, and as many again as their
-- skill in what would show it (a judge of intent hears the lie; a reader knows a tongue; an
-- observer sees the weapon or the meals never eaten). It fades by a fiftieth a day, so it
-- must be kept up; a suspect is noted at THRESHOLD points.
if _G.claude_suspicion_v~=2 then _G.claude_suspicion={};_G.claude_suspicion_v=2 end  -- 0.100.9: the first scores ran away.
_G.claude_suspicion=_G.claude_suspicion or {}
local THRESHOLD=tonumber(p.threshold) or 25
-- The never-eats sign is trusted only while the watching is good: if more than a tenth of
-- the fort's adults would show it, the looks are too few, not the fort full of the undead.
local NEVER_OK=false
pcall(function()
 local watched,never=0,0
 for _,c in ipairs(dfhack.units.getCitizens(true,true)) do
  local r=_G.claude_needs_seen[c.id]
  if dfhack.units.isAdult(c) and r and (r.looks or 0)>=40 then
   watched=watched+1
   if r.last<0 then never=never+1 end
  end
 end
 NEVER_OK=watched>=20 and never*10<=watched
end)
local function tells_of(u,usual)
 local tells={}
 local vis=dfhack.units.getVisibleName(u)
 if usual[u.race] and vis.language~=usual[u.race] then
  table.insert(tells,{text='a name not in the tongue of their people',skills={'READING','WRITING','SITUATIONAL_AWARENESS'}}) end
 local prof=df.profession[u.profession] or ''
 if ARTS[prof] then
  for _,inv in ipairs(u.inventory) do
   if inv.item:getType()==df.item_type.WEAPON and (inv.mode==W_ROLE or inv.mode==S_ROLE) then
    table.insert(tells,{text='a '..prof:lower()..' who goes armed',skills={'SITUATIONAL_AWARENESS'}}) break end
  end
 end
 if not dfhack.units.isCitizen(u) or (u.flags2.visitor or false) then
  for _,sk in ipairs({'LYING','INTRIGUE'}) do
   if dfhack.units.getNominalSkill(u,df.job_skill[sk],true)>=6 then
    table.insert(tells,{text='a practised '..(sk=='LYING' and 'liar' or 'schemer'),skills={'JUDGING_INTENT'}}) end
  end
 end
 local r=_G.claude_needs_seen[u.id]
 if r and NEVER_OK and dfhack.units.isCitizen(u) and dfhack.units.isAdult(u) and r.last<0 and now-r.first>=8400 and (r.looks or 0)>=40 then
  table.insert(tells,{text='never seen to eat, drink or sleep in a week',skills={'SITUATIONAL_AWARENESS'}})
 end
 return tells
end
local function usual_tongues(ppl)
 local lang={}
 for _,u in ipairs(ppl) do
  local l=dfhack.units.getVisibleName(u).language
  lang[u.race]=lang[u.race] or {}
  lang[u.race][l]=(lang[u.race][l] or 0)+1
 end
 local usual={}
 for race,t in pairs(lang) do local best,bn for l,n in pairs(t) do if not bn or n>bn then best,bn=l,n end end usual[race]=best end
 usual[df.global.plotinfo.race_id]=df.historical_entity.find(df.global.plotinfo.civ_id).name.language
 return usual
end
if p.mode=='watch' then
 local seen=_G.claude_needs_seen
 local ppl=people()
 for _,u in ipairs(ppl) do
  local r=seen[u.id] or {first=now,last=-1,looks=0}
  r.looks=(r.looks or 0)+1
  local j=u.job.current_job
  if j and NEEDS[df.job_type[j.job_type] or ''] then r.last=now end
  seen[u.id]=r
 end
 local usual=usual_tongues(ppl)
 local citizens=dfhack.units.getCitizens(true,true)
 for id,rec in pairs(_G.claude_suspicion) do rec.score=rec.score*0.995 end
 for _,u in ipairs(ppl) do
  local tells=tells_of(u,usual)
  if #tells>0 then
   local rec=_G.claude_suspicion[u.id] or {score=0,by={}}
   for _,c in ipairs(citizens) do
    local j=c.job.current_job
    if c.id~=u.id and c.pos.z==u.pos.z and math.abs(c.pos.x-u.pos.x)<=10 and math.abs(c.pos.y-u.pos.y)<=10
      and not (j and (df.job_type[j.job_type]=='Sleep' or df.job_type[j.job_type]=='Rest')) and dfhack.units.isAdult(c) then
     for _,t in ipairs(tells) do
      local best=0
      for _,sk in ipairs(t.skills) do best=math.max(best,dfhack.units.getEffectiveSkill(c,df.job_skill[sk])) end
      local day=math.floor(now/1200)
      rec.seen=rec.seen or {}
      local key=c.id..'|'..t.text
      if rec.seen[key]~=day then
       rec.seen[key]=day
       local pts=1+best
       rec.score=rec.score+pts
       local nm=dfhack.df2utf(dfhack.units.getReadableName(c)):match('^[^,]+')
       rec.by[nm]=(rec.by[nm] or 0)+pts
      end
     end
    end
   end
   _G.claude_suspicion[u.id]=rec
  end
 end
 print('JUSTICE_RESULT:'..json.encode({mode='watch'}))
 return
end
local function suspects()
 local list={}
 local ppl=people()
 local usual=usual_tongues(ppl)
 for _,u in ipairs(ppl) do
  local rec=_G.claude_suspicion[u.id]
  local tells=tells_of(u,usual)
  if rec and #tells>0 and rec.score>=THRESHOLD then
   local by={} for nm,pts in pairs(rec.by) do table.insert(by,{nm,pts}) end
   table.sort(by,function(a,b) return a[2]>b[2] end)
   local names={} for i=1,math.min(3,#by) do names[i]=by[i][1] end
   local texts={} for _,t in ipairs(tells) do table.insert(texts,t.text) end
   table.insert(list,{id=u.id,name=dfhack.df2utf(dfhack.units.getReadableName(u)),citizen=dfhack.units.isCitizen(u),
    race=dfhack.df2utf(dfhack.units.getRaceReadableName(u) or ''),profession=dfhack.units.getProfessionName(u),
    tells=texts,score=math.floor(rec.score),noticed_by=names})
  end
 end
 table.sort(list,function(a,b) return a.score>b.score end)
 return list
end
-- Interrogation (0.100.6). The game's own job: the captain of the guard (or the sheriff)
-- meets the subject and questions them, and the justice screen gets a report (what the
-- player reads in the Intelligence tab). A hand-made InterrogateSubject job, naming the
-- subject and given to a fit, idle officer, is carried out exactly so (two reports on
-- Ast Lolokudar in Summer 263 proved it). `p.unit`: the subject; `p.officer`: a role.
-- Convict (0.100.18), as the justice screen does (learned from the overseer's own conviction of
-- crime 5, 08:00 on 2026-12-09): the accused, and the identity the witness report saw, are copied
-- from that witness report onto the crime, and the crime is sentenced. Only on a confession: the
-- report's witness and accused must be the same unit.
if p.mode=='convict' then
 local out={status='no such case'}
 for _,c in ipairs(df.global.world.crimes.all) do
  if c.id==p.crime then
   if c.flags.sentenced then out.status='already sentenced'
   elseif not c.flags.needs_trial then out.status='not awaiting trial'
   else
    local w
    for _,x in ipairs(c.witnesses) do if x.accused_id==p.unit and x.witness_id==p.unit then w=x end end
    local u=df.unit.find(p.unit)
    if not w then out.status='no confession'
    elseif not u or dfhack.units.isDead(u) then out.status='accused not here'
    elseif p.act then
     c.accused=p.unit
     c.accused_hf.hfid=w.accused_ihf.hfid
     c.accused_hf.visual_hfid=w.accused_ihf.visual_hfid
     c.accused_hf.historical_hfid=w.accused_ihf.historical_hfid
     c.accused_hf.all_witnessed_ident:resize(0)
     for _,id in ipairs(w.accused_ihf.all_witnessed_ident) do c.accused_hf.all_witnessed_ident:insert('#',id) end
     c.flags.sentenced=true
     out.status='convicted'
     out.name=dfhack.df2utf(dfhack.units.getReadableName(u))
     out.crime=df.crime_type[c.mode] or tostring(c.mode)
     out.year=c.event_year
     out.prison=c.punishment.prison_time;out.hammer=c.punishment.hammerstrikes;out.death=c.punishment.flags.death_sentence
    else out.status='would convict' end
   end
  end
 end
 print('JUSTICE_RESULT:'..json.encode(out))
 return
end
-- Social skill (0.100.81; owner, 2026-12-11: "the captain of the guard must have a high social skill for
-- this to be successful"): the officer's, counted as the nobles service counts it (reading intent twice),
-- and the subject's skill at deceit (lying twice, intrigue, persuasion).
local function social_of(u)
 local t=2*dfhack.units.getEffectiveSkill(u,df.job_skill.JUDGING_INTENT)
 for _,s in ipairs({'INTIMIDATION','FLATTERY','CONSOLE','PACIFY','PERSUASION'}) do t=t+dfhack.units.getEffectiveSkill(u,df.job_skill[s]) end
 return t
end
local function deceit_of(u)
 return 2*dfhack.units.getEffectiveSkill(u,df.job_skill.LYING)+dfhack.units.getEffectiveSkill(u,df.job_skill.INTRIGUE)
  +dfhack.units.getEffectiveSkill(u,df.job_skill.PERSUASION)
end
if p.mode=='interrogate' then
 local subj=df.unit.find(p.unit)
 local officer
 for _,role in ipairs(p.roles or {'CAPTAIN_OF_THE_GUARD','SHERIFF'}) do
  for _,u in ipairs(dfhack.units.getUnitsByNobleRole(role) or {}) do
   local care=false
   pcall(function() for k,v in pairs(u.health.flags) do if v and tostring(k):find('^rq_') then care=true end end end)
   if not officer and not care and not u.job.current_job then officer=u;out.role=role end
  end
 end
 local busy=false
 local orphan
 local link=df.global.world.jobs.list.next
 while link do local j=link.item
  if j and j.job_type==df.job_type.InterrogateSubject then
   if dfhack.job.getWorker(j) then busy=true else orphan=orphan or j end
  end
  link=link.next end
 -- An interrogation left without its officer (0.100.10: the captain went off to collect webs
 -- and the job sat unworked, blocking every other) is handed to a free officer again.
 if orphan and not busy then
  if officer and p.act and dfhack.job.addWorker(orphan,officer) then
   officer.job.current_job=orphan
   out.status='resumed'
   out.officer=dfhack.df2utf(dfhack.units.getReadableName(officer))
   for _,r in ipairs(orphan.general_refs) do pcall(function() local u=df.unit.find(r.unit_id) if u then out.subject=dfhack.df2utf(dfhack.units.getReadableName(u)) end end) end
  else out.status='waiting for an officer' end
  print('JUSTICE_RESULT:'..json.encode(out))
  return
 end
 if not subj or not dfhack.units.isActive(subj) or dfhack.units.isDead(subj) then out.status='no subject'
 elseif busy then out.status='an interrogation is under way'
 elseif not officer then out.status='no officer free'
 elseif p.min_social and (social_of(officer)<p.min_social or social_of(officer)<=deceit_of(subj)) then
  -- Not begun: the officer would not get the truth out of them (0.100.81).
  out.status='officer not skilled enough'
  out.officer=dfhack.df2utf(dfhack.units.getReadableName(officer))
  out.social=social_of(officer);out.deceit=deceit_of(subj)
 elseif not dfhack.maps.canWalkBetween(officer.pos,subj.pos) then out.status='unreachable'
 elseif p.act then
  local j=df.job:new()
  j.job_type=df.job_type.InterrogateSubject
  j.pos:assign(subj.pos)
  local ref=df.general_ref_unit_interrogateest:new()
  ref.unit_id=subj.id
  j.general_refs:insert('#',ref)
  dfhack.job.linkIntoWorld(j,true)
  if dfhack.job.addWorker(j,officer) then
   officer.job.current_job=j
   out.status='begun'
   out.officer=dfhack.df2utf(dfhack.units.getReadableName(officer))
   out.subject=dfhack.df2utf(dfhack.units.getReadableName(subj))
  else pcall(dfhack.job.removeJob,j);out.status='refused' end
 end
 print('JUSTICE_RESULT:'..json.encode(out))
 return
end
-- The way in, dug down from above (0.100.9): the game will not dig up through a stair into
-- rock, so the jail's shaft is dug down from a rock tile beside open floor on a level above
-- (p.levels), rock all the way down to the jail's level (p.z) and dry, and the hall (13x13,
-- three tiles past the shaft) solid too; the one nearest p.cx, p.cy within p.r.
if p.mode=='entry' then
 local function sh(x,y,z) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype_shape[df.tiletype.attrs[tt].shape] end
 -- Dry stone only (0.100.10: the first jail level, 138, was soil in a wet layer and flooded).
 local STONE={STONE=true,MINERAL=true,LAVA_STONE=true,FEATURE=true,FROZEN_LIQUID=false}
 local function dry(x,y,z)
  local f=dfhack.maps.getTileFlags(x,y,z)
  local tt=dfhack.maps.getTileType(x,y,z)
  local mat=tt and df.tiletype_material[df.tiletype.attrs[tt].material]
  return f and not f.water_table and f.flow_size==0 and not f.outside and (STONE[mat] or mat=='CONSTRUCTION')
 end
 local best,bd
 for _,Z in ipairs(p.zs or {p.z}) do
 p.z=Z
 for _,L in ipairs(p.levels_of and p.levels_of[tostring(Z)] or p.levels or {}) do
  for x=p.cx-p.r,p.cx+p.r do for y=p.cy-p.r,p.cy+p.r do
   if sh(x,y,L)=='WALL' and not dfhack.buildings.findAtTile(x,y,L) then
    local open=false
    for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
     local f=dfhack.maps.getTileFlags(x+d[1],y+d[2],L)
     if sh(x+d[1],y+d[2],L)=='FLOOR' and f and not f.hidden and not f.outside then open=true end
    end
    local d=math.abs(x-p.cx)+math.abs(y-p.cy)
    if open and (not bd or d<bd) then
     local ok=true
     for z=p.z,L-1 do if sh(x,y,z)~='WALL' or not dry(x,y,z) then ok=false end end
     for hx=x-7,x+7 do for hy=y+1,y+16 do if ok and (sh(hx,hy,p.z)~='WALL' or not dry(hx,hy,p.z)) then ok=false end end end
     -- A floor of its own: nothing open on the jail's level within 20 tiles of the hall.
     if ok then
      for qx=x-20,x+20 do for qy=y-11,y+29 do
       local f=dfhack.maps.getTileFlags(qx,qy,p.z)
       if ok and f and not f.hidden and sh(qx,qy,p.z)~='WALL' then ok=false end
      end end
     end
     if ok then best,bd={x=x,y=y,top=L,z=Z},d end
    end
   end
  end end
  if best then break end
 end
 if best then break end
 end
 out.entry=best
 print('JUSTICE_RESULT:'..json.encode(out))
 return
end
if p.mode=='survey' then
 out.levels={}
 for _,z in ipairs(p.zs or {}) do
  local open=0
  for x=p.cx-p.r,p.cx+p.r do for y=p.cy-p.r,p.cy+p.r do
   local f=dfhack.maps.getTileFlags(x,y,z)
   local sh=shape(x,y,z)
   if f and not f.hidden and sh and sh~='WALL' then open=open+1 end
   if f and f.outside then open=open+1 end
  end end
  local below=shape(p.cx,p.cy,z-1) or '?'
  local row={z=z,open=open,below=below}
  table.insert(out.levels,row)
  if open==0 and below:find('STAIR') and not out.z then out.z=z end
 end
 print('JUSTICE_RESULT:'..json.encode(out))
 return
end

local site=df.global.plotinfo.site_id
-- The way up to the jail's floor (0.100.4): a constructed up-stair on open floor below it.
if p.stair and p.act then
 local q=p.stair
 local sh=shape(q.x,q.y,q.z)
 local b=dfhack.buildings.findAtTile(q.x,q.y,q.z)
 if sh and sh:find('STAIR') then out.stair='built'
 elseif b then out.stair='waiting'
 elseif sh=='FLOOR' then
  local ok,nb=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Construction,
   subtype=df.construction_type.UpStair,pos={x=q.x,y=q.y,z=q.z}})
  if ok and nb then
   pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end)
   out.stair='planned'
  else out.stair='refused' end
 else out.stair='not floor: '..tostring(sh) end
end
-- The fortress guard (0.100.7): a small squad under the captain of the guard, so a sentence
-- does not wait while the officers lie wounded (one prison term waited so in 263). Hale
-- adults not in a squad, not nobles and not miners, the most disciplined first; kept off
-- duty at their trades (no sparring), for the jail's work.
if p.guard and p.act then pcall(function()
 local ent=df.historical_entity.find(df.global.plotinfo.group_id)
 local cpos for _,pos in ipairs(ent.positions.own) do if pos.code=='CAPTAIN_OF_THE_GUARD' then cpos=pos end end
 local a for _,x in ipairs(ent.positions.assignments) do if cpos and x.position_id==cpos.id and x.histfig>=0 then a=x end end
 if not a then out.guard='no captain' return end
 local sq=a.squad_id>=0 and df.squad.find(a.squad_id)
 if not sq then
  local ok,made=pcall(dfhack.military.makeSquad,a.id)
  if ok and made then sq=made;sq.alias='Fortress guard';out.guard_made=true else out.guard='refused: '..tostring(made) return end
 end
 pcall(function() sq.alias='Fortress guard' end)
 -- The captain leads the guard from its first place (0.100.19). makeSquad left that place empty,
 -- and with no captain in the guard no sentence was ever carried out (Vabok's waited for an
 -- officer for days). The API refuses the leader's place, so it is written as the game records it.
 local capu
 pcall(function() local hf=df.historical_figure.find(a.histfig) capu=hf and df.unit.find(hf.unit_id) end)
 if capu and sq.positions[0].occupant<0 and capu.military.squad_id<0 then
  sq.positions[0].occupant=capu.hist_figure_id
  capu.military.squad_id=sq.id;capu.military.squad_position=0
  out.guard_captain=dfhack.df2utf(dfhack.units.getReadableName(capu))
 end
 for i,r in ipairs(df.global.plotinfo.alerts.routines) do if r.name=='Off duty' then sq.cur_routine_idx=i end end
 local members=0 for i=1,#sq.positions-1 do if sq.positions[i].occupant>=0 then members=members+1 end end
 local miner={}
 for _,d in ipairs(df.global.plotinfo.labor_info.work_details) do if d.allowed_labors.MINE then for _,id in ipairs(d.assigned_units) do miner[id]=true end end end
 local pool={}
 for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
  if dfhack.units.isAdult(u) and u.military.squad_id<0 and #u.body.wounds==0 and not miner[u.id]
    and #(dfhack.units.getNoblePositions(u) or {})==0 then table.insert(pool,u) end
 end
 table.sort(pool,function(x,y) return dfhack.units.getEffectiveSkill(x,df.job_skill.DISCIPLINE)>dfhack.units.getEffectiveSkill(y,df.job_skill.DISCIPLINE) end)
 out.guard_added={}
 local k=1
 while members<p.guard and pool[k] do
  for i=1,#sq.positions-1 do
   if sq.positions[i].occupant<0 then
    local ok,done=pcall(dfhack.military.addToSquad,pool[k].id,sq.id,i)
    if ok and done==true then members=members+1;table.insert(out.guard_added,dfhack.df2utf(dfhack.units.getReadableName(pool[k]))) end
    break
   end
  end
  k=k+1
 end
 out.guard=members
end) end
-- The first plan's stair mark at the jail's level, above the central stair, is withdrawn.
if p.clear and p.act then
 local f=dfhack.maps.getTileFlags(p.clear.x,p.clear.y,p.clear.z)
 if f and f.dig~=df.tile_dig_designation.No then f.dig=df.tile_dig_designation.No;out.cleared=true end
end
-- The record of crimes.
out.cases={};out.open=0;out.sentenced=0;out.murders=0
for _,c in ipairs(df.global.world.crimes.all) do
 if c.site==site then
  local kind=(df.crime_type and df.crime_type[c.mode]) or ('crime'..c.mode)
  if c.flags.sentenced then out.sentenced=out.sentenced+1
  elseif c.flags.needs_trial then
   out.open=out.open+1
   out.cases[kind]=(out.cases[kind] or 0)+1
   if kind=='Murder' and c.flags.discovered then out.murders=out.murders+1 end
  end
 end
end
-- Sentences waiting and being served.
out.punishments=0;out.waiting=0;out.in_prison=0
for _,pu in ipairs(df.global.plotinfo.punishments) do
 out.punishments=out.punishments+1
 if pu.prison_counter>0 and pu.chain<0 then out.waiting=out.waiting+1 end
 if pu.chain>=0 then out.in_prison=out.in_prison+1 end
end
-- Restraints and dungeons.
out.chains=0;out.cages=0;out.dungeons={}
for _,b in ipairs(df.global.world.buildings.all) do
 local t=df.building_type[b:getType()]
 if t=='Chain' then out.chains=out.chains+1 elseif t=='Cage' then out.cages=out.cages+1 end
end
local function held_in(z)
 for _,u in ipairs(df.global.world.units.active) do
  if u.flags1.chained and u.pos.z==z.z and u.pos.x>=z.x1 and u.pos.x<=z.x2 and u.pos.y>=z.y1 and u.pos.y<=z.y2 then return true end
 end
 -- 0.100.251: or a chain a sentence still names, though nobody is on it this moment (a prisoner taken off it).
 for _,b in ipairs(z.contained_buildings) do
  for _,pu in ipairs(df.global.plotinfo.punishments) do if pu.chain==b.id then return true end end
 end
 -- and never while a prisoner waits for a chain and the new jail has none free yet
 for _,pu in ipairs(df.global.plotinfo.punishments) do if pu.prison_counter>0 and pu.chain<0 then return true end end
 return false
end
out.retired=0
local keep={}
for _,id in ipairs(p.keep_zones or {}) do keep[id]=true end  -- 0.100.279: zones of rooms the plans still hold
for i=#df.global.world.buildings.other.ACTIVITY_ZONE-1,0,-1 do
 local z=df.global.world.buildings.other.ACTIVITY_ZONE[i]
 if df.civzone_type[z.type]=='Dungeon' then
  if p.retire_z and z.z~=p.retire_z and not keep[z.id] and not held_in(z) and p.act then
   -- The old jail: its chains taken down (the chain goes back to the stores) and its zone removed.
   for j=#z.contained_buildings-1,0,-1 do
    local b=z.contained_buildings[j]
    if df.building_type[b:getType()]=='Chain' then pcall(dfhack.buildings.deconstruct,b) end
   end
   if pcall(dfhack.buildings.deconstruct,z) then out.retired=out.retired+1 end
  else
   table.insert(out.dungeons,{z=z.z,x=z.x1,y=z.y1,restraints=#z.contained_buildings})
  end
 end
end
-- The officers of justice.
local function fit(u)
 local care=false
 pcall(function() for k,v in pairs(u.health.flags) do if v and tostring(k):find('^rq_') then care=true end end end)
 local j=u.job.current_job
 return not care and not (j and j.job_type==df.job_type.Rest)
end
out.officers={}
for _,role in ipairs({'SHERIFF','CAPTAIN_OF_THE_GUARD','HAMMERER'}) do
 for _,u in ipairs(dfhack.units.getUnitsByNobleRole(role) or {}) do
  table.insert(out.officers,{role=role,name=dfhack.df2utf(dfhack.units.getReadableName(u)),fit=fit(u),wounds=#u.body.wounds,social=social_of(u)})
 end
end
-- Whether the hammerer's office exists in the fort's government and stands empty.
out.hammerer_office=false;out.hammerer_free=false
pcall(function()
 local fe=df.global.plotinfo.main.fortress_entity
 local id
 for _,pos in ipairs(fe.positions.own) do if pos.code=='HAMMERER' then id=pos.id;out.hammerer_office=true end end
 for _,a in ipairs(fe.positions.assignments) do if a.position_id==id and a.histfig<0 then out.hammerer_free=true end end
end)
out.suspects={}
pcall(function() out.suspects=suspects() end)
-- The interrogation reports (what the Intelligence tab shows), after `p.reports_from`.
out.reports={}
pcall(function()
 -- The game's own store (0.100.11): world.status.interrogation_reports. The justice screen's
 -- list is only a copy, filled while the screen is open (it showed 2 when there were 12).
 local list=df.global.world.status.interrogation_reports
 out.report_count=#list
 for i=(tonumber(p.reports_from) or 0),#list-1 do
  local r=list[i]
  local det={} for _,d in ipairs(r.details) do table.insert(det,dfhack.df2utf(d.value)) end
  local crimes={} for _,c in ipairs(r.confessed_target_crime_id) do table.insert(crimes,c) end
  table.insert(out.reports,{index=i,title=dfhack.df2utf(r.title),officer=dfhack.df2utf(r.officer_name),year=r.year,tick=r.tick,
   details=det,confessed_crimes=crimes,identities=#r.confessed_identity_id,agreements=#r.revealed_agreement_id,events=#r.revealed_event_id})
 end
end)
-- Cases (0.100.12): crimes awaiting trial that a witness or a confession names someone for.
-- These are the justice screen's own witness reports (in-game evidence), never crime.criminal.
out.trial_cases={}
pcall(function()
 local site=df.global.plotinfo.site_id
 local function who(id)
  local u=df.unit.find(id)
  if not u then return {id=id} end
  return {id=id,name=dfhack.df2utf(dfhack.units.getReadableName(u)),citizen=dfhack.units.isCitizen(u),
          dead=dfhack.units.isDead(u),here=dfhack.units.isActive(u)}
 end
 for _,c in ipairs(df.global.world.crimes.all) do
  if c.site==site and c.flags.needs_trial and not c.flags.sentenced and #c.witnesses>0 then
   local case={id=c.id,crime=df.crime_type[c.mode] or tostring(c.mode),year=c.event_year,agreement=c.agreement_id,named={}}
   for _,w in ipairs(c.witnesses) do
    if w.accused_id>=0 then
     local a=who(w.accused_id);a.by=(w.witness_id==w.accused_id) and 'confession' or (who(w.witness_id).name or 'a witness')
     table.insert(case.named,a)
    end
   end
   if #case.named>0 then table.insert(out.trial_cases,case) end
  end
 end
end)
-- Agents named in confessions (0.100.13): 'Udib Gateflashes' is the unit whose first name is Udib
-- and whose nickname (the translated surname) is Gateflashes; living, on the map, of the fort.
out.agents={}
pcall(function()
 if not p.agents or #p.agents==0 then return end
 local want={}
 for _,n in ipairs(p.agents) do local f,l=n:match('^(%S+) (%S+)$') if f then want[f..'|'..l]=n end end
 for _,u in ipairs(df.global.world.units.active) do
  if dfhack.units.isCitizen(u) and not dfhack.units.isDead(u) then
   local nm=dfhack.df2utf(dfhack.units.getReadableName(u))
   local first=nm:match('^(%S+)') local nick=nm:match('"([^"]+)"')
   local n=first and nick and want[first..'|'..nick]
   if n then table.insert(out.agents,{id=u.id,name=nm,as=n}) end
  end
 end
end)
print('JUSTICE_RESULT:'..json.encode(out))
