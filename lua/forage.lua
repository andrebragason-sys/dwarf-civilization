-- Forage (0.100.114; Brassvessels: 22 dwarves, four meals in store, both farm plots underground with only surface seeds,
-- and thousands of berry bushes, onions and beans standing on the ground above). What a player does when the store runs
-- low: mark the nearest edible shrubs for gathering, and lay out farm plots on the surface when the fort's seeds are all
-- surface crops. `p`: save, site, anchor {x,y,z}, gather (shrubs to keep marked; 0 = none), farm_tiles (surface farm
-- tiles wanted; 0 = none), act. Fair play: only shrubs and ground the dwarves can see; nothing hidden is looked at.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local a=p.anchor
local out={marked_before=0,marked=0,edible_shrubs=0,seeds={},surface_seeds={},under_seeds={},surface_tiles=0,under_tiles=0,plots_made={}}
local function walk(q) return dfhack.maps.canWalkBetween(a,q) end
-- Seeds the fort holds, by whether they grow underground.
for _,i in ipairs(df.global.world.items.other.SEEDS) do
 local f=i.flags
 if not (f.forbid or f.dump or f.removed or f.rotten or f.trader or f.in_building) then
  local raw=df.plant_raw.find(i.mat_index)
  if raw and not raw.flags.TREE then  -- Tree seeds (almonds, hazelnuts, plum stones) are not farm crops.
   local list=raw.flags.BIOME_SUBTERRANEAN_WATER and out.under_seeds or out.surface_seeds
   list[raw.id]=(list[raw.id] or 0)+i:getStackSize()
  end
 end
end
for _,b in ipairs(df.global.world.buildings.other.FARM_PLOT) do
 local t=(b.x2-b.x1+1)*(b.y2-b.y1+1)
 local f=dfhack.maps.getTileFlags(xyz2pos(b.centerx,b.centery,b.z))
 if f and f.subterranean then out.under_tiles=out.under_tiles+t else out.surface_tiles=out.surface_tiles+t end
end
-- Gathering: edible shrubs in sight, nearest first.
-- Edible: the plant itself (onions, parsnips) or a growth it bears (bilberries, grapes, beans).
-- `p.cook` (0.100.411): only what can go into a pot.
local function edible(raw)
 for _,m in ipairs(raw.material) do
  if m.id=='STRUCTURAL' and ((m.flags.EDIBLE_RAW and not p.cook) or m.flags.EDIBLE_COOKED) then return true end
 end
 for _,g in ipairs(raw.growths) do
  local mi=dfhack.matinfo.decode(g.mat_type,g.mat_index);local m=mi and mi.material
  if m and ((m.flags.EDIBLE_RAW and not p.cook) or m.flags.EDIBLE_COOKED) then return true end
 end
