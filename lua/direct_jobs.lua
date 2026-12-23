-- Jobs placed straight into a workshop's queue, the way "Add task" does in the
-- game, so survival work never waits for work orders and a manager.
-- `p`: save, site, want = {name = count, ...}. Returns what exists and what was added.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local W=df.workshop_type
local RECIPES={
 table={ws=W.Carpenters,job='ConstructTable',item='WOOD',category='wood'},
 bed={ws=W.Carpenters,job='ConstructBed',item='WOOD',category='wood'},
 chair={ws=W.Carpenters,job='ConstructThrone',item='WOOD',category='wood'},
 door={ws=W.Carpenters,job='ConstructDoor',item='WOOD',category='wood'},
 bucket={ws=W.Carpenters,job='MakeBucket',item='WOOD',category='wood'},
 barrel={ws=W.Carpenters,job='MakeBarrel',item='WOOD',category='wood'},
 wood_block={ws=W.Carpenters,job='ConstructBlocks',item='WOOD',category='wood'},
 -- Stone blocks (0.100.66; production chain 'stone blocks'): masons cut boulders into blocks for
 -- walls, floors and stairs, so constructions use the quarry's stone and not the woodcutters' logs.
 stone_block={ws=W.Masons,job='ConstructBlocks',item='BOULDER',hard=true},
 crafts={ws=W.Craftsdwarfs,job='MakeCrafts',item='WOOD',category='wood'},
 -- Stone goblets: 121 dwarves at once were unhappy drinking without a cup (moods, year 260).
 goblet={ws=W.Craftsdwarfs,job='MakeGoblet',item='BOULDER'},
 -- Great works (0.69.0): statues, memorial slabs, weapon racks and armour stands of stone.
 statue={ws=W.Masons,job='ConstructStatue',item='BOULDER',hard=true},
 slab={ws=W.Masons,job='ConstructSlab',item='BOULDER',hard=true},
 weaponrack={ws=W.Masons,job='ConstructWeaponRack',item='BOULDER',hard=true},
 armorstand={ws=W.Masons,job='ConstructArmorStand',item='BOULDER',hard=true},
 bin={ws=W.Carpenters,job='ConstructBin',item='WOOD',category='wood'},
 -- Wheelbarrows (0.100.179): ten always ready for the stone stores; of wood, the fort's most plentiful stuff for them.
 wheelbarrow={ws=W.Carpenters,job='MakeTool',tool='ITEM_TOOL_WHEELBARROW',item='WOOD',category='wood'},
 chest={ws=W.Carpenters,job='ConstructChest',item='WOOD',category='wood'},
 cabinet={ws=W.Carpenters,job='ConstructCabinet',item='WOOD',category='wood'},
 hatch={ws=W.Carpenters,job='ConstructHatchCover',item='WOOD',category='wood'},
 coffin={ws=W.Carpenters,job='ConstructCoffin',item='WOOD',category='wood'},
 mechanism={ws=W.Mechanics,job='ConstructMechanisms',item='BOULDER',hard=true},
 quern={ws=W.Masons,job='ConstructQuern',item='BOULDER',hard=true},
 -- Books (0.77.0): stone bookcases for the libraries; paper from pig tails (slurry at the
 -- quern, pressed at the screw press), quires at the craftsdwarf's for the scholars to write on.
 bookcase={ws=W.Masons,job='MakeTool',tool='ITEM_TOOL_BOOKCASE',item='BOULDER',hard=true},
 -- The hospital (0.80.0): crutches and splints of wood, for the wounded who wait for them.
 crutch={ws=W.Carpenters,job='ConstructCrutch',item='WOOD',category='wood'},
 -- Cooking (0.89.0): an easy meal of two cookable ingredients at the kitchen, made the
 -- way the kitchen's own task list makes it (the fort had never cooked a meal).
 meal={ws=W.Kitchen,job='PrepareMeal',meal=2},
 splint={ws=W.Carpenters,job='ConstructSplint',item='WOOD',category='wood'},
 -- Waterskins (0.100.0; the owner: "some kind of waterskin for 50% of the dwarves"): leather, at the leatherworks.
 flask={ws=W.Leatherworks,job='MakeFlask',item='SKIN_TANNED',category='leather'},
 slurry={ws=W.Quern,reaction='MAKE_SLURRY_FROM_PLANT'},
 paper={ws=W.Custom,custom='SCREW_PRESS',reaction='PRESS_PLANT_PAPER'},  -- The screw press is a custom workshop.
 quire={ws=W.Craftsdwarfs,reaction='MAKE_QUIRE'},
 -- Doors, chests and cabinets of stone: the carpenter alone cannot furnish forty bedrooms.
 stone_door={ws=W.Masons,job='ConstructDoor',item='BOULDER',hard=true},
 stone_chest={ws=W.Masons,job='ConstructChest',item='BOULDER',hard=true},
 stone_cabinet={ws=W.Masons,job='ConstructCabinet',item='BOULDER',hard=true},
 stone_coffin={ws=W.Masons,job='ConstructCoffin',item='BOULDER',hard=true},
 stone_crafts={ws=W.Craftsdwarfs,job='MakeCrafts',item='BOULDER'},  -- Stone trinkets (0.91.0): logs are kept for furniture.
 -- 0.100.195: clothes, rope and bags of silk. The job's 'cloth' category means plant cloth only, and the fort's cloth
 -- is silk from the webs: every cloth job was cancelled ("Needs cloth"), 30 to 40 times each; plant cloth is kept for moods.
 rope={ws=W.Clothiers,job='MakeChain',item='CLOTH',category='silk',flex=true},
 charcoal={furnace='WoodFurnace',job='MakeCharcoal',item='WOOD'},
 brew_plants={ws=W.Still,reaction='BREW_DRINK_FROM_PLANT',vary='PLANT'},
 brew_growths={ws=W.Still,reaction='BREW_DRINK_FROM_PLANT_GROWTH',vary='PLANT_GROWTH'},
 -- Clothing (0.100.43; the production chains, owner 2026-12-09 23:49): thread came from the
 -- webs and the looms wove it (7,598 thread, 1,230 silk cloth), but no clothes were made:
 -- 15 worn items tattered and four dwarves lacked a shirt or trousers. Dwarves change into
 -- spare clothes from the stockpiles, so a few of each kind are kept made at the clothier's.
 shirt={ws=W.Clothiers,job='MakeArmor',item='CLOTH',category='silk',flex=true,def='armor',defid='ITEM_ARMOR_SHIRT',worn='ARMOR'},
 cloak={ws=W.Clothiers,job='MakeArmor',item='CLOTH',category='silk',flex=true,def='armor',defid='ITEM_ARMOR_CLOAK',worn='ARMOR'},
 trousers={ws=W.Clothiers,job='MakePants',item='CLOTH',category='silk',flex=true,def='pants',defid='ITEM_PANTS_PANTS',worn='PANTS'},
 socks={ws=W.Clothiers,job='MakeShoes',item='CLOTH',category='silk',flex=true,def='shoes',defid='ITEM_SHOES_SOCKS',worn='SHOES'},
 shoes={ws=W.Clothiers,job='MakeShoes',item='CLOTH',category='silk',flex=true,def='shoes',defid='ITEM_SHOES_SHOES',worn='SHOES'},
 -- Soap for the hospital (0.100.51; production chain 3): fat rendered to tallow at the kitchen,
 -- then lye and tallow made into soap at the soap maker's (reactions in the raws, checked in play).
 render_fat={ws=W.Kitchen,reaction='RENDER_FAT'},
 -- Crossbows and wooden bolts at the bowyer's (0.100.63; production chain 4): the fort had two
 -- crossbows and 62 silver bolts, and never made any.
 crossbow={ws=W.Bowyers,job='MakeWeapon',item='WOOD',category='wood',def='weapons',defid='ITEM_WEAPON_CROSSBOW'},
 bolts={ws=W.Bowyers,job='MakeAmmo',item='WOOD',category='wood',def='ammo',defid='ITEM_AMMO_BOLTS'},
 soap={ws=W.Custom,custom='SOAP_MAKER',reaction='MAKE_SOAP_FROM_TALLOW'},
 -- Silk cloth woven from the webs' silk thread (0.100.168): the clothiers had used up all but two cloths and the looms
 -- stood idle with 9,037 silk thread; a possessed mood waited on silk cloth.
 weave_silk={ws=W.Loom,job='WeaveCloth',category='silk',items={{item='THREAD',quantity=15000,min_dimension=15000,flags2={'silk'}}}},
 -- Plant thread and cloth for a mood (0.100.190): thread plants made into thread at the farmers' workshop, woven at the loom.
 process_thread={ws=W.Farmers,job='ProcessPlants',items={{item='PLANT',quantity=1,flags1={'processable','unrotten'}}}},
 weave_plant={ws=W.Loom,job='WeaveCloth',category='plant',items={{item='THREAD',quantity=15000,min_dimension=15000,flags2={'plant'}}}},
 -- Twenty of everything the fort can make (0.100.192; owner 2026-12-17 08:13: "make sure we produce at least 20 of
 -- every type of thing that can be produced"): stone where stone will do, wood, cloth and leather where it must.
 stone_table={ws=W.Masons,job='ConstructTable',item='BOULDER',hard=true},
 stone_chair={ws=W.Masons,job='ConstructThrone',item='BOULDER',hard=true},
 stone_hatch={ws=W.Masons,job='ConstructHatchCover',item='BOULDER',hard=true},
 floodgate={ws=W.Masons,job='ConstructFloodgate',item='BOULDER',hard=true},
 grate={ws=W.Masons,job='ConstructGrate',item='BOULDER',hard=true},
 millstone={ws=W.Masons,job='ConstructMillstone',item='BOULDER',hard=true},
 altar={ws=W.Masons,job='MakeTool',tool='ITEM_TOOL_ALTAR',item='BOULDER',hard=true},
 pedestal={ws=W.Masons,job='MakeTool',tool='ITEM_TOOL_PEDESTAL',item='BOULDER',hard=true},
 large_pot={ws=W.Craftsdwarfs,job='MakeTool',tool='ITEM_TOOL_LARGE_POT',item='BOULDER'},
 nest_box={ws=W.Craftsdwarfs,job='MakeTool',tool='ITEM_TOOL_NEST_BOX',item='BOULDER'},
 hive={ws=W.Craftsdwarfs,job='MakeTool',tool='ITEM_TOOL_HIVE',item='BOULDER'},  -- 0.100.363: beekeeping (stone hives)
 -- 0.100.335: toys straight into the craftsdwarf's queue (work orders were never turned into jobs: the manager did not
 -- run them), a wooden toy boat each.
 toy={ws=W.Craftsdwarfs,job='MakeToy',item='WOOD',category='wood',def='toys',defid='ITEM_TOY_BOAT'},
 scroll_rollers={ws=W.Craftsdwarfs,job='MakeTool',tool='ITEM_TOOL_SCROLL_ROLLERS',item='BOULDER'},
 jug={ws=W.Carpenters,job='MakeTool',tool='ITEM_TOOL_JUG',item='WOOD',category='wood'},
 minecart={ws=W.Carpenters,job='MakeTool',tool='ITEM_TOOL_MINECART',item='WOOD',category='wood'},
 cage={ws=W.Carpenters,job='MakeCage',item='WOOD',category='wood'},
 bag={ws=W.Clothiers,job='ConstructBag',item='CLOTH',category='silk',flex=true},
 backpack={ws=W.Leatherworks,job='MakeBackpack',item='SKIN_TANNED',category='leather'},
 quiver={ws=W.Leatherworks,job='MakeQuiver',item='SKIN_TANNED',category='leather'},
 -- A screw pump's corkscrew (0.100.145): an enormous wooden corkscrew at the carpenter's.
 corkscrew={ws=W.Carpenters,job='MakeTrapComponent',item='WOOD',category='wood',def='trapcomps',defid='ITEM_TRAPCOMP_ENORMOUSCORKSCREW'},
 -- A traction bench for each hospital (0.100.215): at the mechanic's, from a table, a mechanism and a chain or rope.
 traction_bench={ws=W.Mechanics,job='ConstructTractionBench',items={{item='TABLE',quantity=1},{item='TRAPPARTS',quantity=1},{item='CHAIN',quantity=1}}},
}
-- Metal and gems. Iron: charcoal from logs, ore smelted to bars (one fuel
-- each), then the forge (one fuel each): a battle axe, shield, helm, mail
-- shirt, breastplate, greaves, gauntlets and high boots for each squad member.
local function inorganic(id) local mi=dfhack.matinfo.find('INORGANIC:'..id) if mi then return mi.index,mi.inorganic end end
local IRON=inorganic('IRON')
local function subtype(list,id) for i,d in ipairs(list) do if d.id==id then return i end end end
local defs=df.global.world.raws.itemdefs
for _,r in pairs(RECIPES) do if r.tool then r.sub=subtype(defs.tools,r.tool) end end
for _,r in pairs(RECIPES) do if r.def then r.sub=subtype(defs[r.def],r.defid) end end
local KIT={
 iron_battle_axe={job='MakeWeapon',sub=subtype(defs.weapons,'ITEM_WEAPON_AXE_BATTLE'),bars=1,kind='WEAPON'},
 iron_shield={job='MakeShield',sub=subtype(defs.shields,'ITEM_SHIELD_SHIELD'),bars=1,kind='SHIELD'},
 iron_helm={job='MakeHelm',sub=subtype(defs.helms,'ITEM_HELM_HELM'),bars=1,kind='HELM'},
 iron_mail_shirt={job='MakeArmor',sub=subtype(defs.armor,'ITEM_ARMOR_MAIL_SHIRT'),bars=2,kind='ARMOR'},
 iron_breastplate={job='MakeArmor',sub=subtype(defs.armor,'ITEM_ARMOR_BREASTPLATE'),bars=3,kind='ARMOR'},
 iron_greaves={job='MakePants',sub=subtype(defs.pants,'ITEM_PANTS_GREAVES'),bars=2,kind='PANTS'},
 iron_gauntlets={job='MakeGloves',sub=subtype(defs.gloves,'ITEM_GLOVES_GAUNTLETS'),bars=1,kind='GLOVES'},
 iron_high_boots={job='MakeShoes',sub=subtype(defs.shoes,'ITEM_SHOES_BOOTS'),bars=1,kind='SHOES'},
}
local BRONZE=inorganic('BRONZE')
local STEEL=inorganic('STEEL')   -- 0.100.311
for name,k in pairs(KIT) do
 RECIPES[name]={ws=W.MetalsmithsForge,job=k.job,sub=k.sub,mat=IRON,fuel=true,
  items={{item='BAR',mat_type=0,mat_index=IRON,quantity=150*k.bars,min_dimension=150}}}
 -- 0.100.311: the same piece in steel, the best the forge can make, while steel bars are in store.
 if STEEL and STEEL>=0 then
  RECIPES['steel'..name:sub(5)]={ws=W.MetalsmithsForge,job=k.job,sub=k.sub,mat=STEEL,fuel=true,
   items={{item='BAR',mat_type=0,mat_index=STEEL,quantity=150*k.bars,min_dimension=150}}}
 end
 -- 0.100.270: the same piece in bronze, when iron runs short.
 if BRONZE and BRONZE>=0 then
  RECIPES['bronze'..name:sub(5)]={ws=W.MetalsmithsForge,job=k.job,sub=k.sub,mat=BRONZE,fuel=true,
   items={{item='BAR',mat_type=0,mat_index=BRONZE,quantity=150*k.bars,min_dimension=150}}}
 end
