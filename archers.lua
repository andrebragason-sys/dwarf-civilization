-- The archers (0.100.189; defence plan step 4): one squad takes crossbows and bolts and mans the killbox tower.
-- Expects p = {save, site, act, squad (the squad chosen before, if any), post = {x,y,z} (the tower's middle)}.
-- The squad is the one whose members already know the crossbow best (the newest on a tie). Each member's weapon
-- becomes a crossbow (their armour stays), the squad is given bolts for combat and training, and its positions are
-- named 'Overseer: archer' so that defence.lua leaves the weapon alone and sends the squad to the tower, not out.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if p.site and df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local defs=df.global.world.raws.itemdefs
local function sub(list,id) for i,d in ipairs(list) do if d.id==id then return i end end return -1 end
local XBOW,BOLTS=sub(defs.weapons,'ITEM_WEAPON_CROSSBOW'),sub(defs.ammo,'ITEM_AMMO_BOLTS')
local out={squad=nil,members=0,armed=0,crossbows=0,bolts=0,ammo=nil}
for _,it in ipairs(df.global.world.items.other.WEAPON) do
 if it:getSubtype()==XBOW and not it.flags.forbid and not it.flags.trader then out.crossbows=out.crossbows+1 end end
for _,it in ipairs(df.global.world.items.other.AMMO) do if it:getSubtype()==BOLTS and not it.flags.trader then out.bolts=out.bolts+it:getStackSize() end end
local function unit(pos) local hf=pos.occupant>=0 and df.historical_figure.find(pos.occupant) return hf and df.unit.find(hf.unit_id) end
local function ours(sq) return sq.entity_id==df.global.plotinfo.group_id end
local chosen=p.squad and df.squad.find(p.squad)
if chosen and not ours(chosen) then chosen=nil end
if not chosen then
 local best=-1
 for _,sq in ipairs(df.global.world.squads.all) do
  -- 0.100.269: p.exclude, the squads already archers, so a second or third archer squad can be chosen.
  local excluded=false for _,e in ipairs(p.exclude or {}) do if e==sq.id then excluded=true end end
  if ours(sq) and sq.alias~='Volunteers' and sq.alias~='Fortress guard' and not excluded then
   local n,skill=0,0
   for _,pos in ipairs(sq.positions) do local u=unit(pos) if u then n=n+1;skill=skill+dfhack.units.getNominalSkill(u,df.job_skill.CROSSBOW,true) end end
   if n>0 and (skill>best or (skill==best and chosen and sq.id>chosen.id)) then best=skill;chosen=sq end
  end
 end
end
if not chosen or XBOW<0 then print('ARCHERS_RESULT:'..json.encode(out)) return end
out.squad=chosen.id;out.name=dfhack.translation.translateName(chosen.name,true)
local changed=false
if p.act then
 for _,pos in ipairs(chosen.positions) do
  if pos.occupant>=0 then
   out.members=out.members+1
   local v=pos.equipment.uniform.weapon
   local ok=(#v==1 and v[0].item_type==df.item_type.WEAPON and v[0].item_subtype==XBOW)
   if not ok then
    for i=#v-1,0,-1 do local old=v[i];v:erase(i);old:delete() end
    local spec=df.squad_uniform_spec:new()
    spec.item=-1;spec.item_type=df.item_type.WEAPON;spec.item_subtype=XBOW;spec.material_class=-1
    spec.mattype=-1;spec.matindex=-1;spec.color=-1;spec.indiv_choice.whole=0
    v:insert('#',spec);changed=true
   end
   pos.equipment.nickname='Overseer: archer'
   out.armed=out.armed+1
  end
 end
 local have=false
 for _,a in ipairs(chosen.ammo.ammunition) do if a.item_type==df.item_type.AMMO and a.item_subtype==BOLTS then have=true end end
 if not have and BOLTS>=0 then
  local a=df.squad_ammo_spec:new()
  a.item_type=df.item_type.AMMO;a.item_subtype=BOLTS;a.material_class=-1;a.mattype=-1;a.matindex=-1
  a.amount=50*math.max(1,out.members);a.flags.use_combat=true;a.flags.use_training=true
  chosen.ammo.ammunition:insert('#',a);changed=true;out.ammo='given'
 else out.ammo=have and 'there' or 'no bolts kind' end
 if changed then
  pcall(function() for k in pairs(chosen.ammo.update) do chosen.ammo.update[k]=true end end)
  pcall(function() for k in pairs(df.global.plotinfo.equipment.update) do df.global.plotinfo.equipment.update[k]=true end end)
  for _,u in ipairs(df.global.world.units.active) do if u.military.squad_id==chosen.id then pcall(function() u.uniform.pickup_flags.update=true end) end end
  out.changed=true
 end
 if p.post then _G.claude_archer_post={x=p.post.x,y=p.post.y,z=p.post.z} end
end
print('ARCHERS_RESULT:'..json.encode(out))
