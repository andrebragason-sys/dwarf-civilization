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
local out={kinds={},marked={}}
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
print('HERD_RESULT:'..json.encode(out))