end
-- Iron chains for the jail's restraints (0.70.0).
RECIPES.iron_chain={ws=W.MetalsmithsForge,job='MakeChain',mat=IRON,fuel=true,
 items={{item='BAR',mat_type=0,mat_index=IRON,quantity=150,min_dimension=150}}}
-- An iron anvil for each forge that waits for one (0.100.138).
RECIPES.iron_anvil={ws=W.MetalsmithsForge,job='ForgeAnvil',mat=IRON,fuel=true,
 items={{item='BAR',mat_type=0,mat_index=IRON,quantity=150,min_dimension=150}}}
-- A screw pump's pipe section (0.100.145): of iron, at the forge.
RECIPES.iron_pipe={ws=W.MetalsmithsForge,job='MakePipeSection',mat=IRON,fuel=true,
 items={{item='BAR',mat_type=0,mat_index=IRON,quantity=150,min_dimension=150}}}
-- An iron pick for each new miner: digging has to keep pace with the dwarves.
local PICK=subtype(defs.weapons,'ITEM_WEAPON_PICK')
RECIPES.iron_pick={ws=W.MetalsmithsForge,job='MakeWeapon',sub=PICK,mat=IRON,fuel=true,
 items={{item='BAR',mat_type=0,mat_index=IRON,quantity=150,min_dimension=150}}}
