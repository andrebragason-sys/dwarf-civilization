-- The herds (0.100.51; production chains: butchery, and fat for tallow and soap). Read, and with
-- p.act mark surplus livestock for slaughter, as the player does on an animal's sheet; the
-- game's own auto-butcher standing order then takes them to the butcher's. `p`: save, site,
-- keep (adults of a kind kept), most (marked a pass), act.
-- Never marked: pets (an owner), dogs and cats, animals trained for war or hunting, the young,
-- an animal in a cage or chained, or one already marked. Of a kind's surplus, males go first
-- while more than one male is left, so the herd keeps breeding.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local SPARE={DOG=true,CAT=true}
local keep,most=p.keep or 6,p.most or 2
-- 0.100.351 (owner 2026-12-21 22:28: clear things up when they become unmanageable): while the map is crowded (more than
-- p.unit_cap units in the list the game walks every tick; Brassvessels had 940-1,056), more go to the butcher a day and
-- fewer adults of each kind are kept. The kennel cap (fifty, the owner's) and the never-marked animals stay as they are.
local crowded=#df.global.world.units.active>(p.unit_cap or 600)
if crowded then keep=math.min(keep,p.keep_crowded or 4);most=math.max(most,p.most_crowded or 8) end
-- 0.100.114: in a famine (p.famine) untrained dogs may go too, keeping four; a player eats the kennel before the
-- dwarves starve. Pets, trained war and hunting dogs and the young are still never marked.
if p.famine then SPARE={CAT=true};most=math.max(most,4) end
local KEEP={DOG=4}
-- 0.100.144 (owner 2026-12-15 19:20: "cap the kennel at 50"): a kind with a cap (p.caps) loses its untrained
-- adults above it, even dogs; pets, trained war and hunting dogs and the young still never go.
local CAPS=p.caps or {}
local kinds={}
local function pet(u)
 local ok,v=pcall(function() return u.relationship_ids.PetOwner end)
 return ok and v and v>=0
end
local function trained(u)
 local prof=df.profession[u.profession] or ''
 return prof=='TRAINED_WAR' or prof=='TRAINED_HUNTER'
end
for _,u in ipairs(df.global.world.units.active) do
 if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and dfhack.units.isFortControlled(u)
   and dfhack.units.isTame(u) and dfhack.units.isAnimal(u) and not dfhack.units.isCitizen(u) then
  local r=df.creature_raw.find(u.race)
  local id=r and r.creature_id or '?'
  local k=kinds[id] or {adults=0,marked=0,males={},females={}}
  kinds[id]=k
  if u.flags2.slaughter then k.marked=k.marked+1
  elseif dfhack.units.isAdult(u) then
   k.adults=k.adults+1
   local free=(not SPARE[id] or CAPS[id]) and not pet(u) and not trained(u) and not u.flags1.caged and not u.flags1.chained
   if free then table.insert(dfhack.units.isMale(u) and k.males or k.females,u) end
  end
 end
end
local out={kinds={},marked={},crowded=crowded,units=#df.global.world.units.active}
local left=most
for id,k in pairs(kinds) do
 out.kinds[id]={adults=k.adults,marked=k.marked}
 local surplus
 if SPARE[id] then surplus=k.adults-(CAPS[id] or k.adults)  -- A spared kind goes only above its cap.
 else surplus=k.adults-(p.famine and KEEP[id] or keep) end
 if p.famine and KEEP[id] then surplus=math.max(surplus,k.adults-KEEP[id]) end
 if CAPS[id] and not SPARE[id] then surplus=math.max(surplus,k.adults-CAPS[id]) end
 while surplus>0 and left>0 do
  local u
  if #k.males>1 then u=table.remove(k.males) elseif #k.females>2 then u=table.remove(k.females) end
  if not u then break end
  if p.act then u.flags2.slaughter=true end
  table.insert(out.marked,{id=u.id,kind=id,male=dfhack.units.isMale(u)})
  surplus=surplus-1;left=left-1
 end
end
-- 0.100.485: bones for strange moods. Every animal of the fort was a breeding pair or a pet, nothing was butchered, and two dwarves
-- went mad for want of one bone. While fewer heaps lie in store than wanted, one animal goes: of the kind with the most adults, never
-- below a pair of it, unless a mood waits for a bone this very hour.
out.bones=RAWPART.count('bone')
if out.bones<(p.bones_want or 0) and #out.marked==0 then
 local waiting,best,bk=0,nil,nil
 for id,k in pairs(kinds) do waiting=waiting+k.marked
  if not SPARE[id] and not CAPS[id] and #k.males+#k.females>0 and k.adults>=(p.bone_mood and 1 or 3) and (not best or k.adults>best.adults or (k.adults==best.adults and id<bk)) then best,bk=k,id end end
 if best and waiting==0 then
  local u if #best.males>1 or #best.females==0 then u=table.remove(best.males) else u=table.remove(best.females) end
  if p.act then u.flags2.slaughter=true end
  out.for_bones=bk table.insert(out.marked,{id=u.id,kind=bk,male=dfhack.units.isMale(u)})
 end
end
-- 0.100.286: gelding (owner, 2026-12-20 10:43, "implement the rest based on your best guess", after the question of
-- gelding the male dogs and cats: 124 dogs, most of them pups, and 56 cats held the game at about 25 frames a second).
-- Every male dog and cat that can be gelded is marked for gelding (the animal's sheet, as a player does; the game sets
-- the job at the farmer's workshop for an animal caretaker), except one adult male of each kind kept whole, so the
-- line does not end. The kennel cap still culls adults above fifty.
out.gelding={}
local GELD={DOG=true,CAT=true}
local whole={}
for _,u in ipairs(df.global.world.units.active) do
 if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and dfhack.units.isFortControlled(u)
   and dfhack.units.isTame(u) and dfhack.units.isMale(u) and not dfhack.units.isCitizen(u) then
  local r=df.creature_raw.find(u.race)
  local id=r and r.creature_id or '?'
  local cs=r and r.caste[u.caste]
  if GELD[id] and cs and cs.flags.GELDABLE and not u.flags3.gelded then
   if not whole[id] and dfhack.units.isAdult(u) and not u.flags3.marked_for_gelding then
    whole[id]=u.id   -- the one kept whole
   elseif not u.flags3.marked_for_gelding then
    if p.act then u.flags3.marked_for_gelding=true end
    out.gelding[id]=(out.gelding[id] or 0)+1
   end
  end
 end
end
print('HERD_RESULT:'..json.encode(out))
