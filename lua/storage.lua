-- How full the stores are, by kind (0.100.344). For every stockpile, the kinds it takes (its settings' flags) and its
-- tiles, free or holding something. A kind whose piles are all but full, or that no pile takes, leaves the haulers idle:
-- in 283 Brassvessels had 152 of 162 dwarves standing about, no store jobs at all, while its food, furniture, finished
-- goods, leather and bar piles were full to the last tile. `p`: save, site. Result: kinds {kind: {piles, tiles, free}}.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={kinds={},piles=0,loose={},rotting=0,hollow={}}
-- 0.100.461: which of the spent quarries stand dug out, whole, empty and in reach of the fort (the owner: "7x7 rooms ... not used for
-- anything"): each can be a storeroom without another tile dug.
local home for _,b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do if not home and b:getBuildStage()>=b:getMaxBuildStage() then home=xyz2pos(b.centerx,b.centery,b.z) end end
for _,q in ipairs(home and p.quarries or {}) do local good=true
 for x=q.x,q.x+q.w-1 do for y=q.y,q.y+q.h-1 do if good then local t=xyz2pos(x,y,q.z) local f=dfhack.maps.getTileFlags(t)
  if not f or f.hidden or f.outside or not dfhack.maps.canWalkBetween(home,t) or dfhack.buildings.findAtTile(t) or #(dfhack.buildings.findCivzonesAt(t) or {})>0 then good=false end end end end
 if good then out.hollow[#out.hollow+1]={x=q.x,y=q.y,z=q.z} end end
local at={}   -- 0.100.425: every pile's tiles, to tell what lies outside them
for _,s in ipairs(df.global.world.buildings.other.STOCKPILE) do
 out.piles=out.piles+1
 local tiles,free=0,0
 for x=s.x1,s.x2 do for y=s.y1,s.y2 do
  if dfhack.buildings.containsTile(s,x,y) then
   tiles=tiles+1
   at[x..','..y..','..s.z]=true
   local b=dfhack.maps.getTileBlock(x,y,s.z)
   if b and not b.occupancy[x%16][y%16].item then free=free+1 end
  end
 end end
 -- 0.100.345: a corner of four tiles or fewer (a dining room's meal and drink corners, the soap maker's lye corner) is
 -- no store: the dining corners' free tiles hid that the food stores were full.
 for k,v in pairs(s.settings.flags) do
  if v==true and tiles>=5 then
   local e=out.kinds[k] or {piles=0,tiles=0,free=0}
   e.piles=e.piles+1;e.tiles=e.tiles+tiles;e.free=e.free+free
   out.kinds[k]=e
  end
 end
end
-- 0.100.425: what has nowhere to go, by kind: goods on the ground or left in the workshops that made them. Hallcages kept the
-- food of 53 dwarves in the nine tiles of its first wagon's pile; its meals rotted in the kitchen, and 43 dwarves were sick of the smell.
local KIND={BED='furniture',TABLE='furniture',CHAIR='furniture',DOOR='furniture',FLOODGATE='furniture',CABINET='furniture',STATUE='furniture',
 COFFIN='furniture',BOX='furniture',BIN='furniture',BARREL='furniture',BUCKET='furniture',ARMORSTAND='furniture',WEAPONRACK='furniture',HATCH_COVER='furniture',
 GRATE='furniture',SLAB='furniture',TRAPPARTS='furniture',SIEGEAMMO='ammo',AMMO='ammo',WEAPON='weapons',TRAPCOMP='weapons',
 ARMOR='armor',SHOES='armor',SHIELD='armor',HELM='armor',GLOVES='armor',PANTS='armor',CLOTH='cloth',THREAD='cloth',SKIN_TANNED='leather',
 BAR='bars_blocks',BLOCKS='bars_blocks',WOOD='wood',SMALLGEM='gems',ROUGH='gems',SHEET='sheet',
 FIGURINE='finished_goods',AMULET='finished_goods',SCEPTER='finished_goods',CROWN='finished_goods',RING='finished_goods',EARRING='finished_goods',
 BRACELET='finished_goods',GOBLET='finished_goods',TOY='finished_goods',INSTRUMENT='finished_goods',FLASK='finished_goods',TOTEM='finished_goods',
 GEM='finished_goods',TOOL='finished_goods',CHAIN='finished_goods',
 FOOD='food',CHEESE='food',MEAT='food',FISH='food',FISH_RAW='food',PLANT='food',PLANT_GROWTH='food',EGG='food',DRINK='food',GLOB='food',SEEDS='food'}
local df_type=df.item_type
for _,i in ipairs(df.global.world.items.other.IN_PLAY) do
 local f=i.flags
 if not (f.forbid or f.in_job or f.trader or f.owned or f.dump or f.removed or f.construction or f.hidden or f.garbage_collect or f.spider_web or f.in_inventory or f.artifact) then
  local kind=KIND[df_type[i:getType()]]
  local held=dfhack.items.getContainedItems(i)
  if held and #held>0 then kind=KIND[df_type[held[1]:getType()]] or kind end   -- a barrel of ale is drink
  local place
  if f.on_ground then local o=dfhack.maps.getTileFlags(i.pos.x,i.pos.y,i.pos.z) if o and not o.hidden and not at[i.pos.x..','..i.pos.y..','..i.pos.z] then place='ground' end
  elseif f.in_building then
   local h=dfhack.items.getHolderBuilding(i)
   if h and (h:getType()==df.building_type.Workshop or h:getType()==df.building_type.Furnace) then
    for _,c in ipairs(h.contained_items) do if c.item==i and c.use_mode==0 then place='shop' break end end
   end
  end
  if kind and place then out.loose[kind]=(out.loose[kind] or 0)+1 if f.rotten and kind=='food' then out.rotting=out.rotting+1 end end
 end
end
print('STORAGE_RESULT:'..json.encode(out))
