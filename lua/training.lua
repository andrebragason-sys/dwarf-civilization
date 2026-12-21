-- War and hunting animals (0.100.323; owner 2026-12-21 10:06 "implement everything that is left": dog training). As the
-- player does on the Pets/Livestock screen: grown, tame dogs of ours (or any kind the raws let be trained) are put down
-- for training, war first, then hunting, any trainer; the dwarves with the animal training labor do it in an animal
-- training zone. Never: a pet with an owner, an animal already trained, caged, chained, or already put down.
-- `p`: save, site, war (trained or in training to keep), hunt (likewise), most (new assignments a pass), act.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local utils=require('utils')
local list=df.global.plotinfo.training.training_assignments
local want_war,want_hunt,most=p.war or 10,p.hunt or 4,p.most or 4
local out={war=0,hunt=0,war_training=0,hunt_training=0,candidates=0,added={},zones=0,trainers=0}
local assigned={}
for _,a in ipairs(list) do
 assigned[a.animal_id]=true
 if a.flags.train_war then out.war_training=out.war_training+1 elseif a.flags.train_hunt then out.hunt_training=out.hunt_training+1 end
end
for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 if b.type==df.civzone_type.AnimalTraining and b.spec_sub_flag.active then out.zones=out.zones+1 end
end
for _,u in ipairs(dfhack.units.getCitizens(true)) do if u.status.labors.ANIMALTRAIN then out.trainers=out.trainers+1 end end
-- No training ground (0.100.324): the dogs train beside the soldiers, on the first barracks' floor, as one animal
-- training zone over the same ground (quickfort 't').
if out.zones==0 and p.act then
 for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
  if b.type==df.civzone_type.Barracks then
   local w,h=b.x2-b.x1+1,b.y2-b.y1+1
   local ok=pcall(reqscript('quickfort').apply_blueprint,{mode='zone',data='t('..w..'x'..h..')',pos=xyz2pos(b.x1,b.y1,b.z)})
   if ok then out.zones=1; out.zone_made={b.x1,b.y1,b.z} end
   break
  end
 end
end
local function pet(u) local ok,v=pcall(function() return u.relationship_ids.PetOwner end) return ok and v and v>=0 end
local war_ok,hunt_ok={},{}
for _,u in ipairs(df.global.world.units.active) do
 if dfhack.units.isAlive(u) and dfhack.units.isTame(u) and dfhack.units.isOwnCiv(u) and not dfhack.units.isCitizen(u) then
  local prof=df.profession[u.profession] or ''
  if prof=='TRAINED_WAR' then out.war=out.war+1
  elseif prof=='TRAINED_HUNTER' then out.hunt=out.hunt+1
  elseif dfhack.units.isAdult(u) and not pet(u) and not u.flags1.caged and not u.flags1.chained and not assigned[u.id] then
   local ca=df.creature_raw.find(u.race).caste[u.caste]
   if ca.flags.TRAINABLE_WAR then table.insert(war_ok,u) end
   if ca.flags.TRAINABLE_HUNTING then table.insert(hunt_ok,u) end
  end
 end
end
out.candidates=#war_ok
local added=0
local function put(u,kind)
 if added>=most or assigned[u.id] then return end
 if p.act then
  local a=df.training_assignment:new()
  a.animal_id=u.id; a.trainer_id=-1; a.flags.any_trainer=true
  if kind=='war' then a.flags.train_war=true else a.flags.train_hunt=true end
  utils.insert_sorted(list,a,'animal_id')
 end
 assigned[u.id]=true; added=added+1
 table.insert(out.added,{id=u.id,kind=kind})
end
if out.zones>0 and out.trainers>0 then
 for _,u in ipairs(war_ok) do if out.war+out.war_training+#out.added<want_war then put(u,'war') end end
 local warn=#out.added
 for _,u in ipairs(hunt_ok) do if out.hunt+out.hunt_training+(#out.added-warn)<want_hunt then put(u,'hunt') end end
end
print('TRAINING_RESULT:'..json.encode(out))
