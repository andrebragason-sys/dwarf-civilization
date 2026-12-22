-- The wool chain (0.100.302): shearing, spinning and weaving yarn cloth. Brassvessels had no way to make yarn cloth
-- (fortress_stocks yarn_cloth: no recipe), and two strange moods that demanded it failed in a few days: Zuglar
-- Zasgidthur went melancholy and Rimtar Mengsuvas stark raving, and both died of thirst. As a player does, a manager
-- order (the workorder script) is kept for each step while it can be done:
--   shear  while tame shearable animals of the fort live (the farmer shears them when their wool has grown back);
--   spin   while raw wool lies in store (the material of a sheared fleece is the animal's HAIR);
--   weave  while yarn lies in store and a mood demands yarn cloth, or fewer than `keep` yarn cloths are in store.
-- `p`: save, site, act, for_mood (a mood lacks yarn cloth), keep.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={shearable=0,raw_wool=0,yarn=0,yarn_cloth=0,queued={}}
local orders={shear=0,spin=0,weave=0}
for _,o in ipairs(df.global.world.manager_orders.all) do
 if o.amount_left>0 then
  if o.job_type==df.job_type.ShearCreature then orders.shear=orders.shear+o.amount_left
  elseif o.job_type==df.job_type.SpinThread then orders.spin=orders.spin+o.amount_left
  elseif o.job_type==df.job_type.WeaveCloth and o.material_category.yarn then orders.weave=orders.weave+o.amount_left end
 end
end
out.orders=orders
for _,u in ipairs(df.global.world.units.active) do
 if dfhack.units.isAlive(u) and dfhack.units.isTame(u) and u.civ_id==df.global.plotinfo.civ_id then
  local cr=df.creature_raw.find(u.race)
  local cs=cr and cr.caste[u.caste]
  -- 0.100.384: only a grown animal whose fleece has grown back is asked for (a lamb and a young llama had an order standing
  -- for weeks that no farmer could begin).
  if cs and dfhack.units.isAdult(u) then local ready=false
   for _,s in ipairs(cs.shearable_tissue_layer) do for _,b in ipairs(s.bp_modifiers_idx) do if u.appearance.bp_modifiers[b]>=s.length then ready=true end end end
   if ready then out.shearable=out.shearable+1 end end
 end
end
-- 0.100.424: thread and cloth lying in a hospital's coffers are the doctors' own; no weaver may take them. Hallcages counted the
-- five threads in its hospital as yarn and rope reed in store, and its weaver was sent for them and called off week after week.
local function coffer(i) local h=dfhack.items.getHolderBuilding(i) return h~=nil and h:getType()==df.building_type.Box end
local function usable(i)
 local f=i.flags
 return not (f.forbid or f.in_job or f.owned or f.trader or f.removed or f.dump or f.in_building or f.construction or coffer(i))
end
local function hair(i)
 local m=dfhack.matinfo.decode(i)
 return m and m.mode=='creature' and (m:getToken() or ''):find(':HAIR$')~=nil
end
for _,i in ipairs(df.global.world.items.other.THREAD) do if usable(i) and hair(i) then out.yarn=out.yarn+1 end end
for _,i in ipairs(df.global.world.items.other.CLOTH) do if usable(i) and hair(i) then out.yarn_cloth=out.yarn_cloth+1 end end
-- Raw wool: a sheared fleece is a REMAINS-like raw item of HAIR (never clothing, thread or cloth).
local MADE={ARMOR=true,PANTS=true,SHOES=true,GLOVES=true,HELM=true,BAG=true,BOX=true,AMULET=true,BACKPACK=true,QUIVER=true,
 CHAIN=true,THREAD=true,CLOTH=true,TOOL=true,FLASK=true,BRACELET=true,RING=true,EARRING=true,CROWN=true,FIGURINE=true,
 SCEPTER=true,TOTEM=true,INSTRUMENT=true,TOY=true,CORPSE=true,CORPSEPIECE=true}
for _,t in ipairs({'REMAINS','GLOB'}) do
 local list=df.item_type[t] and df.global.world.items.other[t]
 if list then for _,i in ipairs(list) do if usable(i) and hair(i) then out.raw_wool=out.raw_wool+1 end end end
end
if out.raw_wool==0 then   -- Where the fleece is not one of those, look at every raw item once.
 for _,i in ipairs(df.global.world.items.all) do
  local tn=df.item_type[i:getType()]
  if tn and not MADE[tn] and usable(i) and hair(i) then out.raw_wool=out.raw_wool+1 end
 end
end
local function queue(kind,args)
 if not p.act then table.insert(out.queued,kind..' (look only)') return end
 local ok=pcall(dfhack.run_command,'workorder',table.unpack(args))
 if ok then table.insert(out.queued,kind) end
end
if out.shearable>0 and orders.shear==0 then queue('shear',{'ShearCreature',tostring(math.min(out.shearable,4))}) end
if out.raw_wool>0 and orders.spin==0 then queue('spin',{'SpinThread',tostring(math.min(out.raw_wool,4))}) end
if out.yarn>0 and orders.weave==0 and (p.for_mood or out.yarn_cloth<(p.keep or 10)) then
 queue('weave',{json.encode({job='WeaveCloth',material_category={'yarn'},amount_total=math.min(out.yarn,p.for_mood and 2 or 4)})})
end
print('WOOL_RESULT:'..json.encode(out))
