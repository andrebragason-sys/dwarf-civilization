-- Stone stores beside the stone workshops (0.100.182; owner 2026-12-17 00:13: "we should always be making storage rooms
-- close to the stone workshops that can hold these extra boulders"). `p`: save, site, act, size (inside, default 11),
-- have (levels that already have a store: their names and places), keep (tiles never to dig into).
-- For each level with a mason's or craftsdwarf's workshop and no store yet: the nearest block of solid, undug rock
-- (the store's inside and a ring of rock round it: natural wall, or rock not yet seen, dug blind like every room) whose ring
-- touches open floor that a dwarf walks on (a corridor or a room) where the door goes. The rooms service digs it,
-- hangs the door and lays a stone pile over the whole floor (with three wheelbarrows: rooms.lua).
-- Built stores' piles are linked to give stone to the stone workshops on their level.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local N=p.size or 11
local out={levels={},found={},linked=0}
local shops={}
for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 local t=w:getSubtype()
 if (t==df.workshop_type.Masons or t==df.workshop_type.Craftsdwarfs) and w:getBuildStage()==w:getMaxBuildStage() then
  shops[w.z]=shops[w.z] or {} table.insert(shops[w.z],w)
 end
end
local KEEP={} for _,t in ipairs(p.keep or {}) do KEEP[t.x..','..t.y..','..t.z]=true end
local function attrs(x,y,z) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype.attrs[tt] end
local function solid(x,y,z)
 local a=attrs(x,y,z) local f=dfhack.maps.getTileFlags(x,y,z)
 if not (a and f) or KEEP[x..','..y..','..z] then return false end
 -- Unseen rock is dug blind, as every room is (a player cannot see into it either); what it hides stops the room.
 if f.hidden then return true end
 if f.flow_size>0 then return false end
 local m=df.tiletype_material[a.material]
 return df.tiletype_shape[a.shape]=='WALL' and m~='CONSTRUCTION' and m~='TREE' and m~='MUSHROOM' and m~='ROOT'
end
-- 0.100.370: the way in must join the ground the workshop stands on. Any walkable floor would do before, so the quarry at
-- 109,34 (z141) was marked beside a sealed-off gallery, cleared by the watchdog and marked again, 22 times.
local joins
local function walk(x,y,z)
 local q=xyz2pos(x,y,z)
 -- 0.100.380: never through a room somebody owns or uses: a quarry's way in went through a bedroom, was walled up again as
 -- the bedroom's wall, and shut its miners in.
 return dfhack.maps.getWalkableGroup(q)~=0 and not dfhack.buildings.findAtTile(x,y,z) and #(dfhack.buildings.findCivzonesAt(q) or {})==0 and (not joins or dfhack.maps.canWalkBetween(joins,q))
end
local have={} for _,h in ipairs(p.have or {}) do have[h.z]=true end
-- The nearest N x N block of solid rock (with a ring of rock round it) beside the workshops on level z, with a tile of
-- walkable floor beyond the ring where the way in goes.
local function search(z,list,N,home)
  joins=home or xyz2pos(list[1].centerx,list[1].centery,list[1].z)
  local cx,cy=0,0 for _,w in ipairs(list) do cx=cx+w.centerx;cy=cy+w.centery end cx,cy=math.floor(cx/#list),math.floor(cy/#list)
  -- A grid of what is solid round the workshops, summed, so any block can be tested at once.
  local R=40 local X0,Y0=cx-R,cy-R local S={}
  for i=0,2*R+1 do S[i]={} for j=0,2*R+1 do S[i][j]=0 end end
  for i=1,2*R+1 do for j=1,2*R+1 do
   local v=solid(X0+i-1,Y0+j-1,z) and 1 or 0
   S[i][j]=v+S[i-1][j]+S[i][j-1]-S[i-1][j-1]
  end end
  local function all(x1,y1,x2,y2)   -- every tile solid in [x1..x2]x[y1..y2]
   local i1,j1,i2,j2=x1-X0+1,y1-Y0+1,x2-X0+1,y2-Y0+1
   if i1<1 or j1<1 or i2>2*R+1 or j2>2*R+1 then return false end
   return S[i2][j2]-S[i1-1][j2]-S[i2][j1-1]+S[i1-1][j1-1]==(i2-i1+1)*(j2-j1+1)
  end
  local best,bd
  for x0=X0+2,X0+2*R-N-1 do for y0=Y0+2,Y0+2*R-N-1 do
   if all(x0-1,y0-1,x0+N,y0+N) then
    local d=math.abs(x0+N/2-cx)+math.abs(y0+N/2-cy)
    if not bd or d<bd then
     local mx,my=x0+math.floor(N/2),y0+math.floor(N/2)
     for _,dd in ipairs({{mx,y0-1,mx,y0-2},{mx,y0+N,mx,y0+N+1},{x0-1,my,x0-2,my},{x0+N,my,x0+N+1,my}}) do
      if (not bd or d<bd) and walk(dd[3],dd[4],z) then best={x=x0,y=y0,z=z,w=N,h=N,door={x=dd[1],y=dd[2],z=z}};bd=d end
     end
    end
   end
  end end
  return best
end
-- 0.100.463 (the owner, 2026-12-23: "don't build quarries out from the fort itself ... 5 levels below what is expected to be the lowest
-- level of the fort it can start making quarries"): a quarry lies on p.quarry_top or under it, off any floor there the fort can walk to,
-- nearest the main stair. Where there is none, no quarry is dug: the rooms the fort still wants give the stone.
local function deep_quarry(fits)
 local home for _,l in pairs(shops) do home=home or xyz2pos(l[1].centerx,l[1].centery,l[1].z) end
 if not (home and p.quarry_top and p.quarry_mid) then return nil end
 local walked=false
 for z=p.quarry_top,math.max(1,p.quarry_top-10),-1 do for bx=p.quarry_mid.x-32,p.quarry_mid.x+32,16 do for by=p.quarry_mid.y-32,p.quarry_mid.y+32,16 do
  local b=not walked and dfhack.maps.getTileBlock(bx,by,z) if b then for i=0,15 do for j=0,15 do if not walked and b.walkable[i][j]>0 and not b.designation[i][j].hidden and not b.designation[i][j].feature_global
   and dfhack.maps.canWalkBetween(home,xyz2pos(b.map_pos.x+i,b.map_pos.y+j,z)) then walked=true end end end end end end end
 if not walked then out.no_way=true return nil end
 for z=p.quarry_top,math.max(1,p.quarry_top-10),-1 do
  local q=search(z,{{centerx=p.quarry_mid.x,centery=p.quarry_mid.y,z=z}},7,home)
  -- Never off the cavern's own floor: whatever lives there would walk in.
  local cave=false
  if q then for _,d in ipairs{{1,0},{-1,0},{0,1},{0,-1}} do local g=dfhack.maps.getTileFlags(q.door.x+d[1],q.door.y+d[2],z) if g and not g.hidden and g.feature_global then cave=true end end end
  if q and not cave and (not fits or fits(z,q)) then return q end end
end
local searched=false   -- one level searched a run: the search reads some thousands of tiles
for z,list in pairs(shops) do
 out.levels[#out.levels+1]=z
 if not have[z] and not searched then
  searched=true
  local best=search(z,list,N)
  if best then
   local shopsat={} for _,w in ipairs(list) do shopsat[#shopsat+1]={x=w.centerx,y=w.centery,z=w.z} end
   best.shops=shopsat
   out.found[#out.found+1]=best
  end
 end
end
-- 0.100.199: a quarry when the stone runs out. Brassvessels' masons cut every boulder they could reach into blocks and
-- furniture; the 181 left lay behind the aquifer seals, so no slab could be made for the 31 dead and their ghosts
-- walked. While fewer than p.quarry_below hard boulders lie where a mason can walk to them, a 7x7 block of solid rock
-- beside the stone workshops is dug out (blind, like every room) with its way in; one at a time (p.quarry_busy).
out.reachable_stone=0
local is_flux={} local function fluxstone(ix) if is_flux[ix]==nil then is_flux[ix]=false local r=df.inorganic_raw.find(ix) if r then for _,c in ipairs(r.material.reaction_class) do if c.value=='FLUX' then is_flux[ix]=true end end end end return is_flux[ix] end
out.other_stone=0   -- hard stone in reach that is no flux
do
 local hj=df.job_item:new() hj.item_type=df.item_type.BOULDER hj.flags3.hard=true hj.flags2.non_economic=true
 local from
 for _,list in pairs(shops) do from=from or list[1] end
 for _,it in ipairs(df.global.world.items.other.BOULDER) do
  local f=it.flags
  if from and not (f.forbid or f.in_job or f.dump or f.trader or f.construction or f.in_building) then
   local mi=dfhack.matinfo.decode(it)
   local x,y,z=dfhack.items.getPosition(it)
   if mi and x and dfhack.job.isSuitableMaterial(hj,mi.type,mi.index,df.item_type.BOULDER)
     and dfhack.maps.canWalkBetween(xyz2pos(from.centerx,from.centery,from.z),xyz2pos(x,y,z)) then
    out.reachable_stone=out.reachable_stone+1
    if mi.type==0 and not fluxstone(mi.index) then out.other_stone=out.other_stone+1 end
   end
  end
 end
 hj:delete()
end
-- 0.100.388: soil gives no boulders. Hallcages' workshops stand in clay, and ten quarries of fifty tiles each were dug beside
-- them for not one stone, while the first hall waited. A quarry begun in soil is left, and none is dug there: the first hall
-- of the main fortress, in the rock below, is the quarry.
local function soil(x,y,z) local a=attrs(x,y,z) return a and df.tiletype_material[a.material]=='SOIL' end
local function in_soil(q)   -- judged by what the dwarves have uncovered of it
 for x=q.x-1,q.x+q.w do for y=q.y-1,q.y+q.h do local f=dfhack.maps.getTileFlags(x,y,q.z)
  if f and not f.hidden and soil(x,y,q.z) then return true end end end
 return false
end
if p.last_quarry and p.quarry_top and p.last_quarry.z>p.quarry_top then out.too_high=true end   -- 0.100.463: one begun beside the halls is left as it is
if p.last_quarry and (out.too_high or in_soil(p.last_quarry)) then out.soil=not out.too_high or nil
 local q=p.last_quarry
 if p.act then for x=q.x,q.x+q.w-1 do for y=q.y,q.y+q.h-1 do local f=dfhack.maps.getTileFlags(x,y,q.z)
  if f and f.dig~=df.tile_dig_designation.No then f.dig=df.tile_dig_designation.No;out.soil_left=(out.soil_left or 0)+1 end end end end
 p.last_quarry=nil
end
local busy=false
if p.last_quarry then   -- the last quarry is still being dug while any of its tiles is marked and still rock
 local q=p.last_quarry
 for x=q.x,q.x+q.w-1 do for y=q.y,q.y+q.h-1 do
  local f=dfhack.maps.getTileFlags(x,y,q.z) local a=attrs(x,y,q.z)
  if f and a and df.tiletype_shape[a.shape]=='WALL' and (f.dig~=df.tile_dig_designation.No or not p.quarry_stale) then busy=true end  -- 0.100.202: rock still standing = still being dug (a dig job clears the mark)
 end end
end
out.quarry_busy=busy or nil
-- 0.100.378: flux stone for steel. Brassvessels' upper halls stand on limestone and its city on chalk, yet every quarry was
-- dug in shale and chert, and the smelters had not one flux stone in reach. While there are fewer than p.flux_below, the next
-- quarry is dug beside a smelter whose own floor lies in a flux layer.
if p.flux_below then
 local known={} local function flux(ix) if known[ix]==nil then known[ix]=false local r=df.inorganic_raw.find(ix) if r then for _,c in ipairs(r.material.reaction_class) do if c.value=='FLUX' then known[ix]=true end end end end return known[ix] end
 local smelters,from={},nil
 for _,f in ipairs(df.global.world.buildings.other.FURNACE_ANY) do
  if f:getSubtype()==df.furnace_type.Smelter and f:getBuildStage()==f:getMaxBuildStage() then
   from=from or f smelters[f.z]=smelters[f.z] or {} table.insert(smelters[f.z],f) end end
 if from then
  -- 0.100.384: flux stone is the smelters': the masons may not use it (the stone menu's own mark). They had made some eighty
  -- doors and fifty slabs of the limestone and chalk, and quarry after quarry was dug for steel in vain.
  -- 0.100.391: only where the masons have other stone. Hallcages' rock is dolomite through and through: kept for the smelters,
  -- it would have left the fort without a door.
  if p.act and (out.other_stone<10 or p.flux_free) then for ix,v in ipairs(df.global.plotinfo.economic_stone) do if v==1 and fluxstone(ix) then df.global.plotinfo.economic_stone[ix]=0 out.flux_freed=(out.flux_freed or 0)+1 end end end
  if p.act and out.other_stone>=p.quarry_below and not p.flux_free then for ix,_ in ipairs(df.global.plotinfo.economic_stone) do if df.global.plotinfo.economic_stone[ix]==0 and flux(ix) then df.global.plotinfo.economic_stone[ix]=1 out.flux_kept=(out.flux_kept or 0)+1 end end end
  out.flux=0
  for _,i in ipairs(df.global.world.items.other.BOULDER) do local f=i.flags
   if i.mat_type==0 and flux(i.mat_index) and not (f.forbid or f.in_job or f.dump or f.trader or f.construction or f.in_building) then
    local x,y,z=dfhack.items.getPosition(i)
    if x and dfhack.maps.canWalkBetween(xyz2pos(from.centerx,from.centery,from.z),xyz2pos(x,y,z)) then out.flux=out.flux+1 end end end
  -- 0.100.421: flux beyond what the smelters need for long is stone like any other: the masons may cut it into blocks.
  local spare_flux=out.flux>(p.keep_flux or 60)
  if p.act and spare_flux then for ix,v in ipairs(df.global.plotinfo.economic_stone) do if v==1 and fluxstone(ix) then df.global.plotinfo.economic_stone[ix]=0 out.flux_spared=true end end end
  if out.flux<p.flux_below and not busy and not searched then
   -- The layer is read off a tile of that level the dwarves have seen.
   local q=deep_quarry(function(z,q) local ok,yes=pcall(function() local x,y=q.door.x,q.door.y
     for dx=-1,1 do for dy=-1,1 do local d=dfhack.maps.getTileFlags(x+dx,y+dy,z)
      if d and not d.hidden then local rx,ry=dfhack.maps.getTileBiomeRgn(xyz2pos(x+dx,y+dy,z))
       return flux(df.world_geo_biome.find(dfhack.maps.getRegionBiome(rx,ry).geo_index).layers[d.geolayer_index].mat_index) end end end end) return ok and yes end)
   do local z=q and q.z
    if q then out.quarry=q q.flux=true
     if p.act then
      local function dig(x,y) local d=dfhack.maps.getTileFlags(x,y,z) if d then d.dig=df.tile_dig_designation.Default;dfhack.maps.getTileBlock(x,y,z).flags.designated=true end end
      for x=q.x,q.x+q.w-1 do for y=q.y,q.y+q.h-1 do dig(x,y) end end dig(q.door.x,q.door.y)
     end end end
  end
 end
end
-- 0.100.461: no quarry while other digging is under way, for that brings up stone of its own out of rooms the fort wants.
out.digging=0
if p.quarry_below and out.reachable_stone<p.quarry_below then for _,b in ipairs(df.global.world.map.map_blocks) do if b.flags.designated then
 for x=0,15 do for y=0,15 do if b.designation[x][y].dig~=df.tile_dig_designation.No then
  local a=df.tiletype.attrs[b.tiletype[x][y]] if b.designation[x][y].hidden then out.digging=out.digging+1 elseif df.tiletype_shape[a.shape]=='WALL' and df.tiletype_material[a.material]~='SOIL' then out.digging=out.digging+1 end end end end end end end
if p.quarry_below and not out.quarry and out.reachable_stone<p.quarry_below and out.digging<20 and not p.quarry_rests and not busy and not searched then
 local q=deep_quarry(function(z,q) return not soil(q.door.x,q.door.y,z) end)
 if q then
  out.quarry=q
  if p.act then
   local function dig(x,y) local f=dfhack.maps.getTileFlags(x,y,q.z) if f then f.dig=df.tile_dig_designation.Default;dfhack.maps.getTileBlock(x,y,q.z).flags.designated=true end end
   for x=q.x,q.x+q.w-1 do for y=q.y,q.y+q.h-1 do dig(x,y) end end
   dig(q.door.x,q.door.y)
  end
 else out.quarry_waits=true end
end
-- 0.100.183: a store's last rows are a garbage dump. A first store's pile over its whole floor is taken up, so the
-- rooms service lays the shorter pile and the dump.
out.reshaped=0
for _,h in ipairs(p.have or {}) do
 local b=dfhack.buildings.findAtTile(h.x,h.y,h.z)
 if b and b:getType()==df.building_type.Stockpile and (b.y2-b.y1+1)>(h.h-(p.dump_rows or 3)) and p.act then
  dfhack.buildings.deconstruct(b);out.reshaped=out.reshaped+1
 end
end
-- Loose boulders (not on a pile, not claimed) are sent to the dumps, a day's share at a time, the nearest to a store
-- first; only once some store's dump stands.
-- 0.100.426: the dumps are used by turns, a look each. A dwarf with a marked thing goes to whichever dump the game picks, not the
-- nearest: with the pit's chute open beside the stores' dumps, a hundred boulders of ore and chalk went down it in one season.
-- On the stones' turn (`p.turn`=='stone') only the stores' dumps are open and no refuse is marked; on the refuse's turn only the pit or
-- the garbage dump is, and no stone is.
local STONE={BOULDER=true}
out.refuse_waiting,out.stone_waiting=0,0
if p.turn then
 for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
  if z:getSubtype()==df.civzone_type.Dump then local own=false
   for _,h in ipairs(p.have or {}) do if z.z==h.z and z.x1>=h.x and z.x1<h.x+h.w and z.y1>=h.y and z.y1<h.y+h.h then own=true end end
   if p.act and own then z.spec_sub_flag.active=(p.turn=='stone') elseif p.act and p.turn=='stone' then z.spec_sub_flag.active=false elseif p.act and z.id==p.pit_zone then z.spec_sub_flag.active=true end
  end
 end
 for _,i in ipairs(df.global.world.items.other.IN_PLAY) do if i.flags.dump and not i.flags.forbid then
  local stone=STONE[df.item_type[i:getType()]]
  if stone then out.stone_waiting=out.stone_waiting+1 else out.refuse_waiting=out.refuse_waiting+1 end
  if p.act and not i.flags.in_job and ((p.turn=='stone')~=(stone==true)) then i.flags.dump=false end
 end end
end
local dumps,garbage={},{}   -- 0.100.420: a dwarf carries a marked thing to the nearest dump, and what reaches a garbage dump is gone
for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 if z:getSubtype()==df.civzone_type.Dump then local own=false
  for _,h in ipairs(p.have or {}) do if z.z==h.z and z.x1>=h.x and z.x1<h.x+h.w and z.y1>=h.y and z.y1<h.y+h.h then own=true end end
  if z.spec_sub_flag.active then if own then dumps[#dumps+1]={x=z.x1,y=z.y1,z=z.z} else garbage[#garbage+1]={x=z.x1,y=z.y1,z=z.z} end end
 end
end
local function to_garbage(pos,best)
 for _,d in ipairs(garbage) do if math.abs(d.x-pos.x)+math.abs(d.y-pos.y)+40*math.abs(d.z-pos.z)<=best then return true end end
 return false
end
out.loose,out.dumped=0,0
local cand={}
for _,i in ipairs(df.global.world.items.other.BOULDER) do
 local f=i.flags
 if f.on_ground and not (f.in_job or f.forbid or f.dump or f.trader or f.removed or f.construction or f.in_building) then
  local b=dfhack.buildings.findAtTile(i.pos)
  if not (b and b:getType()==df.building_type.Stockpile) then
   out.loose=out.loose+1
   if #dumps>0 then
    -- 0.100.185: only boulders a hauler can walk to: 182 were marked in the walled-off aquifer galleries (z131-134).
    local best for _,d in ipairs(dumps) do
     if dfhack.maps.canWalkBetween(i.pos,xyz2pos(d.x,d.y,d.z)) then
      local dd=math.abs(d.x-i.pos.x)+math.abs(d.y-i.pos.y)+40*math.abs(d.z-i.pos.z) if not best or dd<best then best=dd end
     end
    end
    if best and to_garbage(i.pos,best) then out.near_garbage=(out.near_garbage or 0)+1
    elseif best then cand[#cand+1]={i=i,d=best} else out.unreachable=(out.unreachable or 0)+1 end
   end
  end
 end
end
for _,i in ipairs(df.global.world.items.other.BOULDER) do
 if i.flags.dump and not i.flags.in_job then
  local best for _,d in ipairs(dumps) do if dfhack.maps.canWalkBetween(i.pos,xyz2pos(d.x,d.y,d.z)) then
   local dd=math.abs(d.x-i.pos.x)+math.abs(d.y-i.pos.y)+40*math.abs(d.z-i.pos.z) if not best or dd<best then best=dd end end end
  local ok=best and not to_garbage(i.pos,best)
  if not ok and p.act then i.flags.dump=false;out.unmarked=(out.unmarked or 0)+1 end
 end
end
-- 0.100.395: the masons' share stays unmarked. Hallcages had 223 of its 261 boulders marked for dumping, and a marked stone is
-- no use to a workshop: they cancelled a hundred jobs for want of stone beside a heap of it.
do
 local use=0 for _,i in ipairs(df.global.world.items.other.BOULDER) do local f=i.flags if not (f.dump or f.forbid or f.in_job or f.trader or f.construction or f.in_building or f.removed) then use=use+1 end end
 local short=(p.keep_loose or 80)-use
 if p.act and short>0 then for _,i in ipairs(df.global.world.items.other.BOULDER) do if short>0 and i.flags.dump and not i.flags.in_job then i.flags.dump=false short=short-1 out.kept=(out.kept or 0)+1 end end end
 while #cand>math.max(0,use-(p.keep_loose or 80)) do cand[#cand]=nil end
end
table.sort(cand,function(a,b) return a.d<b.d end)
if p.turn=='refuse' then cand={} end
for k=1,math.min(#cand,p.dump_max or 150) do if p.act then cand[k].i.flags.dump=true end out.dumped=out.dumped+1 end
out.dumps=#dumps
-- Links taken off (0.100.195). 0.100.182 linked each store's pile to give to the stone workshops on its level, but a
-- workshop that takes from a linked pile takes from nothing else: the masons cancelled every pedestal, millstone,
-- floodgate, bookcase, quern, hatch, statue and slab ("Needs hard boulders in linked stockpile"), and no blank slab
-- was made for the dead, so Logem Oddomum's ghost walked and struck down Zuntir Nishken. The stores stay beside the
-- workshops, which is what keeps the hauling short; the links go.
out.unlinked=0
for _,h in ipairs(p.have or {}) do
 local b=dfhack.buildings.findAtTile(h.x,h.y,h.z)
 if b and b:getType()==df.building_type.Stockpile then
  for i=#b.links.give_to_workshop-1,0,-1 do
   local w=b.links.give_to_workshop[i]
   if p.act then
    b.links.give_to_workshop:erase(i)
    for j=#w.profile.links.take_from_pile-1,0,-1 do if w.profile.links.take_from_pile[j].id==b.id then w.profile.links.take_from_pile:erase(j) end end
   end
   out.unlinked=out.unlinked+1
  end
 end
end
print('STONESTORE_RESULT:'..json.encode(out))
