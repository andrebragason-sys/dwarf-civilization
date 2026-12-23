-- Defence by fixed rules, through DFHack data: no menus, no pause.
-- `p`: save, site, act (false = look only), size (members a squad), squads (how many).
--   1. A militia commander is appointed and leads the first squad; captains lead the rest.
--   2. The squad is filled to `size` from adults who hold no office and are
--      not miners; the best fighters first, the least skilled workers next.
--   3. When hostile creatures are seen on the map (invaders, great beasts, the
--      undead), the squad gets an order to kill them; when they are gone or
--      dead the order is withdrawn.
-- Fair play: only creatures the dwarves can see count (not hidden, on a
-- revealed tile). Rules after df-ai: never draft the manager, bookkeeper or
-- broker; cancel kill orders once the target has left.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local WEAPON_SKILLS={df.job_skill.AXE,df.job_skill.SWORD,df.job_skill.MACE,df.job_skill.HAMMER,df.job_skill.SPEAR,
 df.job_skill.CROSSBOW,df.job_skill.DAGGER,df.job_skill.PIKE,df.job_skill.WHIP,df.job_skill.BOW,df.job_skill.MELEE_COMBAT}
local out={threats={},added={}}
local function emit() -- Every squad has a name (0.100.29; the owner, 2026-12-09 18:05: "also make sure we are naming
-- the squads"). Squads made by the harness had none (the game names one only when the player
-- does it in the squad screen); each is given a name in the fort's own tongue from the words of
-- war, as the game names its companies. A name once given is kept.
out.named={}
if p.act then pcall(function()
 local fe=df.global.plotinfo.main.fortress_entity
 local wt=df.global.world.raws.language.word_table
 local WAR=df.language_name_category.War
 for _,sid in ipairs(fe.squads) do
  local s=df.squad.find(sid)
  if s and not s.name.has_name then
   local ok=pcall(dfhack.translation.generateName,s.name,fe.name.language,df.language_name_type.Squad,wt[0][WAR],wt[1][WAR])
   if ok and s.name.has_name then table.insert(out.named,{id=s.id,name=dfhack.df2utf(dfhack.translation.translateName(s.name,true)),
    native=dfhack.df2utf(dfhack.translation.translateName(s.name,false))}) end
  end
 end
end) end
print('DEFENCE_RESULT:'..json.encode(out)) end
local ent=df.historical_entity.find(df.global.plotinfo.group_id)
if not ent then out.status='no_government' emit() return end
local function name(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end  -- In UTF-8 (0.96.3): names with accents came out garbled.

-- Who holds an office, and who is already in a squad.
local positions={}
for _,pos in ipairs(ent.positions.own) do positions[pos.id]=pos end
local officers,commander_assignment,commander_index={},nil,nil
for idx,a in ipairs(ent.positions.assignments) do
 local pos=positions[a.position_id]
 if pos then
  if pos.code=='MILITIA_COMMANDER' then commander_assignment,commander_index=a,idx
  elseif a.histfig>=0 then officers[a.histfig]=pos.code end
 end
end
if not commander_assignment then out.status='no_commander_office' emit() return end

local FIGHT={'MELEE_COMBAT','AXE','SWORD','MACE','HAMMER','SPEAR','DODGING','SHIELD','ARMOR','WRESTLING','MILITARY_TACTICS'}
local function fighting(u)
 local n=0
 for _,s in ipairs(FIGHT) do n=n+dfhack.units.getNominalSkill(u,df.job_skill[s],true) end
 return n
end
local function working(u)
 local n=0
 if u.status.current_soul then for _,s in ipairs(u.status.current_soul.skills) do n=n+s.rating end end
 return n
end
-- 0.100.411: the kitchen's chosen cook is not called to arms.
local cook_of={} for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_KITCHEN) do for _,id in ipairs(w.profile.permitted_workers) do cook_of[id]=true end end
local candidates={}
local citizens=dfhack.units.getCitizens(true,true)
-- The miners the digging needs (the best diggers, p.keep_miners of them) stay out of the squads;
-- the rest may be taken last, keeping their picks and their digging when off duty (0.100.23:
-- after the losses of 264, 31 of 59 dwarves were miners and no one else was left to recruit).
local keep_miner={}
do
 local ms={}
 for _,u in ipairs(citizens) do if u.status.labors.MINE and u.military.squad_id<0 then table.insert(ms,u) end end
 table.sort(ms,function(a,b) return dfhack.units.getEffectiveSkill(a,df.job_skill.MINING)>dfhack.units.getEffectiveSkill(b,df.job_skill.MINING) end)
 for k=1,math.min(#ms,tonumber(p.keep_miners) or #ms) do keep_miner[ms[k].id]=true end
end
-- 0.100.120: brewers stay out only while brewing is a few dwarves' job. At Brassvessels every adult had the brewer labor
-- (119 of 119), so no one could be recruited, no commander was named and the fort of 142 had no squad at all.
local brewers,adults=0,0
for _,u in ipairs(citizens) do if dfhack.units.isAdult(u) then adults=adults+1;if u.status.labors.BREWER then brewers=brewers+1 end end end
local spare_brewers=brewers*3<=adults
for _,u in ipairs(citizens) do
 if dfhack.units.isAdult(u) and u.hist_figure_id>=0 and not officers[u.hist_figure_id]
   and not cook_of[u.id] and not keep_miner[u.id] and not (spare_brewers and u.status.labors.BREWER) and u.military.squad_id<0
   -- Not a miserable dwarf (stress 90000 and over); the unhappy (50000) only after the calm.
   and not (u.status.current_soul and u.status.current_soul.personality.stress>=90000) then
  local f=fighting(u)
  local uneasy=(u.status.current_soul and u.status.current_soul.personality.stress>=50000) and true or false
  table.insert(candidates,{u=u,fight=f,work=working(u)-f,uneasy=uneasy,miner=u.status.labors.MINE and true or false})
 end
end
-- Calm dwarves first (the wiki's advice); the unhappy, never the miserable, only when no calm
-- one is left (0.100.23; the owner: "We must maintain squad member count").
table.sort(candidates,function(a,b)
 if a.miner~=b.miner then return not a.miner end
 if a.uneasy~=b.uneasy then return not a.uneasy end
 if a.fight~=b.fight then return a.fight>b.fight end return a.work<b.work end)

-- 1. The commander.
local commander
if commander_assignment.histfig>=0 then
 for _,u in ipairs(citizens) do if u.hist_figure_id==commander_assignment.histfig then commander=u end end
 if not commander then
  -- Dead or gone: the office is vacated so someone else can lead.
  if p.act then
   local old=df.historical_figure.find(commander_assignment.histfig)
   if old then for k,v in ipairs(old.entity_links) do
    if df.histfig_entity_link_positionst:is_instance(v) and v.assignment_id==commander_assignment.id and v.entity_id==ent.id then
     old.entity_links:erase(k) break end end end
   commander_assignment.histfig=-1
  end
 end
end
if not commander and p.act and #candidates>0 then
 local pick=table.remove(candidates,1).u
 local fig=df.historical_figure.find(pick.hist_figure_id)
 commander_assignment.histfig=fig.id
 fig.entity_links:insert('#',{new=df.histfig_entity_link_positionst,entity_id=ent.id,link_strength=100,
  assignment_id=commander_assignment.id,assignment_vector_idx=commander_index,start_year=df.global.cur_year})
 commander=pick
 out.appointed=name(pick)
end
out.commander=commander and name(commander) or nil

-- 2. The squads: the commander's first, then one more under a captain for every
-- `p.squads` asked (a full squad of ten for every thirty-three dwarves, up to six).
-- Volunteers' squads (0.95.0) are named apart and kept out of the fighting squads.
local VOL='Volunteers'
local function vol(s) local ok,a=pcall(function() return s.alias end) return ok and a==VOL end
-- Danger in plain sight (0.99.4): no squad is stood down while a foe is on the map to see.
local danger_in_sight=false
pcall(function()
 for _,u in ipairs(df.global.world.units.active) do
  if dfhack.units.isActive(u) and dfhack.units.isAlive(u) and not dfhack.units.isHidden(u)
   and not u.flags1.caged and not dfhack.units.isFortControlled(u)
   and (dfhack.units.isInvader(u) or dfhack.units.isGreatDanger(u) or dfhack.units.isUndead(u)) then
   local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
   if f and not f.hidden then danger_in_sight=true;break end
  end
 end
end)
-- Sparring wounds of the last week (0.99.6): wounds on citizens dealt by citizens.
pcall(function()
 local n=0
 for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
  for _,w in ipairs(u.body.wounds) do
   if w.age<8400 then
    local a=df.unit.find(w.attacker_unit_id)
    if a and dfhack.units.isCitizen(a) then n=n+1 end
   end
  end
 end
 out.spar_week=n
end)
-- A stranger fighting the fort (0.99.11): in 263 a visiting goblin bard and seventeen
-- with it fought 177 dwarves, children among them, while every squad rested for the
-- hospital. A visitor (not an animal) in a fight with citizens counts as a foe in sight.
pcall(function()
 if danger_in_sight then return end
 for _,a in ipairs(df.global.world.activities.all) do
  for _,e in ipairs(a.events) do
   if df.activity_event_type[e:getType()]=='Conflict' and #e.sides>=2 then
    local strangers,dwarves=false,false
    for _,s in ipairs(e.sides) do
     for _,id in ipairs(s.unit_ids) do
      local u=df.unit.find(id)
      if u and dfhack.units.isAlive(u) then
       if dfhack.units.isCitizen(u) then dwarves=true
       elseif not dfhack.units.isAnimal(u) and not dfhack.units.isFortControlled(u) and not dfhack.units.isHidden(u) then strangers=true end
      end
     end
    end
    if strangers and dwarves then danger_in_sight=true;out.stranger_fight=true;return end
   end
  end
 end
end)
local squads,vsquads={},{}
-- The fortress guard (0.100.7) is the captain of the guard's, kept by fortress_justice: not a fighting squad.
local function guard(s) local ok,a=pcall(function() return s.alias end) return ok and a=='Fortress guard' end
for _,id in ipairs(ent.squads) do local s=df.squad.find(id)
 if s and not guard(s) then table.insert(vol(s) and vsquads or squads,s) end end
-- 2z. The army grows and shrinks with the fort (0.100.61; owner, 2026-12-10 14:42: "Make sure the
-- amount of dwarves doing different work is automatically adjusted by the size of the fort,
-- soldiers included"). The fort had shrunk from 162 to 62 and kept the squads of its best days:
-- nine squads, 56 soldiers, three civilians who could smooth a wall. Squads beyond what the fort's
-- size asks (`p.squads` fighting squads, `p.volunteers` volunteers' squads) are stood down, one a
-- pass and never while a foe is in sight: the commander's squad and the fullest are kept, the
-- others' members go back to their trades (their labours unchanged), and a squad stood down is
-- neither filled, armed nor given orders again.
out.stood_down={}
do
 local function members_of(s) local c=0 for _,pos in ipairs(s.positions) do if pos.occupant>=0 then c=c+1 end end return c end
 local function release(s)
  local names={}
  for _,pos in ipairs(s.positions) do
   local hf=pos.occupant>=0 and df.historical_figure.find(pos.occupant)
   local u=hf and df.unit.find(hf.unit_id)
   if u and not (commander and u.id==commander.id) then
    pcall(dfhack.military.removeFromSquad,u.id)
    if u.military.squad_id>=0 then pos.occupant=-1;u.military.squad_id=-1;u.military.squad_position=-1 end
    if #names<12 then table.insert(names,dfhack.df2utf(dfhack.units.getReadableName(u))) end
   end
  end
  -- Any order of theirs goes with them (the Moot's sentences are given again to squads kept).
  for i=#s.orders-1,0,-1 do local o=s.orders[i];s.orders:erase(i);pcall(function() o:delete() end) end
  return names
 end
 local function trim(list,keep,fixed_first)
  local kept,rest={}, {}
  for i,s in ipairs(list) do
   if fixed_first and i==1 then table.insert(kept,s) else table.insert(rest,s) end
  end
  table.sort(rest,function(a,b) return members_of(a)>members_of(b) end)
  local surplus={}
  for _,s in ipairs(rest) do
   if #kept<keep then table.insert(kept,s) elseif members_of(s)>0 then table.insert(surplus,s) end
  end
  return kept,surplus
 end
 local keep_f=math.max(1,tonumber(p.squads) or 1)   -- 0.100.254: no ceiling (was six fighting, four volunteers')
 local keep_v=math.max(0,tonumber(p.volunteers) or 0)
 local kf,sf=trim(squads,keep_f,true)
 local kv,sv=trim(vsquads,keep_v,false)
 out.surplus_squads=#sf+#sv
 local calm=not danger_in_sight and p.stance~='fight'
 if p.act and calm then
  local s=sv[1] or sf[1]  -- Volunteers first: they were never the fort's defence.
  if s then
   local names=release(s)
   table.insert(out.stood_down,{squad=s.id,volunteers=vol(s),members=names})
  end
 end
 squads,vsquads=kf,kv
end
if #squads==0 and commander and p.act then
 local ok,made=pcall(dfhack.military.makeSquad,commander_assignment.id)
 if ok and made then table.insert(squads,made);out.squad_made=true else out.squad_error=tostring(made) end
end
-- A captain for each further squad: a new captain's office when none is free.
local captain_pos,captain_index
for i,pos in ipairs(ent.positions.own) do if pos.code=='MILITIA_CAPTAIN' then captain_pos,captain_index=pos,i end end
local function appoint(a,idx,u)
 local fig=df.historical_figure.find(u.hist_figure_id)
 a.histfig=fig.id
 fig.entity_links:insert('#',{new=df.histfig_entity_link_positionst,entity_id=ent.id,link_strength=100,
  assignment_id=a.id,assignment_vector_idx=idx,start_year=df.global.cur_year})
end
-- A new squad under a captain's office left empty (a new office when none is free).
local function make_squad()
 local a,idx
 for i,x in ipairs(ent.positions.assignments) do
  if x.position_id==captain_pos.id and x.squad_id<0 and x.histfig<0 then a,idx=x,i end
 end
 if not a then
  a=df.entity_position_assignment:new()
  a.id=ent.positions.next_assignment_id;ent.positions.next_assignment_id=a.id+1
  a.histfig=-1;a.histfig2=-1;a.position_id=captain_pos.id;a.position_vector_idx=captain_index;a.squad_id=-1
  pcall(function() a.flags:assign(commander_assignment.flags) end)
  ent.positions.assignments:insert('#',a);idx=#ent.positions.assignments-1
 end
 return pcall(dfhack.military.makeSquad,a.id)
end
while p.act and commander and captain_pos and #squads>0 and #squads<(tonumber(p.squads) or 1) do
 local ok,made=make_squad()
 if not (ok and made) then out.squad_error=tostring(made) break end
 table.insert(squads,made);out.squads_made=(out.squads_made or 0)+1
end
-- No captains. In 259 eight dwarves appointed militia captain left the fort
-- within weeks, picked by the world to lead or police new settlements; only
-- one other dwarf left in that time. So the squads beyond the commander's run
-- without a captain (a squad works without its leader), and any captain still
-- in office is relieved of it and stays in the squad as a soldier.
if p.act then
 for i,a in ipairs(ent.positions.assignments) do
  if captain_pos and a.position_id==captain_pos.id and a.histfig>=0 then
   local fig=df.historical_figure.find(a.histfig)
   if fig then
    for k=#fig.entity_links-1,0,-1 do
     local v=fig.entity_links[k]
     if df.histfig_entity_link_positionst:is_instance(v) and v.assignment_id==a.id and v.entity_id==ent.id then
      fig.entity_links:erase(k)
     end
    end
    local u=df.unit.find(fig.unit_id)
    out.relieved=out.relieved or {};table.insert(out.relieved,u and name(u) or tostring(fig.id))
   end
   a.histfig=-1
  end
 end
end
out.squads={}
-- The reserve (0.96.0): a fighting squad short of members takes the volunteers
-- who have drilled first, the best fighters among them, before dwarves who never
-- held a weapon. Not one who is unhappy (stress 50000 and over), as for any recruit.
local function leave(u)
 local sq=df.squad.find(u.military.squad_id)
 pcall(dfhack.military.removeFromSquad,u.id)
 if u.military.squad_id>=0 and sq then  -- A leader's place, filled by hand, is emptied by hand.
  for _,pos in ipairs(sq.positions) do if pos.occupant==u.hist_figure_id then pos.occupant=-1 end end
  u.military.squad_id=-1;u.military.squad_position=-1
 end
 return u.military.squad_id<0
end
local function occupant(pos)
 local hf=pos.occupant>=0 and df.historical_figure.find(pos.occupant)
 return hf and df.unit.find(hf.unit_id) or nil
end
local reserve={}
for _,sq in ipairs(vsquads) do for _,pos in ipairs(sq.positions) do
 local u=occupant(pos)
 if u and dfhack.units.isCitizen(u) and dfhack.units.isAdult(u) and not officers[u.hist_figure_id]
   and not u.status.labors.MINE and not (spare_brewers and u.status.labors.BREWER)   -- 0.100.449: as in 0.100.120
   and not (u.status.current_soul and u.status.current_soul.personality.stress>=50000) then
  table.insert(reserve,{u=u,fight=fighting(u)})
 end
end end
table.sort(reserve,function(a,b) if a.fight~=b.fight then return a.fight>b.fight end return a.u.id<b.u.id end)
out.from_reserve={}
for n,squad in ipairs(squads) do
 local function count() local c=0 for _,pos in ipairs(squad.positions) do if pos.occupant>=0 then c=c+1 end end return c end
 -- Join a unit at the first free place from `from`; the API wants an explicit place.
 local function join(u,from)
  for i=from,#squad.positions-1 do
   if squad.positions[i].occupant<0 then
    local ok,done=pcall(dfhack.military.addToSquad,u.id,squad.id,i)
    return ok and done==true
   end
  end
  return false
 end
 local want=math.min(tonumber(p.size) or 0,#squad.positions)
 if p.act then
  -- The commander leads the first squad from its first place. The API refuses
  -- that place, so it is written the way the game records it.
  if n==1 and commander and commander.military.squad_id<0 and squad.positions[0].occupant<0 then
   squad.positions[0].occupant=commander.hist_figure_id
   commander.military.squad_id=squad.id;commander.military.squad_position=0
   table.insert(out.added,name(commander))
  end
  while count()<want and (#reserve>0 or #candidates>0) do
   local c
   if #reserve>0 then
    c=table.remove(reserve,1)
    if leave(c.u) then table.insert(out.from_reserve,name(c.u)) else c=nil end
   else
    c=table.remove(candidates,1)
   end
   if c and c.u~=commander then
    local ok=join(c.u,1)
    -- A squad without a captain: its first place is filled as the game records
    -- a leader's (the API refuses that place), so the squad is a full ten.
    if not ok and n>1 and squad.positions[0].occupant<0 and c.u.military.squad_id<0 then
     squad.positions[0].occupant=c.u.hist_figure_id
     c.u.military.squad_id=squad.id;c.u.military.squad_position=0
     ok=true
    end
    if ok then table.insert(out.added,name(c.u)) end
   end
  end
 end
 local rec={id=squad.id,name=dfhack.military.getSquadName(squad.id),members=count(),wanted=want}
 table.insert(out.squads,rec)
 out.squad=out.squad and {id=out.squad.id,name=out.squad.name,members=out.squad.members+rec.members,wanted=out.squad.wanted+want} or rec
end
local squad=squads[1]

-- 2b. Arms: each squad member with no uniform is told to carry a weapon of their
-- own choosing, a shield, body armour and a helm, of any material the fort
-- owns or later buys; the game hands out what there is.
for _,squad in ipairs(squads) do if p.act then
 local WEAR={{'weapon','WEAPON',true},{'shield','SHIELD'},{'body','ARMOR'},{'head','HELM'}}
 local issued=0
 for _,pos in ipairs(squad.positions) do
  if pos.occupant>=0 then
   local empty=true
   for _,w in ipairs(WEAR) do if #pos.equipment.uniform[w[1]]>0 then empty=false end end
   if empty then
    local ok=pcall(function()
     for _,w in ipairs(WEAR) do
      local spec=df.squad_uniform_spec:new()
      spec.item=-1;spec.item_type=df.item_type[w[2]];spec.item_subtype=-1;spec.material_class=-1
      spec.mattype=-1;spec.matindex=-1;spec.color=-1;spec.indiv_choice.whole=0
      if w[3] then spec.indiv_choice.melee=true end
      pos.equipment.uniform[w[1]]:insert('#',spec)
     end
     pos.equipment.flags.replace_clothing=false;pos.equipment.flags.exact_matches=false
    end)
    if ok then issued=issued+1 end
   end
  end
 end
 if issued>0 then
  pcall(function() for k in pairs(squad.ammo.update) do squad.ammo.update[k]=true end end)
  pcall(function() for k in pairs(df.global.plotinfo.equipment.update) do df.global.plotinfo.equipment.update[k]=true end end)
  for _,u in ipairs(citizens) do if u.military.squad_id==squad.id then pcall(function() u.uniform.pickup_flags.update=true end) end end
  out.uniforms_issued=(out.uniforms_issued or 0)+issued
 end
 local armed=0
 for _,pos in ipairs(squad.positions) do if pos.occupant>=0 and #pos.equipment.uniform.weapon>0 then armed=armed+1 end end
 out.armed=(out.armed or 0)+armed
end
end

-- 2c. Iron. Once the forge has made a full kit for every member, each is ordered
-- into exactly that: iron battle axe, shield, helm, mail shirt and breastplate,
-- greaves, gauntlets and high boots.
for _,squad in ipairs(squads) do if p.act and p.iron then
 local found=dfhack.matinfo.find('INORGANIC:IRON')
 local iron=found and found.index or -1
 local defs=df.global.world.raws.itemdefs
 local function sub(list,id) for i,d in ipairs(list) do if d.id==id then return i end end return -1 end
 local IRON_KIT={
  {'weapon','WEAPON',sub(defs.weapons,'ITEM_WEAPON_AXE_BATTLE')},{'shield','SHIELD',sub(defs.shields,'ITEM_SHIELD_SHIELD')},
  {'head','HELM',sub(defs.helms,'ITEM_HELM_HELM')},{'body','ARMOR',sub(defs.armor,'ITEM_ARMOR_MAIL_SHIRT')},
  {'body','ARMOR',sub(defs.armor,'ITEM_ARMOR_BREASTPLATE')},{'pants','PANTS',sub(defs.pants,'ITEM_PANTS_GREAVES')},
  {'gloves','GLOVES',sub(defs.gloves,'ITEM_GLOVES_GAUNTLETS')},{'shoes','SHOES',sub(defs.shoes,'ITEM_SHOES_BOOTS')}}
 local issued=0
 for _,pos in ipairs(squad.positions) do
  local archer=pos.equipment.nickname=='Overseer: archer'  -- 0.100.189: archers keep their crossbow, take the rest
  if pos.occupant>=0 and pos.equipment.nickname~='Overseer: full iron' and not (archer and pos.equipment.flags.exact_matches) then
   local ok=pcall(function()
    for _,cat in ipairs({'weapon','shield','head','body','pants','gloves','shoes'}) do
     if not (archer and cat=='weapon') then
     local v=pos.equipment.uniform[cat]
     for i=#v-1,0,-1 do local old=v[i];v:erase(i);old:delete() end
     end
    end
    for _,w in ipairs(IRON_KIT) do if not (archer and w[1]=='weapon') then
     local spec=df.squad_uniform_spec:new()
     -- 0.100.270: any metal of the kind ('metal' in the squad screen: melee weapon or armour metal), so bronze serves
     -- when iron runs out (Brassvessels: 0 iron bars, 23 bronze).
     spec.item=-1;spec.item_type=df.item_type[w[2]];spec.item_subtype=w[3]
     spec.material_class=(w[1]=='weapon') and df.entity_material_category.WeaponMelee or df.entity_material_category.Armor
     spec.mattype=-1;spec.matindex=-1;spec.color=-1;spec.indiv_choice.whole=0
     pos.equipment.uniform[w[1]]:insert('#',spec)
    end end
    pos.equipment.nickname=archer and 'Overseer: archer' or 'Overseer: full iron'
    pos.equipment.flags.replace_clothing=false;pos.equipment.flags.exact_matches=true
   end)
   if ok then issued=issued+1 end
  end
 end
 -- 0.100.270: uniforms ordered before in exact iron are widened to any metal of the kind, once.
 for _,pos in ipairs(squad.positions) do
  if pos.occupant>=0 and (pos.equipment.nickname=='Overseer: full iron' or pos.equipment.nickname=='Overseer: archer') then
   for _,cat in ipairs({'weapon','shield','head','body','pants','gloves','shoes'}) do
    for _,spec in ipairs(pos.equipment.uniform[cat]) do
     if spec.mattype==0 and spec.matindex==iron then
      spec.mattype=-1;spec.matindex=-1
      spec.material_class=(cat=='weapon') and df.entity_material_category.WeaponMelee or df.entity_material_category.Armor
      issued=issued+1;out.uniforms_widened=(out.uniforms_widened or 0)+1
     end
    end
   end
  end
 end
 -- 0.100.448: a piece is ordered in steel once there is one for every soldier, and in any metal again when there is not.
 do
  local s=dfhack.matinfo.find('INORGANIC:STEEL') local steel=s and s.index or -1
  -- 0.100.457: a piece the game has promised to a volunteer lies free in its bin, and is not free: seven of the axes counted were so.
  local promised={}
  for _,sq in ipairs(vsquads) do for _,pos in ipairs(sq.positions) do for _,id in ipairs(pos.equipment.assigned_items) do promised[id]=true end end end
  local men=0 for _,sq in ipairs(squads) do for _,pos in ipairs(sq.positions) do if pos.occupant>=0 then men=men+1 end end end
  for _,w in ipairs(IRON_KIT) do
   local n=0
   for _,it in ipairs(df.global.world.items.other[w[2]]) do
    if it:getSubtype()==w[3] and it.mat_type==0 and it.mat_index==steel and not (it.flags.forbid or it.flags.trader or it.flags.removed or it.flags.garbage_collect) then
     -- 0.100.451: not what a volunteer, a guard or a civilian holds
     local u=dfhack.items.getHolderUnit(it) local hs=u and u.military.squad_id>=0 and df.squad.find(u.military.squad_id)
     if (not u and not promised[it.id]) or (hs and not vol(hs) and not guard(hs)) then n=n+1 end
    end
   end
   -- 0.100.456: ordered with two to spare, and kept until there are fewer than the men: the last forged piece went to a volunteer
   -- and the whole order was turned round every few days.
   local each=(w[1]=='gloves' or w[1]=='shoes') and 2 or 1
   local ordered=false
   for _,sq in ipairs(squads) do for _,pos in ipairs(sq.positions) do for _,spec in ipairs(pos.equipment.uniform[w[1]]) do if spec.item_subtype==w[3] and spec.mattype==0 and spec.matindex==steel then ordered=true end end end end
   local enough=steel>=0 and men>0 and n>=(men+(ordered and 0 or 2))*each
   for _,pos in ipairs(squad.positions) do
    if pos.occupant>=0 and (pos.equipment.nickname=='Overseer: full iron' or pos.equipment.nickname=='Overseer: archer') then
     for _,spec in ipairs(pos.equipment.uniform[w[1]]) do
      if spec.item_type==df.item_type[w[2]] and spec.item_subtype==w[3] then
       if enough and spec.matindex~=steel then
        spec.mattype=0;spec.matindex=steel;spec.material_class=-1;issued=issued+1;out.steel_ordered=(out.steel_ordered or 0)+1
       elseif not enough and steel>=0 and spec.mattype==0 and spec.matindex==steel then
        spec.mattype=-1;spec.matindex=-1
        spec.material_class=(w[1]=='weapon') and df.entity_material_category.WeaponMelee or df.entity_material_category.Armor
        issued=issued+1;out.steel_withdrawn=(out.steel_withdrawn or 0)+1
       end
      end
     end
    end
   end
  end
 end
 if issued>0 then
  pcall(function() for k in pairs(squad.ammo.update) do squad.ammo.update[k]=true end end)
  pcall(function() for k in pairs(df.global.plotinfo.equipment.update) do df.global.plotinfo.equipment.update[k]=true end end)
  for _,u in ipairs(citizens) do if u.military.squad_id==squad.id then pcall(function() u.uniform.pickup_flags.update=true end) end end
  out.iron_issued=(out.iron_issued or 0)+issued
 end
end
end
for sn,squad in ipairs(squads) do do
 local n=0
 for _,pos in ipairs(squad.positions) do if pos.occupant>=0 and pos.equipment.nickname=='Overseer: full iron' then n=n+1 end end
 out.iron_ordered=(out.iron_ordered or 0)+n
 if p.count_kit then
 -- What the members actually wear, piece by piece (the order alone is not the
 -- kit: in 259 ten were ordered into iron and four wore all of it).
 local found=dfhack.matinfo.find('INORGANIC:IRON')
 local iron=found and found.index or -1
 local defs=df.global.world.raws.itemdefs
 local function sub(list,id) for i,d in ipairs(list) do if d.id==id then return i end end return -1 end
 local PIECES={{'iron_battle_axe','WEAPON',sub(defs.weapons,'ITEM_WEAPON_AXE_BATTLE')},
  {'iron_shield','SHIELD',sub(defs.shields,'ITEM_SHIELD_SHIELD')},{'iron_helm','HELM',sub(defs.helms,'ITEM_HELM_HELM')},
  {'iron_mail_shirt','ARMOR',sub(defs.armor,'ITEM_ARMOR_MAIL_SHIRT')},{'iron_breastplate','ARMOR',sub(defs.armor,'ITEM_ARMOR_BREASTPLATE')},
  {'iron_greaves','PANTS',sub(defs.pants,'ITEM_PANTS_GREAVES')},{'iron_gauntlets','GLOVES',sub(defs.gloves,'ITEM_GLOVES_GAUNTLETS')},
  {'iron_high_boots','SHOES',sub(defs.shoes,'ITEM_SHOES_BOOTS')}}
 -- 0.100.270: any metal piece counts (bronze when iron runs out), not iron alone
 local function is(it,piece) return it:getType()==df.item_type[piece[2]] and it:getSubtype()==piece[3] and it.mat_type==0 end
 local lacking,worn=out.kit_lacking or {}, 0
 for _,piece in ipairs(PIECES) do lacking[piece[1]]=lacking[piece[1]] or 0 end
 for _,u in ipairs(citizens) do
  if u.military.squad_id==squad.id then
   local all=true
   for _,piece in ipairs(PIECES) do
    local has=false
    for _,inv in ipairs(u.inventory) do if is(inv.item,piece) then has=true end end
    if not has then lacking[piece[1]]=lacking[piece[1]]+1;all=false end
   end
   if all then worn=worn+1 elseif p.act then pcall(function() u.uniform.pickup_flags.update=true end) end
  end
 end
 -- Pieces lying free (nobody holds them) can still be picked up; only the rest need forging.
 local free={}
 for _,piece in ipairs(PIECES) do
  local c=0
  for _,it in ipairs(df.global.world.items.other[piece[2]]) do
   if is(it,piece) and not dfhack.items.getHolderUnit(it) and not (it.flags.forbid or it.flags.trader or it.flags.removed or it.flags.garbage_collect) then c=c+1 end
  end
  free[piece[1]]=c
 end
 out.in_iron=(out.in_iron or 0)+worn
 -- Each squad's own count, so progress shows squad by squad (0.76.0).
 out.squad_iron=out.squad_iron or {};out.squad_iron[sn]=worn
 out.kit_lacking=lacking;out.kit_free=free
 end
end
end

-- 2d. Volunteers (0.95.0; the owner, 2026-12-08: "allow those who want to train
-- to train"). In 261 sixty-four dwarves longed for martial training and sixty-
-- three for a fight, while only the forty soldiers drilled. A dwarf whose need
-- for either is unmet, and who is no soldier, officer, miner or brewer, joins a
-- volunteers' squad: they drill and spar in the barracks on the staggered
-- routine and work at their trades between turns. A volunteers' squad is never
-- ordered to fight, never put in iron and never counted ready; its members keep
-- their own clothes off duty, with a weapon of their choosing to drill with.
out.volunteers={squads=#vsquads,members=0,wanting=0,joined={}}
local function longs(u)
 local soul=u.status.current_soul
 if not soul then return false end
 for _,n in ipairs(soul.personality.needs) do
  local k=df.need_type[n.id]
  if (k=='MartialTraining' or k=='Fight') and n.focus_level< -999 then return true end
 end
 return false
end
-- Miners and brewers take turns (0.96.0): the fort cannot spare them all, but a
-- few who long to train (`p.rota`, unit ids chosen a season at a time) may join;
-- those whose turn is over go back to their work. A miner drills without a
-- weapon of choice, so a pick is never swapped for an axe.
local rota={}
for _,id in ipairs(p.rota or {}) do rota[id]=true end
-- 0.100.449: a brewer is one of a few, as for the fighting squads (0.100.120). At Hallcages 110 of 116 dwarves held the brewer's
-- labour, so nobody could volunteer beyond the first twenty, while 39 civilians longed to drill.
local function trade(u) return u.status.labors.MINE or (spare_brewers and u.status.labors.BREWER) end
out.volunteers.trade_keen={}
out.volunteers.rotated_out={}
local keen={}
for _,u in ipairs(citizens) do
 if trade(u) and u.military.squad_id<0 and dfhack.units.isAdult(u) and u.hist_figure_id>=0 and not officers[u.hist_figure_id]
   and longs(u) and not (u.status.current_soul and u.status.current_soul.personality.stress>=90000) then
  if #out.volunteers.trade_keen<30 then table.insert(out.volunteers.trade_keen,u.id) end
 end
end
-- Nobody whose turn is over is sent back any more (0.100.23: soldiers are never dismissed).
if false and p.act and p.rota then
 for _,sq in ipairs(vsquads) do for _,pos in ipairs(sq.positions) do
  local u=occupant(pos)
  if u and trade(u) and not rota[u.id] and leave(u) then table.insert(out.volunteers.rotated_out,name(u)) end
 end end
end
for _,u in ipairs(citizens) do
 if dfhack.units.isAdult(u) and u.hist_figure_id>=0 and not officers[u.hist_figure_id] and u.military.squad_id<0
   and not cook_of[u.id] and (not trade(u) or rota[u.id]) and not (commander and u.id==commander.id) and longs(u)
   and dfhack.units.isSane(u) and u.mood<0   -- 0.100.453: a stonecutter gone raving mad was enlisted, and died the next month
   -- Not a patient, and not one who may diagnose (0.99.1: drill and sparring filled the
   -- hospital, and the diagnosers lay in it themselves).
   and not u.status.labors.DIAGNOSE and #u.body.wounds==0
   -- Not one so miserable (stress 90000 and over) that 3c would let them go again.
   and not (u.status.current_soul and u.status.current_soul.personality.stress>=90000) then
  table.insert(keen,u)
 end
end
out.volunteers.wanting=#keen
local function members(sq) local c=0 for _,pos in ipairs(sq.positions) do if pos.occupant>=0 then c=c+1 end end return c end
local function enlist(sq,u)
 for i=1,#sq.positions-1 do
  if sq.positions[i].occupant<0 then
   local ok,done=pcall(dfhack.military.addToSquad,u.id,sq.id,i)
   if ok and done==true then return true end
   break
  end
 end
 if sq.positions[0].occupant<0 and u.military.squad_id<0 then  -- The leader's place, as the game records it.
  sq.positions[0].occupant=u.hist_figure_id
  u.military.squad_id=sq.id;u.military.squad_position=0
  return true
 end
 return false
end
local most=math.max(0,tonumber(p.volunteers) or 0)
local k=1
-- 0.99.8: none join while the volunteers stand down (the hospital full); they join when it eases.
if p.stand_down and #keen>0 then out.volunteers.waiting_to_join=#keen end
if p.act and commander and captain_pos and #squads>0 and not p.stand_down then
 for _,sq in ipairs(vsquads) do
  while k<=#keen and members(sq)<#sq.positions do
   if enlist(sq,keen[k]) then table.insert(out.volunteers.joined,name(keen[k])) end
   k=k+1
  end
 end
 while k<=#keen and #vsquads<most do
  local ok,made=make_squad()
  if not (ok and made) then out.volunteers.error=tostring(made) break end
  pcall(function() made.alias=VOL end)
  table.insert(vsquads,made);out.volunteers.made=(out.volunteers.made or 0)+1
  while k<=#keen and members(made)<#made.positions do
   if enlist(made,keen[k]) then table.insert(out.volunteers.joined,name(keen[k])) end
   k=k+1
  end
 end
 -- A weapon of their own choosing to drill with; no armour.
 for _,sq in ipairs(vsquads) do
  local issued=0
  for _,pos in ipairs(sq.positions) do
   local holder=pos.occupant>=0 and occupant(pos)
   if pos.occupant>=0 and #pos.equipment.uniform.weapon==0 and not (holder and holder.status.labors.MINE) then
    local ok=pcall(function()
     local spec=df.squad_uniform_spec:new()
     spec.item=-1;spec.item_type=df.item_type.WEAPON;spec.item_subtype=-1;spec.material_class=-1
     spec.mattype=-1;spec.matindex=-1;spec.color=-1;spec.indiv_choice.whole=0;spec.indiv_choice.melee=true
     pos.equipment.uniform.weapon:insert('#',spec)
     pos.equipment.flags.replace_clothing=false;pos.equipment.flags.exact_matches=false
    end)
    if ok then issued=issued+1 end
   end
  end
  if issued>0 then
   pcall(function() for kk in pairs(df.global.plotinfo.equipment.update) do df.global.plotinfo.equipment.update[kk]=true end end)
   for _,u in ipairs(citizens) do if u.military.squad_id==sq.id then pcall(function() u.uniform.pickup_flags.update=true end) end end
  end
 end
end
-- 0.100.449: armour for the volunteers from what the soldiers leave: once there are ten spare pieces of a kind beyond one for every
-- volunteer, they are told to wear it at drill, so sparring wounds fewer of them. Never forged for them, never taken back.
if p.act and #vsquads>0 and #squads>0 and p.iron then
 local d=df.global.world.raws.itemdefs
 local function sub(list,id) for i,x in ipairs(list) do if x.id==id then return i end end return -1 end
 local SPARE={{'shield','SHIELD',sub(d.shields,'ITEM_SHIELD_SHIELD'),1},{'head','HELM',sub(d.helms,'ITEM_HELM_HELM'),1},
  {'body','ARMOR',sub(d.armor,'ITEM_ARMOR_MAIL_SHIRT'),1},{'body','ARMOR',sub(d.armor,'ITEM_ARMOR_BREASTPLATE'),1},
  {'pants','PANTS',sub(d.pants,'ITEM_PANTS_GREAVES'),1},{'gloves','GLOVES',sub(d.gloves,'ITEM_GLOVES_GAUNTLETS'),2},
  {'shoes','SHOES',sub(d.shoes,'ITEM_SHOES_BOOTS'),2}}
 local found=dfhack.matinfo.find('INORGANIC:IRON') local IRONIX=found and found.index or -2
 -- 0.100.456: volunteers drill with iron, the soldiers fight with steel: with "any weapon" they took each new steel axe as it was forged.
 do
  local iron,n=0,0
  for _,it in ipairs(df.global.world.items.other.WEAPON) do
   if it.mat_type==0 and it.mat_index==IRONIX and it.subtype.id~='ITEM_WEAPON_PICK' and not (it.flags.forbid or it.flags.trader or it.flags.removed or it.flags.garbage_collect) then
    local u=dfhack.items.getHolderUnit(it) local hs=u and u.military.squad_id>=0 and df.squad.find(u.military.squad_id)
    if not u or (hs and vol(hs)) then iron=iron+1 end
   end
  end
  -- All of them (0.100.457): the soldiers come first, and a volunteer wrestles until the forge has made his axe (iron_short).
  local open,done={},0
  for _,sq in ipairs(vsquads) do for _,pos in ipairs(sq.positions) do
   local spec=pos.occupant>=0 and #pos.equipment.uniform.weapon>0 and pos.equipment.uniform.weapon[0]
   if spec then
    n=n+1
    if spec.mattype==0 and spec.matindex==IRONIX then done=done+1
    elseif spec.mattype==-1 then
     local u=occupant(pos) local fine=0
     for _,inv in ipairs(u and u.inventory or {}) do if inv.item:getType()==df.item_type.WEAPON and inv.item.mat_type==0 and inv.item.mat_index~=IRONIX then fine=1 end end
     table.insert(open,{spec=spec,fine=fine,id=pos.occupant})
    end
   end
  end end
  out.volunteers.iron_short=math.max(0,n-iron)
  table.sort(open,function(a,b) if a.fine~=b.fine then return a.fine>b.fine end return a.id<b.id end)
  if #open>0 and IRONIX>=0 then
   local changed=false
   for i=1,#open do local spec=open[i].spec
    spec.mattype=0;spec.matindex=IRONIX;changed=true;out.volunteers.iron_weapons=(out.volunteers.iron_weapons or 0)+1
   end
   if changed then
    pcall(function() for kk in pairs(df.global.plotinfo.equipment.update) do df.global.plotinfo.equipment.update[kk]=true end end)
    for _,sq in ipairs(vsquads) do for _,u in ipairs(citizens) do if u.military.squad_id==sq.id then pcall(function() u.uniform.pickup_flags.update=true end) end end end
   end
  end
 end
 for _,w in ipairs(SPARE) do
  local free=0
  for _,it in ipairs(df.global.world.items.other[w[2]]) do
   if it:getSubtype()==w[3] and it.mat_type==0 and it.mat_index==IRONIX and not dfhack.items.getHolderUnit(it) and not (it.flags.forbid or it.flags.trader or it.flags.removed or it.flags.garbage_collect) then free=free+1 end
  end
  local lacking={}
  for _,sq in ipairs(vsquads) do for _,pos in ipairs(sq.positions) do
   if pos.occupant>=0 then
    local has=false for _,spec in ipairs(pos.equipment.uniform[w[1]]) do if spec.item_subtype==w[3] then has=true end end
    if not has then table.insert(lacking,pos)
    else   -- told, but not picked up yet: one of the free pieces is spoken for
     local u=occupant(pos) local holds=false
     for _,inv in ipairs(u and u.inventory or {}) do if inv.item:getType()==df.item_type[w[2]] and inv.item:getSubtype()==w[3] then holds=true end end
     if not holds then free=free-w[4] end
    end
   end
  end end
  -- 0.100.456: as many as there are pieces for, ten kept back for the soldiers; not all forty or none.
  local can=math.min(#lacking,math.floor((free-10)/w[4]))
  if can>0 and w[3]>=0 then
   for i=1,can do local pos=lacking[i]
    local spec=df.squad_uniform_spec:new()
    spec.item=-1;spec.item_type=df.item_type[w[2]];spec.item_subtype=w[3];spec.material_class=-1
    spec.mattype=0;spec.matindex=IRONIX;spec.color=-1;spec.indiv_choice.whole=0
    pos.equipment.uniform[w[1]]:insert('#',spec)
   end
   out.volunteers.clad=out.volunteers.clad or {};table.insert(out.volunteers.clad,w[2]..' '..can)
   pcall(function() for kk in pairs(df.global.plotinfo.equipment.update) do df.global.plotinfo.equipment.update[kk]=true end end)
   for _,sq in ipairs(vsquads) do for _,u in ipairs(citizens) do if u.military.squad_id==sq.id then pcall(function() u.uniform.pickup_flags.update=true end) end end end
  end
 end
end
for _,sq in ipairs(vsquads) do out.volunteers.members=out.volunteers.members+members(sq) end
out.volunteers.squads=#vsquads

-- 3. Threats the dwarves can see.
local function seen(u)
 if dfhack.units.isHidden(u) then return false end
 local pos=u.pos
 local f=dfhack.maps.getTileFlags(pos.x,pos.y,pos.z)
 return f and not f.hidden
end
local targets={}
local dusty={}  -- 0.100.198
local near_gate,inside=false,false
-- Inside the fort means under the roof of the hold, not below the gate's level
-- (0.88.0): the land around Phantomstandard falls away, and thirty-seven elves on
-- the low ground in 261 counted as "inside", so the war council was never asked.
local function within(pos)
 local f=dfhack.maps.getTileFlags(pos.x,pos.y,pos.z)
 if f then return not f.outside end
 return p.gate and pos.z<p.gate.z
end
-- Shut out (0.78.0): a creature no dwarf can walk to (in the cavern behind the
-- locked hatch, say) is watched, not fought: in 260 a forgotten beast in the
-- cavern set the squads marching at a sealed stair. It is reported apart.
local home
for _,c in ipairs(citizens) do if not c.military.squad_id or c.military.squad_id<0 then home=c.pos break end end
home=home or (citizens[1] and citizens[1].pos)
out.shut_out={}
local function reachable(u)
 if not home then return true end
 local ok,walk=pcall(dfhack.maps.canWalkBetween,home,u.pos)
 if not ok or walk then return true end
 -- 0.100.293: a flyer hangs over open space, where nothing walks: it can be reached if the ground beside or below it
 -- can (Reb Soakedwaved, a flying forgotten beast, killed five at Brassvessels while counted out of reach).
 for dz=-1,0 do for dx=-1,1 do for dy=-1,1 do
  local q=xyz2pos(u.pos.x+dx,u.pos.y+dy,u.pos.z+dz)
  if dfhack.maps.isValidTilePos(q) and dfhack.maps.getWalkableGroup(q)>0 then
   local ok2,w2=pcall(dfhack.maps.canWalkBetween,home,q)
   if ok2 and w2 then return true end
  end
 end end end
 return false
end
for _,u in ipairs(df.global.world.units.active) do
 if dfhack.units.isActive(u) and dfhack.units.isAlive(u) and not dfhack.units.isCitizen(u)
   and not u.flags1.caged and seen(u) then
  local kind
  if dfhack.units.isGreatDanger(u) then kind='great beast'
   -- 0.100.198: a beast whose arrival warned of dust or gas ("Beware its deadly dust!") is never met in melee: One, a
   -- forgotten tick, killed 31 at Brassvessels when the axedwarves were sent at it and carried its dust back up.
   local cr=df.creature_raw.find(u.race)
   local desc=cr and cr.caste[u.caste] and dfhack.df2utf(cr.caste[u.caste].description or ''):lower() or ''
   -- 0.100.269: and "noxious secretions" (Alu Shipshadow, year 276: its boiling extract suffocated two and its
   -- infections killed five more, the baroness among them).
   local foul=false
   for _,w in ipairs({'dust','gas','vapor','vapour','smoke','secretion','noxious'}) do if desc:find(w,1,true) then foul=true end end
   if foul then
    dusty[u.id]=true;out.dusty=out.dusty or {};table.insert(out.dusty,name(u))
   end
  elseif dfhack.units.isInvader(u) then kind='invader'
  elseif dfhack.units.isUndead(u) then kind='undead'
  else
   -- A werebeast or other night creature, crazed for blood (one came in
   -- year 257, killed a dwarf, and the squad was never sent).
   local ok,danger=pcall(dfhack.units.isDanger,u)
   if ok and danger then kind='night creature' end
   -- 0.100.277: a wild predator in sight within fifteen tiles of a citizen out on cavern ground is met by the squads
   -- (year 277: Mestthos Baldgalley, a performer, was killed by a cave crocodile on level -31 while the cavern stood
   -- open for shut-out dwarves to come home).
   if not kind and u.civ_id<0 and not dfhack.units.isTame(u) then
    local cr=df.creature_raw.find(u.race)
    local cs=cr and cr.caste[u.caste]
    if cs and (cs.flags.LARGE_PREDATOR or (p.depths_open and cs.flags.SLOW_LEARNER)) then
     -- 0.100.459: with the depths open, troglodytes and their like too, and from twice as far.
     local far=p.depths_open and 30 or 15
     for _,c in ipairs(citizens) do
      local f=dfhack.maps.getTileFlags(c.pos.x,c.pos.y,c.pos.z)
      if f and f.feature_global and math.abs(c.pos.x-u.pos.x)<=far and math.abs(c.pos.y-u.pos.y)<=far
        and math.abs(c.pos.z-u.pos.z)<=2 then kind='predator near our dwarves' end
     end
    end
   end
  end
  if kind and not reachable(u) then
   if #out.shut_out<10 then table.insert(out.shut_out,{name=name(u),kind=kind}) end
   dusty[u.id]=nil  -- 0.100.218: a dust beast shut out (behind the locked cavern seal) sounds no alarm
   kind=nil
  end
  if kind then
   if p.gate then
    if within(u.pos) then inside=true end
    if math.abs(u.pos.x-p.gate.x)<=12 and math.abs(u.pos.y-p.gate.y)<=12 then near_gate=true end
   end
   table.insert(targets,u.id)
   if #out.threats<10 then table.insert(out.threats,{name=name(u),kind=kind}) end
  end
 end
end
-- A dwarf of ours gone berserk (0.100.191): the game announces it, and it attacks whoever is near. At Brassvessels
-- two moods failed in one night (Morul Aboderib, Logem Oddomum); a player sends the squads. Fought where it stands.
for _,c in ipairs(citizens) do
 if c.mood==df.mood_type.Berserk and dfhack.units.isAlive(c) and not c.flags1.caged and seen(c) and reachable(c) then
  table.insert(targets,c.id)
  if within(c.pos) then inside=true end
  if #out.threats<10 then table.insert(out.threats,{name=name(c),kind='berserk'}) end
 end
end
-- Whoever killed one of ours within the last week and still walks the halls:
-- a visitor turned on the dwarves, or something a necromancer raised (in 258 a
-- fight indoors killed seven and the squad was never sent, because none of the
-- killers was an invader or a beast). Never one of our own civilization (that
-- way lies a war of dwarf against dwarf), and never a death by drained blood:
-- the dwarves find that body, not the killer.
local wanted_ids={}
for _,id in ipairs(targets) do wanted_ids[id]=true end
pcall(function()
 local all=df.global.world.incidents.all
 local now=df.global.cur_year_tick
 for i=#all-1,math.max(0,#all-400),-1 do
  local inc=all[i]
  if inc.event_year~=df.global.cur_year or now-inc.event_time>8400 then break end
  if inc.type==df.incident_type.Death and inc.death_cause~=df.death_type.DRAIN_BLOOD and inc.criminal>=0 then
   local victim,killer=df.unit.find(inc.victim),df.unit.find(inc.criminal)
   if victim and killer and dfhack.units.isOwnCiv(victim) and not wanted_ids[killer.id]
     and dfhack.units.isActive(killer) and dfhack.units.isAlive(killer) and not dfhack.units.isCitizen(killer)
     and not dfhack.units.isOwnCiv(killer) and not killer.flags1.caged and seen(killer) then
    wanted_ids[killer.id]=true
    table.insert(targets,killer.id)
    if within(killer.pos) then inside=true end
    if #out.threats<10 then table.insert(out.threats,{name=name(killer),kind='killed one of ours'}) end
   end
  end
 end
end)
out.threat_count=#targets
-- 0.100.459: the depths stand open while enough full squads wear enough of their kit (WAR, lua/war.lua), and are shut otherwise.
do
 local roll=WAR.muster_roll(squads)
 local enough=WAR.ready(roll,p.war_kit or 75)
 local open=enough>=(p.war_squads or 4) or (p.depths_open and WAR.ready(roll,(p.war_kit or 75)-15)>=(p.war_squads or 4)) or false
 out.war={roll=roll,ready=enough,wanted=p.war_squads or 4}
 out.depths_open=open
 p.cavern_shut=not open
end
-- 0.100.198: the cavern's seals (locked hatches over stairs far below the gate) stay locked while any great beast is in
-- sight, beyond them (shut out) or announced in the last two game days (the pause watcher's record of "has come!").
-- The seal had been opened for the monster slayers and the web gatherers while One was already in the cavern.
do
 local seals={}
 local gz=p.gate and p.gate.z
 if gz then
  for _,b in ipairs(df.global.world.buildings.other.HATCH) do
   -- 0.100.398: on shallow ground the cavern lies close under the halls (Hallcages: ten levels), and the hatch over the mine's
   -- stair is higher than two levels above it: that one is known by its place.
   local mine=p.mine_seal and b.centerx==p.mine_seal.x and b.centery==p.mine_seal.y and b.z==p.mine_seal.z
   if mine or b.z<gz-10 then
    local tt=dfhack.maps.getTileType(b.centerx,b.centery,b.z)
    local sh=tt and df.tiletype_shape[df.tiletype.attrs[tt].shape] or ''
    -- Only a hatch with the cavern (revealed cavern tiles) one or two levels below, within five tiles: the fort's
    -- other hatches (aquifer and quarry stairs above the city) must never be locked by this.
    local near=mine or false
    if not near and sh:find('STAIR') then
     for dz=1,2 do for dx=-5,5 do for dy=-5,5 do
      if not near then
       local f=dfhack.maps.getTileFlags(b.centerx+dx,b.centery+dy,b.z-dz)
       if f and f.feature_global and not f.hidden then near=true end
      end
     end end end
    end
    if near then table.insert(seals,{x=b.centerx,y=b.centery,z=b.z}) end
   end
  end
  -- 0.100.249: the doors of the ways into the cavern too (the passage to its ground floor ends at a door on the
  -- cavern's own level). Brassvessels' cavern door stood unlocked while the forgotten beast Nitig Splatteredholes was in
  -- the cavern; it came up through it and struck down seven dwarves (year 275). A door with revealed cavern within
  -- seven tiles on its own level is a seal (not the city's doors above it).
  for _,b in ipairs(df.global.world.buildings.other.DOOR) do
   if b.z<gz-10 then
    local near=false
    for dz=0,0 do for dx=-7,7 do for dy=-7,7 do
     if not near then
      local f=dfhack.maps.getTileFlags(b.centerx+dx,b.centery+dy,b.z-dz)
      if f and f.feature_global and not f.hidden then near=true end
     end
    end end end
    if near then table.insert(seals,{x=b.centerx,y=b.centery,z=b.z,door=true}) end
   end
  end
 end
 rawset(_G,'claude_cavern_seals',seals)
 local beast=false
 for _,t in ipairs(out.threats or {}) do if t.kind=='great beast' then beast=true end end
 for _,t in ipairs(out.shut_out or {}) do if t.kind=='great beast' then beast=true end end
 local pw=rawget(_G,'claude_pause')
 local now=df.global.cur_year*403200+df.global.cur_year_tick
 for _,m in ipairs(pw and pw.megas or {}) do
  if (m.text or ''):lower():find('has come!',1,true) and now-((m.year or 0)*403200+(m.tick or 0))<2400 then beast=true;out.beast_announced=true end
 end
 out.cavern_seals=#seals
 -- 0.100.272: while a citizen is shut out on cavern ground and no great beast is about, the cavern's doors stay
 -- unlocked so they can walk home once fortress_trapped takes the wall down (year 277: a poet, a broker and her baby
 -- were shut in the cavern behind two walls and a locked door, the poet near starving). A wild creature near the door
 -- or inside still locks it (below).
 local shut_out=false
 for _,c in ipairs(citizens) do
  local f=dfhack.maps.getTileFlags(c.pos.x,c.pos.y,c.pos.z)
  if f and f.feature_global then shut_out=true end
 end
 local let_home=shut_out and not beast
 out.seals_open_for_home=let_home or nil
 -- 0.100.259: every cavern seal was locked at all times while the cavern was shut (four forgotten beasts came up in
 -- year 275-276). 0.100.285: the cavern is open again (the owner: fight what comes up, do not hide). The seals stand
 -- open for the squads; they are locked only while a beast of dust or gas is in sight (melee would carry it back up),
 -- or, if the cavern is ever shut again (p.cavern_shut), as before.
 local foul_seen=next(dusty)~=nil
 out.seals_locked_for_dust=foul_seen or nil
 if p.act then
  for _,sp in ipairs(seals) do
   local h=dfhack.buildings.findAtTile(sp.x,sp.y,sp.z)
   local lock=foul_seen or (p.cavern_shut and not (let_home and sp.door))
   if h and lock and not h.door_flags.forbidden then h.door_flags.forbidden=true;out.seals_locked=(out.seals_locked or 0)+1
   elseif h and not lock and h.door_flags.forbidden then h.door_flags.forbidden=false;out.seals_unlocked=(out.seals_unlocked or 0)+1 end
  end
 end
 -- 0.100.252: a cavern door is locked too while a wild creature (not tame, not of any civilization) is in sight
 -- within twelve tiles of it, or anywhere inside the fort. After Nitig Splatteredholes, a cave crocodile walked in
 -- through the same unlocked door at Brassvessels and drove the dwarves from their drinks on level -27.
 if p.act then
  local wild={}
  for _,u in ipairs(df.global.world.units.active) do
   if dfhack.units.isActive(u) and dfhack.units.isAlive(u) and not u.flags1.caged and seen(u) and u.civ_id<0
     and not dfhack.units.isTame(u) and not dfhack.units.isCitizen(u) then
    local ok,animal=pcall(dfhack.units.isAnimal,u)
    if ok and animal then table.insert(wild,u) end
   end
  end
  local inside_wild=false
  for _,u in ipairs(wild) do
   local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
   if f and not f.feature_global and not f.outside and (not p.gate or u.pos.z<p.gate.z) then inside_wild=true end
  end
  out.wild_inside=inside_wild or nil
  for _,sp in ipairs(seals) do
   if sp.door then
    -- 0.100.257: the cavern's doors stay locked at all times now (the passage is walled; fortress_delve.WAY is off).
    local near=(p.cavern_shut and not let_home) or inside_wild or foul_seen  -- 0.100.285
    for _,u in ipairs(wild) do
     if not near and math.abs(u.pos.x-sp.x)<=12 and math.abs(u.pos.y-sp.y)<=12 and math.abs(u.pos.z-sp.z)<=2 then near=true end
    end
    local h=near and dfhack.buildings.findAtTile(sp.x,sp.y,sp.z)
    if h and not h.door_flags.forbidden then h.door_flags.forbidden=true;out.seals_locked=(out.seals_locked or 0)+1 end
   end
  end
  -- 0.100.258: the wall behind each cavern door is kept. It stands on the far side of the door from the stair (the
  -- passage); if it is gone (taken down to let a shut-out dwarf home, fortress_trapped), it is built again as soon as no
  -- citizen stands on cavern ground. Brassvessels' wall at 93,35 on level -30 was taken down twice and stood open.
  local outside=false
  for _,c in ipairs(citizens) do
   local f=dfhack.maps.getTileFlags(c.pos.x,c.pos.y,c.pos.z)
   if f and f.feature_global then outside=true end
  end
  out.cavern_walls={}
  for _,sp in ipairs(seals) do
   if sp.door and p.cavern_shut then  -- 0.100.285: the wall behind the door is kept only while the cavern is shut
    for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
     local tt=dfhack.maps.getTileType(sp.x+d[1],sp.y+d[2],sp.z)
     local shape=tt and df.tiletype_shape[df.tiletype.attrs[tt].shape] or ''
     if shape:find('STAIR') then
      local wx,wy=sp.x-d[1],sp.y-d[2]
      local wt=dfhack.maps.getTileType(wx,wy,sp.z)
      local wshape=wt and df.tiletype_shape[df.tiletype.attrs[wt].shape] or ''
      local state=(wshape=='WALL' or wshape=='FORTIFICATION') and 'standing' or 'open'
      if state=='open' and dfhack.buildings.findAtTile(xyz2pos(wx,wy,sp.z)) then state='building' end
      if state=='open' and outside then state='waiting for the dwarves outside' end
      -- 0.100.275: a citizen just beyond the wall line, on fort-dug ground short of the cavern, is outside too (year
      -- 277: an elf dancer stood at 92,35 in the two-tile pocket before the cavern when the wall at 93,35 went back up).
      if state=='open' then
       for _,c in ipairs(citizens) do
        local cx,cy=c.pos.x,c.pos.y
        if c.pos.z==sp.z and ((d[1]~=0 and (wx-cx)*d[1]>=0 and math.abs(wx-cx)<=8 and math.abs(cy-wy)<=3)
           or (d[2]~=0 and (wy-cy)*d[2]>=0 and math.abs(wy-cy)<=8 and math.abs(cx-wx)<=3)) then
         state='waiting for the dwarves outside'
        end
       end
      end
      if state=='open' and p.act then
       local ok=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Construction,subtype=df.construction_type.Wall,
         pos=xyz2pos(wx,wy,sp.z),filters={{item_type=df.item_type.BLOCKS,vector_id=df.job_item_vector_id.BLOCKS,quantity=1}}})
       state=ok and 'ordered' or 'could not order'
      end
      table.insert(out.cavern_walls,{x=wx,y=wy,z=sp.z,state=state})
      break
     end
    end
   end
  end
 end
 out.beast_about=beast or nil
end

-- 3b. Outnumbered. Soldiers ready to fight (a weapon in hand and iron on the
-- body) against the enemies in sight. In 259 twenty-four goblins came; the
-- squads were mostly new recruits without armour, were sent out and died one a
-- day. Against enemies still outside, outnumbered squads stay in and the hatch
-- keeps the enemy out; inside the fort they always fight.
local ready=0
do
 local found=dfhack.matinfo.find('INORGANIC:IRON')
 local iron=found and found.index or -1
 for _,u in ipairs(citizens) do
  if u.military.squad_id>=0 then
   local weapon,armour=false,false
   for _,inv in ipairs(u.inventory) do
    local it=inv.item
    if it:getType()==df.item_type.WEAPON then weapon=true end
    if it:getType()==df.item_type.ARMOR and it.mat_type==0 then armour=true end  -- 0.100.270: metal armour, iron or bronze
   end
   if weapon and armour then ready=ready+1 end
  end
 end
end
out.ready=ready
out.outnumbered=#targets>0 and not inside and ready<#targets
-- The council's answer to this threat (0.75.0; the game is paused while it is
-- asked): hold inside behind the hatch, or go out and fight. Inside the fort
-- the squads always fight.
out.inside=inside
if #targets>0 and not inside then
 if p.stance=='hold_inside' then out.outnumbered=true
 elseif p.stance=='fight' then out.outnumbered=false end
end
out.stance=p.stance

-- 3c. A soldier who has become miserable (stress 90000 and over) is let go
-- from the squad in quiet times, two a check at most, so drill and danger do
-- not break him; the squad is filled again from calmer dwarves.
-- Never the fortress guard (0.100.22): it does not drill, and letting its captain go emptied
-- the captain's office, which was filled again the same hour, nine times over.
out.discharged={}
-- 0.100.23 (the owner, 2026-12-09 14:56: "Never dismiss soldiers from squads ... We must
-- maintain squad member count"): no soldier is let go any more; the rule stays off.
if false and p.act and #targets==0 then
 for _,u in ipairs(citizens) do
  local soul=u.status.current_soul
  if #out.discharged<2 and u.military.squad_id>=0 and soul and soul.personality.stress>=90000
    and not (commander and u.id==commander.id) and not guard(df.squad.find(u.military.squad_id)) then
   local sq=df.squad.find(u.military.squad_id)
   local ok=pcall(dfhack.military.removeFromSquad,u.id)
   if ok and u.military.squad_id>=0 and sq then
    -- The leader's place was filled by hand: empty it by hand.
    for _,pos in ipairs(sq.positions) do if pos.occupant==u.hist_figure_id then pos.occupant=-1 end end
    u.military.squad_id=-1;u.military.squad_position=-1
   end
   if u.military.squad_id<0 then table.insert(out.discharged,name(u)) end
  end
 end
end

-- 3c. Away from the dust (0.100.291; owner 2026-12-20: "implement the rest based on your best guess", after the open
-- question of keeping the Refuge alarm from routing dwarves past a beast of dust or gas). While such a beast is in
-- sight, the civilian alert sends everyone to "Away": the Refuge less every tile within twenty tiles (and four levels)
-- of it, redrawn when the beast moves. A dwarf near the beast then makes for the far side of the Refuge, not for the
-- nearest room past it. When the beast is gone the alert points at the Refuge again.
do
 local alerts=df.global.plotinfo.alerts.list local civ=#alerts>1 and alerts[1] or nil   -- 0.100.386: a new fort has no civilian alert yet, and the whole defence pass failed on it
 local function named(n) for _,b in ipairs(df.global.plotinfo.burrows.list) do if b.name==n then return b end end end
 local refuge=named('Refuge')
 local foul={}
 for id in pairs(dusty) do local u=df.unit.find(id) if u and dfhack.units.isAlive(u) then foul[#foul+1]={x=u.pos.x,y=u.pos.y,z=u.pos.z} end end
 if p.act and civ and refuge and #foul>0 then
  local away=named('Away')
  if not away then
   local blocks=dfhack.burrows.listBlocks(refuge)
   local b=blocks and blocks[1]
   if b then
    local qf=reqscript('quickfort')
    pcall(qf.apply_blueprint,{mode='burrow',data='a{name="Away" create=true}(1x1)',pos=xyz2pos(b.map_pos.x,b.map_pos.y,b.map_pos.z)})
    away=named('Away')
   end
  end
  if away then
   local key={} for _,f in ipairs(foul) do key[#key+1]=(f.x//4)..','..(f.y//4)..','..f.z end
   key=table.concat(key,';')
   local st=rawget(_G,'claude_away') or {} rawset(_G,'claude_away',st)
   if st.key~=key then
    st.key=key
    dfhack.burrows.clearTiles(away)
    local kept=0
    for _,blk in ipairs(dfhack.burrows.listBlocks(refuge)) do
     for x=0,15 do for y=0,15 do
      if dfhack.burrows.isAssignedBlockTile(refuge,blk,x,y) then
       local tx,ty,tz=blk.map_pos.x+x,blk.map_pos.y+y,blk.map_pos.z
       local far=true
       for _,f in ipairs(foul) do
        if math.abs(tx-f.x)<=20 and math.abs(ty-f.y)<=20 and math.abs(tz-f.z)<=4 then far=false end
       end
       if far then dfhack.burrows.setAssignedTile(away,xyz2pos(tx,ty,tz),true);kept=kept+1 end
      end
     end end
    end
    st.kept=kept
   end
   out.away={tiles=st.kept,beasts=#foul}
   if (st.kept or 0)>0 and not (#civ.burrows==1 and civ.burrows[0]==away.id) then
    civ.burrows:resize(0);civ.burrows:insert('#',away.id);out.away.alert='Away'
   end
  end
 elseif p.act and civ and refuge and #civ.burrows==1 then
  local away=named('Away')
  if away and civ.burrows[0]==away.id then civ.burrows:resize(0);civ.burrows:insert('#',refuge.id);out.away={alert='Refuge again'} end
 end
end
-- 4. The hatch over the entrance stair and the civilian alert. Under threat the
-- alert calls everyone into the "Inside" burrow; the hatch is locked once nobody
-- is left above ground or the enemy is close, and unlocked when the threat is gone.
local locked=false
if p.gate then rawset(_G,'claude_gate',{x=p.gate.x,y=p.gate.y,z=p.gate.z}) end   -- For the watcher's reflex (0.100.167).
if p.gate then
 local hatch=dfhack.buildings.findAtTile(p.gate.x,p.gate.y,p.gate.z)
 if hatch and hatch:getType()==df.building_type.Hatch and hatch:getBuildStage()==hatch:getMaxBuildStage() then
  local outside=0
  for _,u in ipairs(citizens) do if u.pos.z>=p.gate.z then outside=outside+1 end end
  out.outside=outside
  local ok,alert=pcall(reqscript,'gui/civ-alert')
  -- 0.100.184: the civilian alarm sends everyone to the Refuge and stops their work, so it is kept for real danger
  -- (three foes or more, a great beast or invader, or anything near the gate), and it is lifted only after half a day
  -- with no foe in sight. A lone cyclops seen for a moment had sounded it, every job was cancelled ("Forbidden area")
  -- and it was cleared again minutes later; the threat flickered all day.
  local now=df.global.cur_year_tick+df.global.cur_year*403200
  local st=rawget(_G,'claude_alarm_state') or {} rawset(_G,'claude_alarm_state',st)
  local serious=#targets>=3 or near_gate
  for _,t in ipairs(out.threats or {}) do if t.kind=='great beast' or t.kind=='invader' then serious=true end end
  if #targets>0 then st.last_seen=now end
  local calm=not st.last_seen or now-st.last_seen>=600
  -- 0.100.297: the alarm is lifted half a day after the last SERIOUS foe, whatever lesser foes are still in sight, and
  -- at once while any citizen is thirsty or starving. Since 0.100.293 it was cleared only with no foe at all in sight;
  -- with the cavern open some foe was always in sight, the alarm stayed on for weeks, every drink lay outside the
  -- Refuge and Inside ("Drink: Forbidden area"), and 176 dwarves of Brassvessels died of thirst (279, Malachite).
  -- 0.100.298 (owner 2026-12-20 17:10: "put in safeguards that check the alarm isn't on too long (and does it need to
  -- be on if the inside of the fort is relatively safe)"). The alarm is NEEDED only while a serious foe can reach the
  -- civilians: one under the roof within 25 tiles and 6 levels of a dwarf who is not a soldier, or one in the open
  -- while civilians are still out on the surface or the gate stands open. With everyone in and the gate shut, or the
  -- foe far down in the cavern, the hold goes on working and the squads deal with it. The alarm is lifted half a day
  -- after it was last needed, and it is never kept on longer than two days: then it is lifted and not sounded again
  -- for a day, unless a foe comes within 10 tiles of a civilian.
  local civ_near,at_hand,outdoor,civ_out=false,false,false,0
  for _,c in ipairs(citizens) do
   if (not c.military or c.military.squad_id<0) and p.gate and c.pos.z>=p.gate.z then civ_out=civ_out+1 end
  end
  for _,id in ipairs(targets) do
   local u=df.unit.find(id)
   if u then
    if not within(u.pos) then outdoor=true end
    for _,c in ipairs(citizens) do
     if (not c.military or c.military.squad_id<0) and c.id~=u.id then
      local dx,dy,dz=math.abs(c.pos.x-u.pos.x),math.abs(c.pos.y-u.pos.y),math.abs(c.pos.z-u.pos.z)
      if dx<=25 and dy<=25 and dz<=6 and within(u.pos) then civ_near=true end
      if dx<=10 and dy<=10 and dz<=3 then at_hand=true end
     end
    end
   end
  end
  local needed=#targets>0 and serious and (civ_near or at_hand or (outdoor and (civ_out>0 or not hatch.door_flags.forbidden)))
  if needed or next(dusty) then st.last_serious=now end
  local quiet=not st.last_serious or now-st.last_serious>=600
  out.alarm_needed=needed or nil
  out.civilians_out=civ_out
  local thirsty={}
  for _,u in ipairs(citizens) do
   local c=u.counters2
   if c and (c.thirst_timer>=30000 or c.hunger_timer>=60000) then thirsty[#thirsty+1]=u end
  end
  out.thirsty=#thirsty
  local alarm_on=df.global.plotinfo.alerts.civ_alert_idx~=0
  if alarm_on then st.alarm_since=st.alarm_since or now else st.alarm_since=nil end
  if alarm_on and now-st.alarm_since>=2400 then st.hold_until=now+1200 end   -- two days on: lifted, held off a day
  local held=st.hold_until and now<st.hold_until and not at_hand
  out.alarm_on_for=alarm_on and (now-st.alarm_since) or nil
  out.alarm_held=held or nil
  out.alarm_reason=serious and 'serious' or (#targets>0 and 'watched' or nil)
  -- 0.100.293: a serious foe inside the hold (a forgotten beast come up from the open cavern) sounds the alarm too;
  -- before, a foe inside cleared it, and with the cavern open (0.100.285) a forgotten beast killed a planter and two
  -- miners at the old cavern passage on level -30 while everyone went on working round it. The hatch still opens for
  -- the squads when the foe is inside.
  if #thirsty>0 then   -- 0.100.297: thirst first: nobody is kept from drink by the alarm
   if p.act then
    if alarm_on and ok and alert.can_clear_alarm() then alert.clear_alarm();out.alarm='lifted: '..#thirsty..' thirsty or starving' end
    if not near_gate then hatch.door_flags.forbidden=false end
   end
  elseif #targets>0 and serious then
   if p.act then
    if needed and not held then
     if ok and alert.can_sound_alarm() then alert.sound_alarm();out.alarm=inside and 'sounded (foe inside)' or 'sounded' end
    elseif alarm_on and (held or quiet) and ok and alert.can_clear_alarm() then
     alert.clear_alarm()
     out.alarm=held and 'lifted: on two days; not sounded again for a day unless a foe comes close'
      or 'lifted: the hold is safe inside (everyone in and the gate shut, or the foe far off)'
    end
    if inside or p.stance=='fight' then hatch.door_flags.forbidden=false  -- The squads go out through it, or in.
    elseif outside==0 or near_gate then hatch.door_flags.forbidden=true end
   end
  elseif p.act and next(dusty) then   -- 0.100.198: a dust or gas beast: everyone to the Refuge, inside or out
   if held then
    if alarm_on and ok and alert.can_clear_alarm() then alert.clear_alarm();out.alarm='lifted: on two days (dust beast far off)' end
   elseif ok and alert.can_sound_alarm() then alert.sound_alarm();out.alarm='sounded (dust)' end
  elseif p.act and (inside or (#targets==0 and calm) or (quiet and alarm_on)) then   -- a lesser foe inside: the hatch opens for the squads
   hatch.door_flags.forbidden=false
   if (#targets==0 or quiet) and alarm_on and ok and alert.can_clear_alarm() then alert.clear_alarm();out.alarm=#targets==0 and 'cleared' or 'cleared (only lesser foes, the squads deal with them)' end
  elseif p.act and #targets>0 and not serious and not inside then
   out.alarm='not sounded: one or two foes far from the gate'   -- the squads deal with it; the hatch stays as it is
  end
  locked=hatch.door_flags.forbidden
  out.gate=locked and 'locked' or 'open'
  -- 0.100.177: the other ways down from the surface (refuge.lua) are locked and opened with the gate.
  if p.act then
   for _,t in ipairs(rawget(_G,'claude_surface_hatches') or {}) do
    local h=dfhack.buildings.findAtTile(t.x,t.y,t.z)
    if h and h:getType()==df.building_type.Hatch then h.door_flags.forbidden=locked;out.hatches_set=(out.hatches_set or 0)+1 end
   end
  end
 end
end

-- 5. A barracks to train in: the squad is given the room and a staggered
-- training routine, so most of its members keep working. The volunteers' squads
-- train there too.
local drilled={}
for _,sq in ipairs(squads) do table.insert(drilled,sq) end
for _,sq in ipairs(vsquads) do table.insert(drilled,sq) end
for _,squad in ipairs(drilled) do if p.barracks then
 local zone
 for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
  if b.z==p.barracks.z and b.x1==p.barracks.x and b.y1==p.barracks.y and b:getSubtype()==df.civzone_type.Barracks then zone=b end
 end
 if zone then
  local assigned=false
  for _,info in ipairs(zone.squad_room_info) do if info.squad_id==squad.id then assigned=true end end
  -- 0.100.237: never through dfhack.military.updateRoomAssignments: twice the game crashed 'while saving buildings' at
  -- the first save after it gave a squad a room (12-17 16:48, the archery range for squad 381; 12-19 01:53, the
  -- barracks for new squad 387). A squad without a barracks waits (out.barracks_waiting) until it is given one as a player does.
  -- 0.100.444: a squad with a barracks of its own elsewhere has one. Only the first barracks was looked at, so the squads that
  -- got their own training rooms were never put on a drill routine: at Hallcages 30 of 55 soldiers never drilled, and 73 dwarves longed to.
  if not assigned then
   for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
    if b:getSubtype()==df.civzone_type.Barracks then
     for _,info in ipairs(b.squad_room_info) do if info.squad_id==squad.id and info.mode.train then assigned=true end end
    end
   end
  end
  if not assigned then out.barracks_waiting=(out.barracks_waiting or 0)+1 end
  if not assigned and p.act and p.assign_rooms then
   local done=pcall(dfhack.military.updateRoomAssignments,squad.id,zone.id,{train=true})
   if not done then done=pcall(dfhack.military.updateRoomAssignments,squad.id,zone.id,2) end
   for _,info in ipairs(zone.squad_room_info) do if info.squad_id==squad.id then assigned=true end end
   out.barracks_assigned=assigned
  end
  if assigned and p.act then
   for i,r in ipairs(df.global.plotinfo.alerts.routines) do
    -- 0.99.4: with a third of the fort waiting on the doctors, the fighting squads rest too
    -- (sparring had given 539 of the wounds), unless a foe is in sight.
    local standing_down=(p.stand_down and vol(squad)) or (p.rest_all and not danger_in_sight)
    if standing_down and r.name=='Off duty' and squad.cur_routine_idx~=i then squad.cur_routine_idx=i;out.volunteers_stood_down=true;if not vol(squad) then out.squads_rested=(out.squads_rested or 0)+1 end end
    if not standing_down and r.name=='Staggered training' and squad.cur_routine_idx~=i then squad.cur_routine_idx=i;out.training_started=true end
    -- Armour between training turns (0.83.0): in the staggered routine a squad's months
    -- off training were left unset, and its members went back to civilian clothes for
    -- half the year: of forty soldiers nine wore their iron, though every piece of
    -- every uniform was made and assigned. Those months now keep the uniform on (as
    -- the game's Ready routine does): they work at their trades in iron.
    -- How many of a squad drill in its training months (0.99.6): a share of its members,
    -- set by the drill dial (half when all is well), so the rest keep to their trades
    -- and the hospital is not filled by sparring.
    if r.name=='Staggered training' and p.train_share then
     pcall(function()
      local members=0
      for _,pos in ipairs(squad.positions) do if pos.occupant~=-1 then members=members+1 end end
      local want=math.max(1,math.ceil(members*p.train_share))
      -- How trained the squad is (0.100.23; the owner: "figure out how trained the squad is and
      -- have it train every now and then but not continually"): the mean of each member's best
      -- weapon skill. A green squad drills one month in two, a seasoned one one in three, a
      -- veteran one one in six; the other months nobody need drill. Squads are staggered by id.
      local sum,n=0,0
      for _,pos in ipairs(squad.positions) do
       local hf=pos.occupant>=0 and df.historical_figure.find(pos.occupant)
       local u=hf and df.unit.find(hf.unit_id)
       if u then
        local best=0
        for _,sk in ipairs(WEAPON_SKILLS) do best=math.max(best,dfhack.units.getNominalSkill(u,sk) or 0) end
        sum=sum+best;n=n+1
       end
      end
      local level=n>0 and sum/n or 0
      local every=level>=10 and 6 or (level>=5 and 3 or 2)
      out.squad_training=out.squad_training or {}
      table.insert(out.squad_training,{id=squad.id,level=math.floor(level*10+0.5)/10,every=every})
      for m=0,11 do
       local on=((m+squad.id)%every)==0
       for _,o in ipairs(squad.schedule.routine[i].month[m].orders) do
        local w=on and want or 0
        if o.order:getType()==df.squad_order_type.TRAIN and o.min_count~=w then o.min_count=w;out.drill_set=(out.drill_set or 0)+1 end
       end
      end
     end)
    end
    if r.name=='Staggered training' and not vol(squad) then
     pcall(function()
      for m=0,11 do
       local e=squad.schedule.routine[i].month[m]
       if e.uniform_mode==-1 and #e.orders==0 then e.uniform_mode=0;e.sleep_mode=0;out.armour_months=(out.armour_months or 0)+1 end
      end
     end)
    end
   end
  end
  out.training=(out.training~=false) and assigned
 end
end
end

-- 0.100.459: who is sent, and whether they gather first (lua/war.lua).
local sent,war=nil,nil
if p.act then
 local ids={} for _,id in ipairs(targets) do if not dusty[id] then table.insert(ids,id) end end
 if #ids>0 and #squads>0 and (inside or (not locked and not out.outnumbered)) then
  local ways={} for _,s in ipairs(rawget(_G,'claude_cavern_seals') or {}) do table.insert(ways,s) end
  if p.gate then table.insert(ways,p.gate) end
  local g=home and dfhack.maps.getWalkableGroup(home) or 0
  sent,war=WAR.lead(ids,squads,WAR.muster_roll(squads),ways,g,inside)
  out.war=out.war or {} out.war.state=war.state out.war.why=war.why out.war.sent=#war.squads out.war.threat=war.threat
  out.war.muster=war.muster and {x=war.muster.x,y=war.muster.y,z=war.muster.z} out.war.here=war.here out.war.all=war.all
 else WAR.stand_down() end
 local past=rawget(_G,'claude_war_past')
 if past then rawset(_G,'claude_war_past',nil) out.war_over={squads=#past.squads,threat=past.threat,gathered=past.here,of=past.all,why=past.why,days=((past.over or 0)-past.since)//1200} end
end
for _,squad in ipairs(squads) do if p.act then
 -- Withdraw our earlier kill orders; give a fresh one if there is anything to kill
 -- that the squad can reach (not while the hatch is locked against it).
 for i=#squad.orders-1,0,-1 do
  local o=squad.orders[i]
  if df.squad_order_kill_listst:is_instance(o) and (o.title=='Overseer: defend the fortress' or o.title=='Overseer: shoot the beast') then
   squad.orders:erase(i);o:delete();out.order_withdrawn=true
  end
 end
 -- 0.100.189: the archers man the killbox tower while foes are outside, and fight like the rest once one is in.
 local archer=false
 for _,pos in ipairs(squad.positions) do if pos.equipment.nickname=='Overseer: archer' then archer=true end end
 local post=_G.claude_archer_post
 for i=#squad.orders-1,0,-1 do
  local o=squad.orders[i]
  if post and df.squad_order_movest:is_instance(o) and o.pos.x==post.x and o.pos.y==post.y and o.pos.z==post.z then squad.orders:erase(i);o:delete() end
 end
 -- 0.100.269 (owner, 2026-12-19: archers only against a dust or gas beast): the archers are sent at a foul beast the
 -- dwarves can reach, inside or out; the melee squads never are.
 local foul={}
 for _,id in ipairs(targets) do if dusty[id] then table.insert(foul,id) end end
 if archer and #foul>0 then
  local o=df.squad_order_kill_listst:new()
  o.year=df.global.cur_year;o.year_tick=df.global.cur_year_tick
  o.title='Overseer: shoot the beast'
  for _,id in ipairs(foul) do o.units:insert('#',id) end
  squad.orders:insert('#',o)
  out.archers_at_beast=(out.archers_at_beast or 0)+1
 elseif archer and post and #targets>0 and not inside then
  local o=df.squad_order_movest:new()
  o.year=df.global.cur_year;o.year_tick=df.global.cur_year_tick  -- known again by its place, the tower
  o.pos.x=post.x;o.pos.y=post.y;o.pos.z=post.z;o.point_id=-1
  squad.orders:insert('#',o)
  out.archers_posted=true
 elseif #targets>0 and (inside or (not locked and not out.outnumbered)) then
  -- 0.100.198: never a dust or gas beast: no squad is sent into its clouds (they kill and are carried home on the
  -- soldiers); it is left to the locked hatches, the traps and the archers' fortifications.
  local fight={}
  for _,id in ipairs(targets) do if not dusty[id] then table.insert(fight,id) end end
  if #fight>0 and sent and sent[squad.id] then     -- 0.100.459: only the squads the threat asks for; they gather, then strike together
   if WAR.order(squad,war) then out.order_given=#fight end
  end
  if #fight<#targets then out.not_fought_dust=#targets-#fight end
 end
end
end
-- 6. A dwarf bitten by a werebeast carries its curse and turns on the others
-- at the full moon, and every bite makes another. The game lets a fortress
-- expel a citizen; DFHack's emigration tool sends one away the same way.
out.cursed={}
for _,u in ipairs(citizens) do
 local turns=false
 for _,s in ipairs(u.syndromes.active) do
  local syn=df.syndrome.find(s.type)
  if syn then
   for _,ce in ipairs(syn.ce) do
    if df.creature_interaction_effect_body_transformationst:is_instance(ce) then turns=true end
   end
  end
 end
 if turns then
  local rec={name=name(u),id=u.id}
  if p.act then
   local ok,err=pcall(function()
    if u.military.squad_id>=0 then pcall(dfhack.military.removeFromSquad,u.id) end
    local civ=df.global.plotinfo.main.fortress_entity.entity_links[0].target
    reqscript('emigration').desert(u,'wild',civ)
   end)
   rec.sent_away=ok and not dfhack.units.isCitizen(u)
   if not ok then rec.error=tostring(err) end
  end
  table.insert(out.cursed,rec)
 end
end
out.status=(#targets>0) and 'under_threat' or (squad and 'ready' or 'forming')
emit()