end
-- 0.100.194: a gathering mark as the game's own screen makes it (DFHack quickfort does the same): the plant marked,
-- the tile given priority 4 in its block's designation_priority event, and the block flagged. markPlant alone left
-- priority 0 (20 thread plants and 11 forage shrubs waited for hours with no gatherer).
local function mark_gather(pl)
 dfhack.designations.markPlant(pl)
 local b=dfhack.maps.getTileBlock(pl.pos)
 local ev
 for _,e in ipairs(b.block_events) do if e:getType()==df.block_square_event_type.designation_priority then ev=e end end
 if not ev then b.block_events:insert('#',{new=df.block_square_event_designation_priorityst});ev=b.block_events[#b.block_events-1] end
 if ev.priority[pl.pos.x%16][pl.pos.y%16]<=0 then ev.priority[pl.pos.x%16][pl.pos.y%16]=4000 end
 b.flags.designated=true
end
-- 0.100.194: a dead (picked or withered) shrub cannot be gathered; every one of the 31 marks waiting at Brassvessels
-- stood on a dead shrub, so no dwarf ever came. Dead shrubs are never marked, and old marks on them are taken off.
local function dead_shrub(pl)
 if pl.damage_flags.dead then return true end
 local tt=dfhack.maps.getTileType(pl.pos)
 return tt and df.tiletype.attrs[tt].special==df.tiletype_special.DEAD
end
local shrubs={}
for _,pl in ipairs(df.global.world.plants.all) do
 if pl.type==df.plant_type.DRY_PLANT or pl.type==df.plant_type.WET_PLANT then
  local f=dfhack.maps.getTileFlags(pl.pos)
  -- 0.100.276: while the cavern is shut no shrub on cavern ground is marked, and old marks there are taken off (year
  -- 277: herbalists walked out to cavern shrubs whenever the seal stood open to let shut-out dwarves home, and the wall
  -- could not go back up behind them).
  if f and not f.hidden and f.feature_global and p.cavern_shut then
   if dfhack.designations.isPlantMarked(pl) then
    if p.act then dfhack.designations.unmarkPlant(pl) end;out.unmarked_cavern=(out.unmarked_cavern or 0)+1
   end
  elseif f and not f.hidden then
   if dfhack.designations.isPlantMarked(pl) and dead_shrub(pl) then
    if p.act then dfhack.designations.unmarkPlant(pl) end;out.unmarked_dead=(out.unmarked_dead or 0)+1
   elseif dead_shrub(pl) then
   elseif dfhack.designations.isPlantMarked(pl) then out.marked_before=out.marked_before+1
   else
    local raw=df.plant_raw.find(pl.material)
    local d=math.abs(pl.pos.x-a.x)+math.abs(pl.pos.y-a.y)+4*math.abs(pl.pos.z-a.z)
    if raw and edible(raw) and d<=60 and dfhack.designations.canMarkPlant(pl) then table.insert(shrubs,{pl=pl,d=d,id=raw.id}) end
   end
  end
 end
end
out.edible_shrubs=#shrubs
table.sort(shrubs,function(x,y) return x.d<y.d end)
local want=(p.gather or 0)-out.marked_before
local kinds={}
for _,s in ipairs(shrubs) do
 if want<=0 then break end
 if walk(s.pl.pos) then
  -- 0.100.193: the block is flagged too, or the game never looks at the mark and no dwarf comes to gather it.
  if p.act then mark_gather(s.pl) end
  out.marked=out.marked+1;want=want-1;kinds[s.id]=(kinds[s.id] or 0)+1
 end
end
out.kinds=kinds
-- Surface farm plots: open, seen soil or grass outside, dry and away from water, near the way in.
local SOILY={SOIL=true,GRASS_LIGHT=true,GRASS_DARK=true,GRASS_DRY=true,GRASS_DEAD=true}
local function good(q)
 local b=dfhack.maps.getTileBlock(q);if not b then return false end
 local f,o=dfhack.maps.getTileFlags(q)
 if f.hidden or not f.outside or f.flow_size>0 or o.building~=0 then return false end
 if f.dig~=df.tile_dig_designation.No then return false end
 local t=df.tiletype.attrs[dfhack.maps.getTileType(q)]
 if df.tiletype_shape[t.shape]~='FLOOR' and df.tiletype_shape[t.shape]~='SHRUB' then return false end
 if not SOILY[df.tiletype_material[t.material]] then return false end
 if dfhack.buildings.findAtTile(q) then return false end
 for dx=-3,3 do for dy=-3,3 do
  local n={x=q.x+dx,y=q.y+dy,z=q.z};local nb=dfhack.maps.getTileBlock(n)
  if nb then
   local nf=dfhack.maps.getTileFlags(n)
   local nm=df.tiletype_material[df.tiletype.attrs[dfhack.maps.getTileType(n)].material]
   if (nf.flow_size>0 and not nf.hidden) or nm=='POOL' or nm=='BROOK' or nm=='RIVER' then return false end
  end
 end end
 return true
end
local taken={}
local function rect_ok(x,y,w,h,z)
 for dx=-1,w do for dy=-1,h do if taken[(x+dx)..','..(y+dy)] then return false end end end
 for dx=0,w-1 do for dy=0,h-1 do if not good({x=x+dx,y=y+dy,z=z}) then return false end end end
 return walk({x=x,y=y,z=z})
end
local need=p.farm_tiles or 0
local made=0
if need>0 then
 local w,h=5,4
 for r=4,30 do
  if made>=need then break end
  for dx=-r,r do
   if made>=need then break end
   for dy=-r,r do
    if math.max(math.abs(dx),math.abs(dy))==r then
     local x,y=a.x+dx,a.y+dy
     if made<need and rect_ok(x,y,w,h,a.z) then
      if p.act then
       reqscript('quickfort').apply_blueprint{mode='build',data='p('..w..'x'..h..')',pos={x=x,y=y,z=a.z}}
      end
      table.insert(out.plots_made,{x=x,y=y,z=a.z,w=w,h=h});made=made+w*h
      for ex=0,w-1 do for ey=0,h-1 do taken[(x+ex)..','..(y+ey)]=true end end
     end
    end
   end
  end
 end
end
print('FORAGE_RESULT:'..json.encode(out))