local function free(i)
 local f=i.flags
 return not (f.in_job or f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.on_fire or f.hostile)
end
-- The leaders' favourite stone (the fort's character, 0.69.0): statues and
-- memorial slabs are made of it while free boulders of it exist.
if p.favourite_stone then
 local found=dfhack.matinfo.find(p.favourite_stone)
 if found and found.inorganic then
  local n=0
  for _,i in ipairs(df.global.world.items.other.BOULDER) do
   if free(i) and not i.flags.in_building and i.mat_type==0 and i.mat_index==found.index then n=n+1 end
  end
  if n>0 then
   for _,k in ipairs({'statue','slab'}) do
    local r=RECIPES[k]
    RECIPES[k]={ws=r.ws,job=r.job,mat=found.index,mat_type=0,max=n,
     items={{item='BOULDER',mat_type=0,mat_index=found.index,quantity=1}}}
   end
  end
 end
end
-- What the metal trade has to work with: ore by kind, fuel, bars, rough gems, the kit in hand.
local metal={ores={},fuel=0,iron_bars=0,rough_gems=0,anvils=0,kit={},bars={}}
-- 0.100.227: only ore a smelter can walk to: platinum and tetrahedrite lying out of reach were set to be smelted
-- again and again ("Needs platinum nuggets").
local smelt_group
for _,f in ipairs(df.global.world.buildings.other.FURNACE_ANY) do
 if f:getSubtype()==df.furnace_type.Smelter and f:getBuildStage()==f:getMaxBuildStage() then
  smelt_group=smelt_group or dfhack.maps.getWalkableGroup(xyz2pos(f.centerx,f.centery,f.z))
 end
end
local function reachable_ore(i)
 if not smelt_group or smelt_group==0 then return true end
 local x,y,z=dfhack.items.getPosition(i)
 return x~=nil and dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==smelt_group
end
metal.flux=0   -- 0.100.311: flux stones (limestone, dolomite, calcite, chalk, marble) a smelter can reach, for steel.
for _,i in ipairs(df.global.world.items.other.BOULDER) do
 if free(i) and not i.flags.in_building and reachable_ore(i) then
  local mi=dfhack.matinfo.decode(i)
  if mi and mi.inorganic then
   for _,c in ipairs(mi.material.reaction_class) do if c.value=='FLUX' then metal.flux=metal.flux+1 break end end
  end
  if mi and mi.inorganic and mi.inorganic.id=='COAL_BITUMINOUS' then metal.coal_bituminous=(metal.coal_bituminous or 0)+1
  elseif mi and mi.inorganic and mi.inorganic.id=='LIGNITE' then metal.coal_lignite=(metal.coal_lignite or 0)+1 end
  if mi and mi.inorganic and #mi.inorganic.metal_ore.mat_index>0 then metal.ores[mi.inorganic.id]=(metal.ores[mi.inorganic.id] or 0)+1 end
 end
end
for _,i in ipairs(df.global.world.items.other.BAR) do
 if free(i) and not i.flags.in_building then
  if i.mat_type==df.builtin_mats.COAL then metal.fuel=metal.fuel+1
  elseif i.mat_type==0 and i.mat_index==IRON then metal.iron_bars=metal.iron_bars+1 end
  -- 0.100.248: every metal's bars, for the alloys (bronze, brass) made from them.
  if i.mat_type==0 then
   local mi=dfhack.matinfo.decode(i)
   if mi and mi.inorganic then metal.bars[mi.inorganic.id]=(metal.bars[mi.inorganic.id] or 0)+i:getStackSize() end
  end
 end
