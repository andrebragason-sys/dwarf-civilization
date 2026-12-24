-- More production chains by standing manager orders (0.100.307; owner 2026-12-20 22:38: "continue on ... the remaining
-- production chains"). As a player does with the work-order screen, one order is kept for each product while its
-- ingredients lie in store and fewer than `keep` of the product do:
--   bone, horn and shell crafts at the craftsdwarf's (the butchers' bones were piling up: 183 at Brassvessels);
--   green glass vials and goblets at the glass furnace (glass so far made only windows), from bags of sand;
--   milled plants at the quern or millstone (flour, dye and sugar from the plants that mill);
--   0.100.312: cloth dyed at the dyer's, milking and cheese at the farmers', cut gems set in finished goods at the
--   jeweller's.
-- `p`: save, site, act, keep.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local keep=p.keep or 10
local out={have={},queued={},orders={}}
local function usable(i)
 local f=i.flags
 return not (f.forbid or f.in_job or f.owned or f.trader or f.removed or f.dump or f.in_building or f.construction or f.rotten
  or f.garbage_collect)
end
local function token(i) local m=dfhack.matinfo.decode(i) return m and m:getToken() or '' end
local function count(list,test) local n=0 for _,i in ipairs(list) do if usable(i) and (not test or test(i)) then n=n+1 end end return n end
local items=df.global.world.items.other
-- Orders already waiting, by what they make.
local function key_of(o)
 local jt=df.job_type[o.job_type] or '?'
 local mc={} for k,v in pairs(o.material_category) do if v==true then mc[#mc+1]=k end end
 return jt..':'..table.concat(mc,',')..':'..tostring(o.mat_type)
end
for _,o in ipairs(df.global.world.manager_orders.all) do
 if o.amount_left>0 then local k=key_of(o) out.orders[k]=(out.orders[k] or 0)+o.amount_left end
end
local function waiting(job,cat,mat_type)
 for k,n in pairs(out.orders) do
  if k:find('^'..job..':') and (not cat or k:find(cat,1,true)) and (not mat_type or k:find(':'..mat_type..'$')) then return true end
 end
 return false
end
local function queue(kind,spec)
 if not p.act then table.insert(out.queued,kind..' (look only)') return end
 if pcall(dfhack.run_command,'workorder',json.encode(spec)) then table.insert(out.queued,kind) end
end
-- Workshops there are.
local shops={}
for _,b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 if b:getBuildStage()>=b:getMaxBuildStage() then shops[df.workshop_type[b:getSubtype()] or '?']=true end
end
for _,b in ipairs(df.global.world.buildings.other.FURNACE_ANY) do
 if b:getBuildStage()>=b:getMaxBuildStage() then shops[df.furnace_type[b:getSubtype()] or '?']=true end
end
-- 1. Bone, horn and shell crafts.
local crafts=0
for _,k in ipairs({'FIGURINE','AMULET','SCEPTER','CROWN','RING','EARRING','BRACELET','TOTEM'}) do
 if items[k] then crafts=crafts+count(items[k],function(i) local t=token(i) return t:find(':BONE$') or t:find(':HORN$') or t:find(':SHELL$') end) end
end
out.have.bone_crafts=crafts
for _,m in ipairs({'BONE','HORN','SHELL'}) do
 -- 0.100.485: loose parts only, and ten heaps of each are left for strange moods.
 local n=count(items.CORPSEPIECE,function(i) return RAWPART.is(i,m:lower()) end)
 out.have[m:lower()]=n
 local cat=m:lower()
 if shops.Craftsdwarfs and n>=15 and crafts<keep*2 and not waiting('MakeCrafts',cat) then
  queue(cat..' crafts',{job='MakeCrafts',material_category={cat},amount_total=math.min(5,n-10)})
 end
end
-- 2. Green glass vials and goblets.
local sand=count(items.BOX,function(i)
 for _,c in ipairs(dfhack.items.getContainedItems(i)) do if df.item_type[c:getType()]=='POWDER_MISC' and token(c):find('SAND') then return true end end
 return false end)
out.have.sand_bags=sand
local glass=df.builtin_mats.GLASS_GREEN
local vials=count(items.FLASK,function(i) return i.mat_type==glass end)
local goblets=count(items.GOBLET,function(i) return i.mat_type==glass end)
out.have.glass_vials,out.have.glass_goblets=vials,goblets
if shops.GlassFurnace and sand>=4 then
 if vials<keep and not waiting('MakeFlask',nil,glass) then queue('glass vials',{job='MakeFlask',material='GLASS_GREEN',amount_total=2}) end
 if goblets<keep and not waiting('MakeGoblet',nil,glass) then queue('glass goblets',{job='MakeGoblet',material='GLASS_GREEN',amount_total=2}) end
end
-- 3. Milling.
local mill=count(items.PLANT,function(i) local m=dfhack.matinfo.decode(i) return m and m.plant and m.plant.flags.MILL end)
out.have.millable=mill
local empty_bags=count(items.BOX,function(i) return #dfhack.items.getContainedItems(i)==0 end)
out.have.empty_bags=empty_bags
if (shops.Quern or shops.Millstone) and mill>=5 and empty_bags>=3 and not waiting('MillPlants') then
 queue('milling',{job='MillPlants',amount_total=math.min(5,mill//5)})
end
-- 4. Dyeing (0.100.312): cloth dyed at the dyer's while milled dye and undyed cloth are in store.
local dye=count(items.POWDER_MISC,function(i) local m=dfhack.matinfo.decode(i) return m and m.material and (m.material.powder_dye or -1)>=0 end)
local undyed=count(items.CLOTH,function(i) return not i:isDyed() end)
local dyed=count(items.CLOTH,function(i) return i:isDyed() end)
out.have.dye,out.have.undyed_cloth,out.have.dyed_cloth=dye,undyed,dyed
if shops.Dyers and dye>=1 and undyed>=1 and dyed<keep and not waiting('DyeCloth') then
 queue('dyeing',{job='DyeCloth',amount_total=math.min(3,dye,undyed)})
end
-- 5. Milk and cheese (0.100.312): the farmers milk the fort's milkable animals; milk is made into cheese.
local milkable=0
for _,u in ipairs(df.global.world.units.active) do
 if dfhack.units.isAlive(u) and dfhack.units.isTame(u) and u.civ_id==df.global.plotinfo.civ_id and dfhack.units.isFemale(u)
   and not dfhack.units.isBaby(u) and not dfhack.units.isChild(u)
   and not dfhack.units.getMiscTrait(u,df.misc_trait_type.MilkCounter) then   -- 0.100.384: milked lately, she gives none yet ("No creature")
  local cr=df.creature_raw.find(u.race) local cs=cr and cr.caste[u.caste]
  if cs and cs.extracts and (cs.extracts.milkable_mat or -1)>=0 then milkable=milkable+1 end
 end
end
local milk=count(items.LIQUID_MISC,function(i) return token(i):find(':MILK$')~=nil end)
local cheese=count(items.CHEESE)
out.have.milkable,out.have.milk,out.have.cheese=milkable,milk,cheese
if shops.Farmers and milkable>0 and not waiting('MilkCreature') then queue('milking',{job='MilkCreature',amount_total=math.min(4,milkable)}) end
if shops.Farmers and milk>=1 and cheese<keep*2 and not waiting('MakeCheese') then queue('cheese',{job='MakeCheese',amount_total=math.min(3,milk)}) end
-- 6. Gem setting (0.100.312): finished goods encrusted with cut gems at the jeweller's while ten or more cut gems wait
--    (a few are kept for moods by the cutting rule).
local cut=count(items.SMALLGEM)
out.have.cut_gems=cut
-- 0.100.377: the order must name the gem and what it is set in, as the jeweller's own list does. Without them the manager
-- never began it (it stood 25 days beside 898 cut gems). The commonest gem goes first, by turns on finished goods, which
-- the caravans take, and on furniture; an order without a gem is taken off the list.
do
 local list=df.global.world.manager_orders.all
 if p.act then for i=#list-1,0,-1 do local o=list[i] if o.job_type==df.job_type.EncrustWithGems and o.mat_index==-1 then
  list:erase(i) o:delete() out.gem_order_mended=true end end end
 local by,most,best={},0,nil
 -- 0.100.417: gems carried to the depot to be sold are no longer the jeweller's; a third of the settings were called off for them.
 local function at_depot(i) local r=dfhack.items.getGeneralRef(dfhack.items.getContainer(i) or i,df.general_ref_type.BUILDING_HOLDER) local b=r and df.building.find(r.building_id) return b and b:getType()==df.building_type.TradeDepot end
 for _,i in ipairs(items.SMALLGEM) do if not i.flags.in_job and not i.flags.forbid and not i.flags.trader and not at_depot(i) then
  local m=dfhack.matinfo.decode(i) local k=m and m:getToken() if k then by[k]=(by[k] or 0)+1 if by[k]>most then most,best=by[k],k end end end end
 -- 0.100.425: an order outlives its gems (sold, or set in something else), and the jewellers were called off for it 300 times:
 -- it is taken off the list once no such gem is left.
 local held={} for _,i in ipairs(items.SMALLGEM) do if i.flags.in_job then local m=dfhack.matinfo.decode(i) if m then held[m:getToken()]=true end end end
 if p.act then for i=#list-1,0,-1 do local o=list[i] if o.job_type==df.job_type.EncrustWithGems and o.mat_index~=-1 then
  local m=dfhack.matinfo.decode(o.mat_type,o.mat_index) local k=m and m:getToken()
  if k and not by[k] and not held[k] then list:erase(i) o:delete() out.gem_orders_spent=(out.gem_orders_spent or 0)+1 end end end end
 local open=false for _,o in ipairs(list) do if o.job_type==df.job_type.EncrustWithGems and o.mat_index~=-1 and o.amount_left>0 then open=true end end
 if shops.Jewelers and cut>=10 and best and most>=4 and not open then
  queue('gem setting',{job='EncrustWithGems',amount_total=math.min(4,most-2),material=best,item_category={cut%2==0 and 'finished_goods' or 'furniture'}}) end
end
-- 0.100.326: musical instruments and toys (owner 2026-12-21 10:06 "implement everything that is left"; and 2026-12-17:
-- twenty of every thing that can be made). DF 53 has no instrument job: each instrument is a custom reaction
-- (MAKE_<instrument>) with its pieces made first; DFHack's `instruments order` queues the pieces and the assembly.
-- Only handheld instruments of the civilisation whose pieces need none of what the fort lacks (sand, clay) are made,
-- in turn, two at a time while fewer than twenty are in store. Toys: a wooden toy of each kind the civilisation knows,
-- in turn, two at a time while fewer than twenty.
local instruments=count(items.INSTRUMENT)
out.have.instruments=instruments
local inst_waiting=false
for _,o in ipairs(df.global.world.manager_orders.all) do
 if o.amount_left>0 and (o.reaction_name or ''):find('^MAKE_ENT') then inst_waiting=true end
end
if instruments<20 and not inst_waiting and shops.Craftsdwarfs then
 local ok,text=pcall(dfhack.run_command_silent,'instruments','list')
 local names={}
 if ok and text then
  for head,body in (text..'\n\n'):gmatch('([^\n]+)\n(.-)\n\n') do
   local name=head:match('^(%S+) %(handheld')
   local all=head..'\n'..body
   if name and not all:find('sand') and not all:find('clay') then table.insert(names,name) end
  end
 end
 out.have.instrument_kinds=#names
 if #names>0 then
  local mem=rawget(_G,'claude_instrument_turn') or 0
  local name=names[mem%#names+1]
  rawset(_G,'claude_instrument_turn',mem+1)
  if not p.act then table.insert(out.queued,'instrument '..name..' (look only)')
  elseif pcall(dfhack.run_command_silent,'instruments','order',name,'2','-q') then table.insert(out.queued,'2 instruments ('..name..')') end
 end
end
local toys=count(items.TOY)
out.have.toys=toys
-- 0.100.335: toys are made by direct job now (fortress_stocks 'toy'): work orders were never turned into jobs here.
if false and toys<20 and shops.Craftsdwarfs and not waiting('MakeToy') then
 local ent=df.historical_entity.find(df.global.plotinfo.group_id)
 local kinds={}
 for _,id in ipairs(ent and ent.resources.toy_type or {}) do local d=df.itemdef_toyst.find(id) if d then table.insert(kinds,d.id) end end
 if #kinds>0 then
  local mem=rawget(_G,'claude_toy_turn') or 0
  rawset(_G,'claude_toy_turn',mem+1)
  local kind=kinds[mem%#kinds+1]
  queue('toys ('..kind:gsub('ITEM_TOY_',''):lower()..')',{job='MakeToy',item_subtype=kind,material_category={'wood'},amount_total=2})
 end
end
-- 0.100.328: pottery. Clay is dug at the clay collection zone (lua/clayzone.lua lays one on clay soil under the roof)
-- while fewer than ten clays are in store; at the kiln, clay crafts while fewer than twenty, and two clay hives for the
-- bees to come. Fuel for the kiln is the smelters' (charcoal), already kept.
local function reaction_waiting(code)
 for _,o in ipairs(df.global.world.manager_orders.all) do
  if o.amount_left>0 and o.reaction_name==code then return true end
 end
 return false
end
local clayzone=false
for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do if b.type==df.civzone_type.ClayCollection then clayzone=true end end
local clays=count(items.BOULDER,function(i) return token(i):find('CLAY')~=nil and not token(i):find('CLAYSTONE') end)
local claycrafts=0
for _,k in ipairs({'FIGURINE','AMULET','SCEPTER','CROWN','RING','EARRING','BRACELET','TOTEM'}) do
 if items[k] then claycrafts=claycrafts+count(items[k],function(i) local m=dfhack.matinfo.decode(i) return m and m.material and (m.material.id or ''):find('CERAMIC')~=nil end) end
end
local hives=count(items.TOOL,function(i) local d=dfhack.items.getSubtypeDef(i:getType(),i:getSubtype()) return d and d.id=='ITEM_TOOL_HIVE' end)
out.have.clay,out.have.clay_crafts,out.have.hives,out.have.clay_zone=clays,claycrafts,hives,clayzone
if clayzone and clays<keep and not waiting('CollectClay') then queue('clay dug',{job='CollectClay',amount_total=2}) end
if shops.Kiln and clays>=1 then
 if claycrafts<20 and not reaction_waiting('MAKE_CLAY_CRAFTS') then queue('clay crafts',{job='CustomReaction',reaction='MAKE_CLAY_CRAFTS',amount_total=2}) end
 if hives<2 and not reaction_waiting('MAKE_CLAY_HIVE') then queue('a clay hive',{job='CustomReaction',reaction='MAKE_CLAY_HIVE',amount_total=1}) end
end
print('CHAINS_RESULT:'..json.encode(out))
