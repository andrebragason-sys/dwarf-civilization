-- Food by fixed rules. `p`: save, site, plump (plump helmets autofarm should
-- keep in store), set (bool). Counts what the dwarves can eat and the farm
-- plots, and tells autofarm how many plump helmets to keep: it stops planting
-- above its threshold, and a threshold set for seven dwarves starves fifty.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={food=0,kinds={},farm_tiles=0,plots=0,planted=0}
local function free(i)
 local f=i.flags
 return not (f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.rotten or f.hostile)
end
-- 0.100.114: plants and growths count only when they can be eaten, raw or cooked. Brassvessels counted 139 fallen
-- hazel and willow leaves as food and thought 22 dwarves had 142 meals while they had four.
local function edible(i,t)
 if t~='PLANT' and t~='PLANT_GROWTH' then return true end
 local mi=dfhack.matinfo.decode(i)
 return mi and mi.material and (mi.material.flags.EDIBLE_RAW or mi.material.flags.EDIBLE_COOKED)
end
for _,t in ipairs({'PLANT','PLANT_GROWTH','MEAT','FISH','CHEESE','EGG','FOOD'}) do
 local n=0
 for _,i in ipairs(df.global.world.items.other[t]) do if free(i) and edible(i,t) then n=n+i:getStackSize() end end
 out.kinds[t]=n;out.food=out.food+n
end
for _,b in ipairs(df.global.world.buildings.other.FARM_PLOT) do
 if b:getBuildStage()==b:getMaxBuildStage() then
  out.plots=out.plots+1
  out.farm_tiles=out.farm_tiles+(b.x2-b.x1+1)*(b.y2-b.y1+1)
  for _,ci in ipairs(b.contained_items) do
   if ci.item:getType()==df.item_type.SEEDS then out.planted=out.planted+1 end
  end
 end
end
local crop
for idx,raw in ipairs(df.global.world.raws.plants.all) do if raw.id=='MUSHROOM_HELMET_PLUMP' then crop=idx;break end end
local ok,af=pcall(require,'plugins.autofarm')
if ok and crop then
 local data=af.autofarm_getData()
 out.autofarm=af.isEnabled()
 out.threshold=data.thresholds[crop] or data.default_threshold
 if p.set and p.plump then
  if not out.autofarm then dfhack.run_command_silent('enable','autofarm');out.autofarm=af.isEnabled() end
  if out.threshold~=p.plump then
   dfhack.run_command_silent('autofarm','threshold',tostring(p.plump),'MUSHROOM_HELMET_PLUMP')
   out.was=out.threshold
   out.threshold=af.autofarm_getData().thresholds[crop]
  end
 end
end
print('FOOD_RESULT:'..json.encode(out))