end
-- Alloys at a smelter from bars (0.100.248; production chain 'bronze, brass and other alloys').
RECIPES.alloy_bronze={furnace='Smelter',reaction='BRONZE_MAKING2',max=1}
-- 0.100.278: plaster powder for casts, at the kiln, from a gypsum boulder into an empty bag (MAKE_PLASTER_POWDER).
RECIPES.plaster={furnace='Kiln',reaction='MAKE_PLASTER_POWDER',max=1}
RECIPES.alloy_brass={furnace='Smelter',reaction='BRASS_MAKING2',max=1}
-- 0.100.311 (production chain 'steel'): pig iron from an iron bar, a flux stone and charcoal; steel from pig iron, an
-- iron bar, a flux stone and charcoal (the game's PIG_IRON_MAKING and STEEL_MAKING at the smelter).
-- 0.100.446: coke from coal: one bar of fuel burnt gives nine back from a boulder of bituminous coal, five from lignite.
RECIPES.coke_bituminous={furnace='Smelter',reaction='BITUMINOUS_COAL_TO_COKE',max=3}
RECIPES.coke_lignite={furnace='Smelter',reaction='LIGNITE_TO_COKE',max=3}
RECIPES.pig_iron={furnace='Smelter',reaction='PIG_IRON_MAKING',max=3}
RECIPES.steel={furnace='Smelter',reaction='STEEL_MAKING',max=3}
for _,i in ipairs(df.global.world.items.other.ROUGH) do if free(i) and not i.flags.in_building then metal.rough_gems=metal.rough_gems+1 end end
for _,i in ipairs(df.global.world.items.other.ANVIL) do if not i.flags.trader then metal.anvils=metal.anvils+1 end end
-- 0.100.138: anvils not yet in a forge, and forges planned that still wait for one (Brassvessels' overflow forge
-- waited for an anvil nobody was making).
metal.anvils_free=0;metal.forges_waiting=0
for _,i in ipairs(df.global.world.items.other.ANVIL) do
 local f=i.flags
 if not (f.trader or f.in_building or f.forbid or f.removed or f.in_job) then metal.anvils_free=metal.anvils_free+1 end
end
for _,b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 if b:getSubtype()==df.workshop_type.MetalsmithsForge and b:getBuildStage()<b:getMaxBuildStage() then metal.forges_waiting=metal.forges_waiting+1 end
end
metal.picks=0
-- Dwarves who hold the mining labour (0.95.1): each needs a pick of their own.
metal.miners=0
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do if u.status.labors.MINE then metal.miners=metal.miners+1 end end
for _,i in ipairs(df.global.world.items.other.WEAPON) do
 if not i.flags.trader and not i.flags.forbid and i:getSubtype()==PICK then metal.picks=metal.picks+1 end
end
metal.kit_steel={}
-- 0.100.451: a steel piece on a volunteer's or a civilian's belt is not the soldiers' (volunteers take any weapon they like, and
-- eight of Hallcages' 32 steel axes were theirs: six soldiers ordered into steel stood without an axe).
local promised={}   -- 0.100.457: to a volunteer or a guard, though it still lies in its bin
for _,s in ipairs(df.global.world.squads.all) do if s.alias=='Volunteers' or s.alias=='Fortress guard' then
 for _,pos in ipairs(s.positions) do for _,id in ipairs(pos.equipment.assigned_items) do promised[id]=true end end end end
local function for_soldiers(i)
 local u=dfhack.items.getHolderUnit(i)
 if not u then return not promised[i.id] end
 local s=u.military.squad_id>=0 and df.squad.find(u.military.squad_id)
 return s and s.alias~='Volunteers' and s.alias~='Fortress guard'
end
for name,k in pairs(KIT) do
 local n,s=0,0
 for _,i in ipairs(df.global.world.items.other[k.kind]) do
  if not i.flags.trader and not i.flags.forbid and i.mat_type==0 and i:getSubtype()==k.sub then n=n+1 if i.mat_index==STEEL and for_soldiers(i) then s=s+1 end end  -- any metal (0.100.270)
 end
 metal.kit[name]=n;metal.kit_steel[name]=s   -- 0.100.448
end
for id in pairs(metal.ores) do
 local index=inorganic(id)
 RECIPES['smelt_'..id]={furnace='Smelter',job='SmeltOre',mat=index,fuel=true,
  items={{item='BOULDER',mat_type=0,mat_index=index,quantity=1}}}
end
-- Glass (0.100.71; production chain 'glassmaking'): sand is gathered in bags at a sand-collection
-- zone (a CollectSand job at the glass furnace takes an empty bag), and green glass windows are
-- made from a bag of sand and fuel. A CollectSand job with an empty-container item was tried by hand
-- at 18:36 and taken: a sixth bag of white sand came in.
RECIPES.collect_sand={furnace='GlassFurnace',job='CollectSand',max=2,
 items={{item='BAG',mat_type=-1,mat_index=-1,quantity=1,flags1={'empty'}}}}
RECIPES.glass_window={furnace='GlassFurnace',job='MakeWindow',mat=-1,mat_type=df.builtin_mats.GLASS_GREEN,fuel=true,max=2,
 items={{item='NONE',vector='IN_PLAY',mat_type=-1,mat_index=-1,quantity=1,flags1={'sand_bearing'}}}}
-- A rough gem is cut as the stone it is: one job per gem at hand.
-- 0.100.238: only gems a jeweler can walk to (a rough citrine lying out of reach at 108,53,126 was set to be cut over
-- and over, 19 cancels an hour: "Needs rough citrines").
local jewel_group
for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 if w:getSubtype()==W.Jewelers and w:getBuildStage()==w:getMaxBuildStage() then
  jewel_group=jewel_group or dfhack.maps.getWalkableGroup(xyz2pos(w.centerx,w.centery,w.z))
 end
end
local function reachable_gem(i)
 if not jewel_group or jewel_group==0 then return true end
 local x,y,z=dfhack.items.getPosition(i)
 return x~=nil and dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==jewel_group
end
local gem
for _,i in ipairs(df.global.world.items.other.ROUGH) do if free(i) and not i.flags.in_building and reachable_gem(i) then gem=gem or i end end
if gem then
 local alike=0  -- No more cutting jobs than there are rough gems of this kind.
 for _,i in ipairs(df.global.world.items.other.ROUGH) do
  if free(i) and not i.flags.in_building and reachable_gem(i) and i.mat_type==gem.mat_type and i.mat_index==gem.mat_index then alike=alike+1 end
 end
 RECIPES.cut_gems={ws=W.Jewelers,job='CutGems',mat=gem.mat_index,mat_type=gem.mat_type,max=alike,
  items={{item='ROUGH',mat_type=gem.mat_type,mat_index=gem.mat_index,quantity=1}}}
end
-- A workshop of the recipe's kind; a custom one (the screw press) also by its code.
local function is_kind(w,kind,r)
 if w:getSubtype()~=kind then return false end
 if r.custom then
  local d=df.building_def.find(w:getCustomType())
  return d~=nil and d.code==r.custom
 end
 return true
end
local function shop_of(r)
 if r.furnace then return df.global.world.buildings.other.FURNACE_ANY,df.furnace_type[r.furnace] end
 return df.global.world.buildings.other.WORKSHOP_ANY,r.ws
end
local function same(job,r)
 if r.reaction then return job.job_type==df.job_type.CustomReaction and job.reaction_name==r.reaction end
 if job.job_type~=df.job_type[r.job] then return false end
 if r.sub and job.item_subtype~=r.sub then return false end
 if r.mat and (r.job=='SmeltOre' or r.ws==W.MetalsmithsForge) and job.mat_index~=r.mat then return false end  -- iron and bronze apart (0.100.270)
 return true
end
local mood_reserved=rawget(_G,'claude_mood_reserved') or {}  -- 0.100.163: kept free for a strange mood (strangemood.lua).
local function workshop(r)
 local best
 local list,kind=shop_of(r)
 for _,w in ipairs(list) do
  if is_kind(w,kind,r) and w:getBuildStage()==w:getMaxBuildStage() and not mood_reserved[w.id] then
   if not best or #w.jobs<#best.jobs then best=w end
  end
 end
 return best
end
local function reaction_named(name)
 for i,r in ipairs(df.global.world.raws.reactions.reactions) do if r.code==name then return r,i end end
end
local function job_items_from_reaction(job,reaction,index)
 for ri,rg in ipairs(reaction.reagents) do
  if df.reaction_reagent_itemst:is_instance(rg) then
   local ji=df.job_item:new()
   for _,f in ipairs({'item_type','item_subtype','mat_type','mat_index','quantity','metal_ore','min_dimension','has_tool_use'}) do
    ji[f]=rg[f]
   end
   ji.flags1:assign(rg.flags1);ji.flags2:assign(rg.flags2);ji.flags3:assign(rg.flags3)
   ji.has_material_reaction_product=rg.has_material_reaction_product
   ji.reaction_class=rg.reaction_class
   ji.reagent_index=ri;ji.reaction_id=index
   job.job_items.elements:insert('#',ji)
  end
 end
end
-- Drink of many kinds (0.97.2): 2,292 of 2,314 drinks were dwarven wine, and dwarves
-- tire of the same booze. Each brewing job names the plant to brew: the one whose
-- drink the fort has least of, among those lying ready.
local drinks_of={}
for _,i in ipairs(df.global.world.items.other.DRINK) do
 local m=dfhack.matinfo.decode(i)
 if m and m.plant then drinks_of[m.plant.id]=(drinks_of[m.plant.id] or 0)+i:getStackSize() end
end
local function brewable(i)
 local m=dfhack.matinfo.decode(i)
 if not (m and m.plant and m.material) then return nil end
 for _,id in ipairs(m.material.reaction_product.id) do if id.value=='DRINK_MAT' then return m end end
 return nil
end
-- 0.100.334: only plants the dwarves can walk to count ('Brew drink from plant: Needs unrotten kaniwa' was cancelled again
-- and again: the kaniwa the job named lay where no brewer could reach it).
local brew_group
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
 if f and not f.outside then brew_group=dfhack.maps.getWalkableGroup(u.pos) break end
end
local function reachable(i)
 if not brew_group or brew_group==0 then return true end
 local x,y,z=dfhack.items.getPosition(i)
 return x~=nil and dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==brew_group
end
local function pick_brew(kind)
 local ready={}
 for _,i in ipairs(df.global.world.items.other[kind]) do
  local f=i.flags
  if not (f.forbid or f.in_job or f.trader or f.rotten or f.dump or f.garbage_collect) and reachable(i) then
   local m=brewable(i)
   if m then
    local r=ready[m.plant.id] or {count=0,mat_type=i:getMaterial(),mat_index=i:getMaterialIndex(),plant=m.plant.id}
    r.count=r.count+i:getStackSize();ready[m.plant.id]=r
   end
  end
 end
 local best
 for id,r in pairs(ready) do
  if r.count>=5 then
   local d=drinks_of[id] or 0
   if not best or d<(drinks_of[best.plant] or 0) or (d==(drinks_of[best.plant] or 0) and r.count>best.count) then best=r end
  end
 end
 if best then drinks_of[best.plant]=(drinks_of[best.plant] or 0)+5 end  -- The next job looks to another plant.
 return best
end
-- A learning cook makes lavish meals of four things (0.100.408): more is learned, and only those grow worth calling good.
if p.want and p.want.meal_size then RECIPES.meal.meal=p.want.meal_size RECIPES.meal.now=true p.want.meal_size=nil end
local kitchens_wanted=p.want and p.want.kitchens
if p.want then p.want.kitchens=nil end
-- Plants for the cooks (0.100.31): the kitchen's own settings (the Kitchen screen's cook
-- toggle) forbade cooking every brewable plant, the game's default. The fort's only
-- cookable food was 3,808 plump helmets, so every meal job was cancelled ("Needs unrotten
-- cookable solid item") with drink at twice what was wanted. The steward says whether
-- cooking them is allowed (want.cook_plants 1 or 0); only plants fit to eat cooked are touched.
local cook_plants=p.want and p.want.cook_plants
if p.want then p.want.cook_plants=nil end
local cooking_changed=0
-- The game lays its default ban on them again every few minutes (2026-12-09 19:34, about
-- every 1,000-2,000 ticks), so this is done on every pass. An entry left banning nothing is
-- taken out of the list, as the Kitchen screen does (0.100.32: empty entries had piled up,
-- thirteen for each plant, 580 in all).
if cook_plants~=nil then
 local k=df.global.plotinfo.kitchen
 local function cookable(x)
  if k.item_types[x]~=df.item_type.PLANT then return nil end
  local m=dfhack.matinfo.decode(k.mat_types[x],k.mat_indices[x])
  return m and m.plant and m.material and m.material.flags.EDIBLE_COOKED and m
 end
 local banned={}
 for x=#k.item_types-1,0,-1 do
  local m=cookable(x)
  if m then
   local e=k.exc_types[x]
   if cook_plants==1 and e.Cook then e.Cook=false;cooking_changed=cooking_changed+1 end
   if cook_plants==0 and e.Cook then banned[k.mat_types[x]..':'..k.mat_indices[x]]=true end
   if e.whole==0 then
    k.item_types:erase(x);k.item_subtypes:erase(x);k.mat_types:erase(x);k.mat_indices:erase(x);k.exc_types:erase(x)
   end
  end
 end
 if cook_plants==0 then
  -- Forbidden again: every plant fit to eat cooked that the fort holds gets its ban back.
  for _,i in ipairs(df.global.world.items.other.PLANT) do
   local key=i:getMaterial()..':'..i:getMaterialIndex()
   local m=dfhack.matinfo.decode(i)
   if not banned[key] and m and m.plant and m.material and m.material.flags.EDIBLE_COOKED then
    banned[key]=true
    if pcall(dfhack.kitchen.addExclusion,{Cook=true},df.item_type.PLANT,-1,i:getMaterial(),i:getMaterialIndex()) then
     cooking_changed=cooking_changed+1
    end
   end
  end
 end
end
local out={jobs={},added={},missing={},metal=metal,meals=0,brewed={},unplaced={}}
-- 0.100.197: clothes, rope and bags of whichever cloth the fort has more of, plant or silk, keeping ten plant cloth
-- for moods. The webs' silk ran short (12 cloth, clothiers waiting) while the looms wove 272 plant cloth.
local cloth_choice
local item_left={}   -- 0.100.400: the same for hides, bones and logs
local stone_left   -- 0.100.391: boulders the stone workshops may still be given jobs for
local flex_budget  -- 0.100.282: spare cloth left for clothier jobs this run
local function cloth_kind()
 if cloth_choice then return cloth_choice end
 -- 0.100.229: a strange mood still waits for cloth: none is spent on clothes until it has it (strangemood.lua).
 if rawget(_G,'claude_mood_cloth') then cloth_choice='none';out.cloth_kind='none (a mood waits for cloth)';return cloth_choice end
 local plant,silk=0,0
 for _,it in ipairs(df.global.world.items.other.CLOTH) do
  if not (it.flags.forbid or it.flags.in_job or it.flags.trader) then
   local mi=dfhack.matinfo.decode(it)
   if mi and mi.material.flags.SILK then silk=silk+1 elseif mi and mi.plant then plant=plant+1 end
  end
 end
 -- 0.100.215: ten of each kept for moods (owner 07:45); with neither to spare, no clothier job is set (silk jobs
 -- with no silk at all were cancelled and set again, 53 cancels in an hour).
 local pf,sf=plant-10,silk-10
 if pf<=0 and sf<=0 then cloth_choice='none' elseif pf>sf then cloth_choice='cloth' else cloth_choice='silk' end
 out.cloth_spare={plant=math.max(0,pf),silk=math.max(0,sf)}
 out.cloth_kind=cloth_choice
 return cloth_choice
end
-- Clothes at hand (0.100.43): spare clothes of each kind, the cloth to make more, and how
-- many citizens wear tattered clothes or go without.
do
 local spare={}
 for name,r in pairs(RECIPES) do
  if r.def and r.sub and r.worn then
   local n=0
   for _,i in ipairs(df.global.world.items.other[r.worn]) do
    local f=i.flags
    if i:getSubtype()==r.sub and not (f.owned or f.in_inventory or f.forbid or f.trader or f.in_job or f.dump or f.rotten)
     and i.wear<2 then n=n+1 end
   end
   spare[name]=n
  end
 end
 local cloth=0
 for _,i in ipairs(df.global.world.items.other.CLOTH) do
  local f=i.flags
  if not (f.forbid or f.trader or f.in_job or f.owned) then cloth=cloth+i:getStackSize() end
 end
 local tattered,without=0,{ARMOR=0,PANTS=0,SHOES=0}
 for _,u in ipairs(dfhack.units.getCitizens(true)) do
  local has={}
  for _,it in ipairs(u.inventory) do
   if it.mode==df.inv_item_role_type.Worn then
    if it.item.wear>=2 then tattered=tattered+1 end
    has[df.item_type[it.item:getType()]]=true
   end
  end
  for k in pairs(without) do if not has[k] then without[k]=without[k]+1 end end
 end
 out.clothes={spare=spare,cloth=cloth,tattered=tattered,without=without}
end
-- Crossbows and bolts at hand (0.100.63).
do
 local cb,bolts=0,0
 for _,i in ipairs(df.global.world.items.other.WEAPON) do
  local d=dfhack.items.getSubtypeDef(i:getType(),i:getSubtype())
  if d and d.id=='ITEM_WEAPON_CROSSBOW' and not i.flags.forbid and not i.flags.trader then cb=cb+1 end
 end
 for _,i in ipairs(df.global.world.items.other.AMMO) do
  local d=dfhack.items.getSubtypeDef(i:getType(),i:getSubtype())
  if d and d.id=='ITEM_AMMO_BOLTS' and not i.flags.forbid and not i.flags.trader then bolts=bolts+i:getStackSize() end
 end
 out.ranged={crossbows=cb,bolts=bolts}
end
-- Blocks at hand by kind (0.100.66): stone blocks kept apart from wooden ones.
do
 local stone,wood=0,0
 for _,i in ipairs(df.global.world.items.other.BLOCKS) do
  if not i.flags.forbid and not i.flags.trader and not i.flags.construction and not i.flags.in_job then
   local m=dfhack.matinfo.decode(i)
   if m and m.mode=='inorganic' then stone=stone+i:getStackSize() else wood=wood+i:getStackSize() end
  end
 end
 out.blocks={stone=stone,wood=wood}
end
-- Fat and tallow are kept from the kitchens' pots (0.100.55): the first slaughtered pig's tallow
-- went into two meals before any soap was made. As the player does in the kitchen's settings, each
-- of the fort's livestock kinds' fat and tallow is marked not to be cooked.
do
 local kinds={}
 for _,u in ipairs(df.global.world.units.active) do
  if dfhack.units.isActive(u) and dfhack.units.isTame(u) and dfhack.units.isFortControlled(u) and dfhack.units.isAnimal(u) then
   local r=df.creature_raw.find(u.race); if r then kinds[r.creature_id]=true end
  end
 end
 local kept=0
 for id in pairs(kinds) do
  for _,part in ipairs({'FAT','TALLOW'}) do
   local m=dfhack.matinfo.find('CREATURE:'..id..':'..part)
   if m and pcall(dfhack.kitchen.addExclusion,{Cook=true},df.item_type.GLOB,-1,m.type,m.index) then kept=kept+1 end
  end
 end
 out.fat_kept_from_cooking=kept
end
-- Glass at hand (0.100.71): bags of sand, empty bags, green glass windows not yet set in place, and
-- the sand-collection zones; a zone is made on the nearest revealed sand floor the furnace's
-- workers can walk to, when sand is wanted and there is none.
do
 local sand,bags,windows,zones=0,0,0,0
 for _,i in ipairs(df.global.world.items.other.POWDER_MISC) do
  local m=dfhack.matinfo.decode(i)
  if m and m.mode=='inorganic' and m.inorganic.id:find('SAND') and not i.flags.forbid and not i.flags.in_job then sand=sand+1 end
 end
 for _,i in ipairs(df.global.world.items.other.BAG) do
  if free(i) and #dfhack.items.getContainedItems(i)==0 then bags=bags+1 end
 end
 for _,i in ipairs(df.global.world.items.other.WINDOW) do if free(i) and not i.flags.in_building then windows=windows+1 end end
 -- 0.100.220: only an active zone serves ("Need valid, active sand collection zone", 30 cancels an hour): one gone
 -- inactive is set active again.
 -- 0.100.223: and only a zone on bare sand: grass grew over the one at 93,94,149 (loamy sand under a grass floor) and
 -- every CollectSand job failed. Such a zone is removed, so a new one is laid on bare sand below.
 -- 0.100.228: and at least SAND_BARE of them (grass grew over all but one tile of the 5x5 zone in two hours, and the
 -- one left would not serve).
 local SAND_BARE=5
 local function bare_count(x1,y1,x2,y2,z)
  local n=0
  for x=x1,x2 do for y=y1,y2 do
   local pos=xyz2pos(x,y,z)
   local tt=dfhack.maps.getTileType(pos)
   local a=tt and df.tiletype.attrs[tt]
   -- 0.100.445: a ploughed field is soil too, but no sand is dug from it: Hallcages' zone lay on its farm, and every pair of
   -- hands sent there came back ("Need valid, active sand collection zone").
   if a and a.shape==df.tiletype_shape.FLOOR and a.material==df.tiletype_material.SOIL
     and not df.tiletype[tt]:find('Furrowed') and not dfhack.buildings.findAtTile(pos) then
    local blk=dfhack.maps.getTileBlock(pos)
    local d=blk.designation[x%16][y%16]
    local ok,id=pcall(function()
     local biome=dfhack.maps.getRegionBiome(dfhack.maps.getTileBiomeRgn(pos))
     return df.inorganic_raw.find(df.world_geo_biome.find(biome.geo_index).layers[d.geolayer_index].mat_index).id end)
    if ok and id and id:find('SAND') then n=n+1 end
   end
  end end
  return n
 end
 local function bare_sand(b)
  if bare_count(b.x1,b.y1,b.x2,b.y2,b.z)>=SAND_BARE then return true end
  do return false end
  for x=b.x1,b.x2 do for y=b.y1,b.y2 do
   local pos=xyz2pos(x,y,b.z)
   local tt=dfhack.maps.getTileType(pos)
   local a=tt and df.tiletype.attrs[tt]
   if a and a.shape==df.tiletype_shape.FLOOR and a.material==df.tiletype_material.SOIL then
    local blk=dfhack.maps.getTileBlock(pos)
    local d=blk.designation[x%16][y%16]
    local ok,id=pcall(function()
     local biome=dfhack.maps.getRegionBiome(dfhack.maps.getTileBiomeRgn(pos))
     return df.inorganic_raw.find(df.world_geo_biome.find(biome.geo_index).layers[d.geolayer_index].mat_index).id end)
    if ok and id and id:find('SAND') then return true end
   end
  end end
  return false
 end
 local stale={}
 for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
  if b.type==df.civzone_type.SandCollection then
   if not bare_sand(b) then table.insert(stale,b)
   else
    if not b.spec_sub_flag.active then b.spec_sub_flag.active=true;out.sand_zone_activated=(out.sand_zone_activated or 0)+1 end
    zones=zones+1
   end
  end
 end
 for _,b in ipairs(stale) do
  out.sand_zone_removed=out.sand_zone_removed or {}
  table.insert(out.sand_zone_removed,{b.x1,b.y1,b.z})
  dfhack.buildings.deconstruct(b)
 end
 if zones==0 and (p.want or {}).collect_sand then
  local gf
  for _,f in ipairs(df.global.world.buildings.other.FURNACE_ANY) do
   if f:getSubtype()==df.furnace_type.GlassFurnace and f:getBuildStage()==f:getMaxBuildStage() then gf=gf or f end
  end
  local group=gf and dfhack.maps.getWalkableGroup(xyz2pos(gf.centerx,gf.centery,gf.z))
  local best,bd
  -- 0.100.288: the search for sand walks every tile of the map with a biome lookup each; with no sand to be found it
  -- ran on every supply pass and held the game still for up to half a minute every couple of minutes (owner,
  -- 2026-12-20 10:53: "the game seems to be stalling every couple of seconds"). It now runs at most once in five game
  -- days while nothing is found.
  local now=df.global.cur_year*403200+df.global.cur_year_tick
  local last=rawget(_G,'claude_sand_search')
  -- 0.100.305: the five days were under seven minutes of play, and as the deep grids opened more of the map the walk
  -- took two minutes, the game frozen the whole time, every nine minutes (owner 2026-12-20 22:38: "the game is still
  -- stalling a lot"). Now a fruitless search rests a season, and the walk goes a slice at a time (under half a second a
  -- pass, from where it stopped) until the whole map has been looked at.
  if last and not last.found and now-last.at>=0 and now-last.at<100800 then
   group=nil;out.sand_search='skipped (none found lately)'
  end
  local scan
  if group then
   scan=rawget(_G,'claude_sand_scan')
   if not scan or scan.group~=group then scan={i=0,group=group} rawset(_G,'claude_sand_scan',scan) end
   best,bd=scan.best,scan.bd
   local blocks=df.global.world.map.map_blocks
   local t0=os.clock()
   while scan.i<#blocks and os.clock()-t0<0.4 do
    local blk=blocks[scan.i];scan.i=scan.i+1
    for x=0,15 do for y=0,15 do
     local d=blk.designation[x][y]
     local a=df.tiletype.attrs[blk.tiletype[x][y]]
     if not d.hidden and a.shape==df.tiletype_shape.FLOOR and a.material==df.tiletype_material.SOIL then
      local pos=xyz2pos(blk.map_pos.x+x,blk.map_pos.y+y,blk.map_pos.z)
      local ok,id=pcall(function()
       local biome=dfhack.maps.getRegionBiome(dfhack.maps.getTileBiomeRgn(pos))
       return df.inorganic_raw.find(df.world_geo_biome.find(biome.geo_index).layers[d.geolayer_index].mat_index).id end)
      if ok and id and id:find('SAND') and dfhack.maps.getWalkableGroup(pos)==group
        and bare_count(pos.x-2,pos.y-2,pos.x+2,pos.y+2,pos.z)>=SAND_BARE then   -- 0.100.228: room for a zone that lasts
       local dist=math.abs(pos.x-gf.centerx)+math.abs(pos.y-gf.centery)+3*math.abs(pos.z-gf.z)
       if not bd or dist<bd then best,bd={x=pos.x,y=pos.y,z=pos.z},dist end
      end
     end
    end end
   end
   scan.best,scan.bd=best,bd
   out.sand_scan={looked=scan.i,of=#blocks}
   if scan.i<#blocks then best=nil   -- Not through the map yet: go on from here next pass.
   else rawset(_G,'claude_sand_scan',nil);rawset(_G,'claude_sand_search',{at=now,found=best~=nil}) end
  end
  if best then
   -- 0.100.226: a 5x5 zone round the sand found, so grass growing over one tile does not leave it without sand
   -- (two one-tile zones were grown over within an hour).
   local zp=xyz2pos(best.x-2,best.y-2,best.z)
   local bld=dfhack.buildings.constructBuilding{type=df.building_type.Civzone,subtype=df.civzone_type.SandCollection,
    abstract=true,pos=zp,width=5,height=5,fields={assigned_unit_id=-1}}
   if not bld then
    bld=dfhack.buildings.constructBuilding{type=df.building_type.Civzone,subtype=df.civzone_type.SandCollection,
     abstract=true,pos=best,width=1,height=1,fields={assigned_unit_id=-1}}
   end
   if bld then bld.spec_sub_flag.active=true;zones=1;out.sand_zone_made={best.x,best.y,best.z} end
  end
 end
 out.glass={sand=sand,bags=bags,windows=windows,zones=zones}
end
-- Soap and what makes it (0.100.51): soap bars, tallow and fat (globs), lye (in buckets or barrels).
do
 local soap,tallow,fat,lye=0,0,0,0
 local function free(i) local f=i.flags return not (f.forbid or f.trader or f.in_job or f.owned or f.dump or f.rotten or f.garbage_collect) end
 local function token(i) local m=dfhack.matinfo.decode(i) return m and m:getToken() or '' end
 for _,i in ipairs(df.global.world.items.other.BAR) do if free(i) and token(i):find('SOAP') then soap=soap+1 end end
 for _,i in ipairs(df.global.world.items.other.GLOB) do
  if free(i) then local t=token(i)
   -- Whole globs only (0.100.76): RENDER_FAT and the soap reactions take 150 of a glob, and a dyer
   -- cancelled 'Render fat: Needs 150 unrotten fat renderable glob' on 11 December over a smaller one.
   local whole=(i.dimension or 0)>=150
   if t:find(':TALLOW$') and whole then tallow=tallow+1 elseif t:find(':FAT$') and whole then fat=fat+1 end
  end
 end
 pcall(function()
  for _,i in ipairs(df.global.world.items.other.LIQUID_MISC) do if free(i) and token(i):find('LYE') then lye=lye+1 end end
 end)
 out.soap={soap=soap,tallow=tallow,fat=fat,lye=lye}
end
if cook_plants~=nil then out.cook_plants=cook_plants;out.cooking_changed=cooking_changed end
-- How varied the drink is, and which other plants lie ready to brew (0.97.2).
do
 local total,top,topid=0,0,nil
 for id,n in pairs(drinks_of) do total=total+n;if n>top then top,topid=n,id end end
 local others={}
 for _,kind in ipairs({'PLANT','PLANT_GROWTH'}) do
  for _,i in ipairs(df.global.world.items.other[kind]) do
   local f=i.flags
   if not (f.forbid or f.in_job or f.trader or f.rotten) then
    local m=brewable(i)
    if m and m.plant.id~=topid then others[m.plant.id]=(others[m.plant.id] or 0)+i:getStackSize() end
   end
  end
 end
 local alt=0 for _,n in pairs(others) do if n>=5 then alt=alt+1 end end
 out.variety={kinds=0,top=topid,top_share=total>0 and top/total or 0,alternatives=alt}
 for _ in pairs(drinks_of) do out.variety.kinds=out.variety.kinds+1 end
end
for _,i in ipairs(df.global.world.items.other.FOOD) do
 if not (i.flags.trader or i.flags.forbid or i.flags.rotten) then out.meals=out.meals+i:getStackSize() end
end
-- A workshop works one job at a time: brewing is queued three jobs to a still.
local function complete(r)
 local n=0
 local list,kind=shop_of(r)
 for _,w in ipairs(list) do if is_kind(w,kind,r) and w:getBuildStage()==w:getMaxBuildStage() then n=n+1 end end
 return n
end
out.stills=complete(RECIPES.brew_plants)
for name,r in pairs(RECIPES) do
 local n=0
 local list,kind=shop_of(r)
 for _,w in ipairs(list) do
  if is_kind(w,kind,r) then for _,j in ipairs(w.jobs) do if same(j,r) then n=n+1 end end end
 end
 out.jobs[name]=n
end
for name,count in pairs(p.want or {}) do
 local r=RECIPES[name]
 local ws=r and workshop(r)
 if not ws then table.insert(out.missing,name)
 else
  -- Up to three jobs a workshop (five for the first), each placed in the least
  -- busy workshop of its kind, so an array of three carpenters all work.
  local shops=complete(r)
  local cap=r.reaction and 3*shops or math.max(5,3*shops)
  -- 0.100.449: a log is burnt in no time, and with three jobs a furnace the furnaces stood cold most of the time between two looks:
  -- 4 bars of fuel, 353 logs, and three smelters waiting.
  if name=='charcoal' then cap=9*shops end
  local add=math.max(0,math.min(cap,count,r.max or cap)-out.jobs[name])
  if name=='collect_sand' and not (out.glass and out.glass.zones>0) then add=0;out.no_sand_zone=true end  -- 0.100.220
  -- 0.100.227: a loom job for each whole, collected thread there is, no more (one silk thread in store and five
  -- weaving jobs set: four were cancelled, "Needs 1 unused silk thread").
  if name=='weave_silk' or name=='weave_plant' then
   local want_silk=name=='weave_silk'
   local n=0
   -- 0.100.273: only thread a loom can walk to (year 277: thread left on the far side of the cavern wall, "Needs 1
   -- unused collected silk thread" again and again).
   local loom_groups={}
   for _,b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
    if b:getSubtype()==df.workshop_type.Loom then
     local gg=dfhack.maps.getWalkableGroup(xyz2pos(b.centerx,b.centery,b.z))
     if gg>0 then loom_groups[gg]=true end
    end
   end
   local function reach(i)
    if next(loom_groups)==nil then return true end
    local x,y,z=dfhack.items.getPosition(i)
    if not x then return false end
    local gg=dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))
    return gg>0 and loom_groups[gg]
   end
   for _,i in ipairs(df.global.world.items.other.THREAD) do
    local f=i.flags
    if not (f.forbid or f.in_job or f.trader or f.owned or f.dump or f.spider_web) and (i.dimension or 0)>=15000 and reach(i) then
     local mi=dfhack.matinfo.decode(i)
     if mi and ((want_silk and mi.material.flags.SILK) or (not want_silk and mi.plant and not mi.material.flags.SILK)) then n=n+1 end
    end
   end
   add=math.max(0,math.min(add,n))
   out.threads=out.threads or {} out.threads[name]=n
  end
  -- 0.100.239: thread from plants only for the thread plants there are ("Process plants: Needs unrotten processable plant").
  if name=='process_thread' then
   local n=0
   for _,i in ipairs(df.global.world.items.other.PLANT) do
    local f=i.flags
    if not (f.forbid or f.in_job or f.trader or f.owned or f.dump or f.rotten or f.in_building) then
     local mi=dfhack.matinfo.decode(i)
     if mi and mi.plant and mi.plant.flags.THREAD then n=n+i:getStackSize() end
    end
   end
   add=math.max(0,math.min(add,n))
   out.thread_plants=n
  end
  if r.flex and cloth_kind()=='none' then add=0;out.no_cloth=out.no_cloth or {};table.insert(out.no_cloth,name) end
  -- 0.100.282: all the clothier's jobs together (clothes, rope, bags) take no more cloth than is spare: one run set
  -- five bags, three pairs of socks and a pair of shoes on two spare cloth ("Make pair of cloth socks: Needs cloth").
  if r.flex and add>0 then
   if not flex_budget then
    local k=cloth_kind()
    flex_budget=(k=='cloth' and out.cloth_spare.plant) or (k=='silk' and out.cloth_spare.silk) or 0
    for fname,fr in pairs(RECIPES) do if fr.flex then flex_budget=flex_budget-(out.jobs[fname] or 0) end end
    flex_budget=math.max(0,flex_budget)
   end
   add=math.min(add,flex_budget);flex_budget=flex_budget-add
   out.cloth_budget_left=flex_budget
  end
  -- 0.100.395: a material that keeps running out is left alone for a while (fortress_bottleneck's lever).
  if p.resting and (p.resting[r.item or ''] or (r.items and r.items[1] and p.resting[r.items[1].item])) then add=0 end
  -- 0.100.391: stone jobs only for the boulders there are. Hallcages, with a handful of dolomite, was set fifteen at a time,
  -- and door, cabinet and nest box were cancelled over and over ("Needs non-economic hard boulders").
  if add>0 and (r.item=='SKIN_TANNED' or r.item=='WOOD') then
   if not item_left[r.item] then
    local n=0 for _,i in ipairs(df.global.world.items.other[r.item]) do local f=i.flags
     if not (f.forbid or f.in_job or f.dump or f.trader or f.in_building or f.construction or f.removed or f.owned) then n=n+1 end end
    for sname,sr in pairs(RECIPES) do if sr.item==r.item then n=n-(out.jobs[sname] or 0) end end
    item_left[r.item]=n
   end
   add=math.max(0,math.min(add,item_left[r.item]));item_left[r.item]=item_left[r.item]-add
  end
  if r.item=='BOULDER' and add>0 then
   if not stone_left then
    stone_left=0
    local group=dfhack.maps.getWalkableGroup(xyz2pos(ws.centerx,ws.centery,ws.z))
    for _,i in ipairs(df.global.world.items.other.BOULDER) do
     local f=i.flags
     if i:getMaterial()==0 and not (f.forbid or f.in_job or f.dump or f.trader or f.in_building or f.construction or f.removed) then
      local m=dfhack.matinfo.decode(i) local x,y,z=dfhack.items.getPosition(i)
      if m and m.inorganic and m.material.flags.IS_STONE and df.global.plotinfo.economic_stone[i:getMaterialIndex()]==0
        and x and (group==0 or dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==group) then stone_left=stone_left+1 end
     end
    end
    for sname,sr in pairs(RECIPES) do if sr.item=='BOULDER' then stone_left=stone_left-(out.jobs[sname] or 0) end end
    out.stone_spare=stone_left
   end
   add=math.max(0,math.min(add,stone_left));stone_left=stone_left-add
  end
  for _=1,add do
   ws=workshop(r) or ws
   local job=df.job:new()
   job.mat_type=-1;job.mat_index=-1
   job.pos:assign({x=ws.centerx,y=ws.centery,z=ws.z})
   if r.meal then
    if r.now then job.flags.do_now=true end   -- the player's "do this now": the one cook was smoothing walls with everybody else
    job.job_type=df.job_type.PrepareMeal
    job.mat_type=r.meal
    for _=1,r.meal do
     local ji=df.job_item:new()
     ji.item_type=-1;ji.item_subtype=-1;ji.mat_type=-1;ji.mat_index=-1;ji.quantity=1;ji.min_dimension=-1
     ji.flags1.unrotten=true;ji.flags1.cookable=true
     -- Solid food only (0.97.3): drinks are cookable too, and the cooks carried the
     -- fort's whole store of drink, 2,314 of it, into the two kitchens, where it sat
     -- unreachable while a hundred dwarves went without a drink.
     ji.flags1.solid=true
     ji.vector_id=df.job_item_vector_id.ANY_COOKABLE
     job.job_items.elements:insert('#',ji)
    end
   elseif r.reaction then
    local reaction,index=reaction_named(r.reaction)
    if not reaction then job:delete();table.insert(out.missing,name);break end
    job.job_type=df.job_type.CustomReaction;job.reaction_name=r.reaction
    job_items_from_reaction(job,reaction,index)
    if r.furnace and reaction.flags.FUEL then  -- a furnace reaction burns a charcoal, as the game's own job does
     local ji=df.job_item:new()
     ji.item_type=df.item_type.BAR;ji.item_subtype=-1;ji.mat_type=df.builtin_mats.COAL;ji.mat_index=-1
     ji.quantity=150;ji.min_dimension=150;ji.reagent_index=-1;ji.reaction_id=-1
     job.job_items.elements:insert('#',ji)
    end
    if r.vary then
     local best=pick_brew(r.vary)
     local ji=job.job_items.elements[0]
     if best and ji then
      ji.mat_type=best.mat_type;ji.mat_index=best.mat_index
      out.brewed[best.plant]=(out.brewed[best.plant] or 0)+1
     end
    end
   elseif r.items then
    -- A job with its material and exact ingredients (smelting, forging, gem cutting).
    job.job_type=df.job_type[r.job]
    if r.sub then job.item_subtype=r.sub end
    if r.mat then job.mat_type=r.mat_type or 0;job.mat_index=r.mat end
    if r.category then job.material_category[r.category]=true end  -- Silk cloth from silk thread (0.100.168).
    local list={}
    for _,it in ipairs(r.items) do table.insert(list,it) end
    if r.fuel then table.insert(list,{item='BAR',mat_type=df.builtin_mats.COAL,mat_index=-1,quantity=150,min_dimension=150}) end
    for _,it in ipairs(list) do
     local ji=df.job_item:new()
     ji.item_type=df.item_type[it.item];ji.item_subtype=-1;ji.mat_type=it.mat_type or -1;ji.mat_index=it.mat_index or -1
     ji.quantity=it.quantity;ji.min_dimension=it.min_dimension or -1
     ji.vector_id=df.job_item_vector_id[it.vector or it.item] or df.job_item_vector_id.IN_PLAY
     for _,f in ipairs(it.flags1 or {}) do ji.flags1[f]=true end
     for _,f in ipairs(it.flags2 or {}) do ji.flags2[f]=true end
     job.job_items.elements:insert('#',ji)
    end
   else
    job.job_type=df.job_type[r.job]
    if r.sub then job.item_subtype=r.sub end  -- A tool's kind: a bookcase (0.77.0).
    if r.category then job.material_category[r.category]=true end
    local ji=df.job_item:new()
    ji.item_type=df.item_type[r.item];ji.item_subtype=-1;ji.mat_type=-1;ji.mat_index=-1;ji.quantity=1
    ji.vector_id=df.job_item_vector_id[r.item]
    if r.hard then ji.flags3.hard=true ji.flags2.non_economic=true end   -- 0.100.384: flux and ore are the smelters'
    if r.flex and cloth_kind()=='cloth' then  -- 0.100.197: plant cloth while there is more of it than silk
     job.material_category.silk=false;job.material_category.cloth=true
    elseif r.category=='silk' then ji.flags2.silk=true end  -- 0.100.195: silk cloth for the clothier's silk jobs
    job.job_items.elements:insert('#',ji)
   end
   dfhack.job.linkIntoWorld(job,true)
   if r.furnace then
    -- A furnace is not a workshop to DFHack's helper: attach the job the way the game records it.
    local ref=df.general_ref_building_holderst:new();ref.building_id=ws.id
    job.general_refs:insert('#',ref);ws.jobs:insert('#',job)
   elseif not dfhack.job.assignToWorkshop(job,ws) then
    -- A workshop takes ten jobs at most (0.99.12): a job it would not take was left in the
    -- world with no workshop, dropped by vitals and asked again, 38 to 58 at a time.
    pcall(dfhack.job.removeJob,job);job=nil
    out.unplaced[name]=(out.unplaced[name] or 0)+1
   end
   if not job then break end
   out.jobs[name]=out.jobs[name]+1
   out.added[name]=(out.added[name] or 0)+1
  end
 end
end
-- A second kitchen (0.100.30): one kitchen cooks one meal at a time, and 26 meals stood for
-- 50 dwarves with EatGoodMeal unmet; the workshop array that brings more waits for 75
-- dwarves. While the steward asks (want.kitchens), a kitchen is planned beside the first,
-- on dry, open, indoor floor the cooks reach, as a player would place it.
out.kitchens=complete(RECIPES.meal)
if kitchens_wanted and out.kitchens<kitchens_wanted then
 local first,pending=nil,false
 for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
  if w.type==W.Kitchen then
   if w:getBuildStage()<w:getMaxBuildStage() then pending=true elseif not first then first=w end
  end
 end
 -- The first kitchen (0.100.85; owner 2026-12-12: "make sure that a kitchen is built on the main
 -- current fortress level, and cooks start making meals there"): with none at all, it goes beside a
 -- finished workshop on the fort's main level (p.home_z), found the same way as a second one.
 if not first and not pending and out.kitchens==0 and p.home_z then
  for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
   if w.z==p.home_z and w:getBuildStage()>=w:getMaxBuildStage() then first=w;out.first_kitchen=true;break end
  end
  if not first then out.kitchen_blocked='no finished workshop on the main level to stand beside' end
 end
 out.kitchen_pending=pending
 if first and not pending then
  local z=first.z
  local group=dfhack.maps.getWalkableGroup(xyz2pos(first.centerx,first.centery,z))
  local function open(x,y,inner)
   local tt=dfhack.maps.getTileType(x,y,z)
   local f=dfhack.maps.getTileFlags(x,y,z)
   if not tt or not f or f.hidden or f.outside or f.flow_size>0 then return false end
   if df.tiletype.attrs[tt].shape~=df.tiletype_shape.FLOOR then return false end
   local b=dfhack.buildings.findAtTile(x,y,z)
   if b and (inner or not df.building_civzonest:is_instance(b)) then return false end
   return true
  end
  local spot
  for r=3,15 do
   for dx=-r,r do for dy=-r,r do
    if not spot and (math.abs(dx)==r or math.abs(dy)==r) then
     local cx,cy=first.centerx+dx,first.centery+dy
     local ok=group==0 or dfhack.maps.getWalkableGroup(xyz2pos(cx,cy,z))==group
     for x=cx-2,cx+2 do for y=cy-2,cy+2 do
      if ok and not open(x,y,math.abs(x-cx)<=1 and math.abs(y-cy)<=1) then ok=false end
     end end
     if ok then spot={cx,cy} end
    end
   end end
   if spot then break end
  end
  if spot then
   local ok,nb=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Workshop,subtype=W.Kitchen,
    pos=xyz2pos(spot[1]-1,spot[2]-1,z),width=3,height=3})
   if ok and nb then
    pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end)
    out.kitchen_planned={x=spot[1],y=spot[2],z=z}
   else out.kitchen_blocked='the game would not place it' end
  else out.kitchen_blocked='no open floor within fifteen tiles of the kitchen' end
 end
end
-- Retire the main level's workshops (0.100.85; owner: "once these workshops are rebuilt on the main
-- deep fortress levels (once those are built) we should deconstruct the workshops on this level"):
-- a kind of workshop or furnace on p.home_z is taken down once the deep levels (p.deep_z and below)
-- hold at least as many finished ones of that kind, so no trade loses a bench.
if p.home_z and p.deep_z then
 local deep,home={},{}
 local function kind(b) return tostring(b:getType())..':'..tostring(b:getSubtype())..':'..tostring(b:getCustomType()) end
 for _,list in ipairs({df.global.world.buildings.other.WORKSHOP_ANY,df.global.world.buildings.other.FURNACE_ANY}) do
  for _,b in ipairs(list) do
   if b:getBuildStage()>=b:getMaxBuildStage() then
    local k=kind(b)
    if b.z<=p.deep_z then deep[k]=(deep[k] or 0)+1
    elseif b.z==p.home_z then home[k]=home[k] or {};table.insert(home[k],b) end
   end
  end
 end
 out.retired={}
 for k,list in pairs(home) do
  if (deep[k] or 0)>=#list then
   for _,b in ipairs(list) do
    local going=false
    for _,j in ipairs(b.jobs) do if j.job_type==df.job_type.DestroyBuilding then going=true end end
    if not going and dfhack.buildings.deconstruct(b) then table.insert(out.retired,k) end
   end
  end
 end
 if #out.retired==0 then out.retired=nil end
end
print('DIRECT_RESULT:'..json.encode(out))
