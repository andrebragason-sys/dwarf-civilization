rawset(_G,'claude_rooms_t0',os.clock())  -- 0.100.289: timing
-- Rooms the fortress grows into, from a list (the layout is data, after df-ai).
-- `p`: save, site, designate, rooms = list of
--   {name, tiles={{x,y,z},..}            ground to dig (room and its access)
--    zones={{code,type,x,y,z,w,h},..}    activity zones (quickfort codes: D dormitory,
--                                        h dining hall, B barracks, T tomb)
--    stockpile={code,x,y,z,w,h}          a stockpile (quickfort codes: f food, u furniture)
--    burrow={name,x,y,z,w,h}             a burrow the civilian alert calls dwarves into
--    furniture={{type,x,y,z},..}         buildings placed as plans; the game fits
--                                        each with the first free item made for it
--    cells={{tiles,sides,zone,furniture},..}}  private bedrooms: each is used only
--                                        where rock stands (or is unseen) on its
--                                        sides and no water shows; one begun stays
-- A furniture place where something else already stands (a farm plot, a
-- stockpile) or that the game refuses is counted as taken, not waited for.
-- For each room: dig, then zones, stockpile and furniture. Hidden ground is dug
-- blind; ground seen to be wet stops that room (reported as flooded, its
-- designations withdrawn) and the overseer leaves it.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local function xyz(q) return {x=q.x,y=q.y,z=q.z} end
local function attrs(q) local t=dfhack.maps.getTileType(xyz(q)); return t and df.tiletype.attrs[t] end
local function shape(q) local a=attrs(q); return a and df.tiletype_shape[a.shape] end
local function flags(q) return dfhack.maps.getTileFlags(xyz(q)) end
local OPEN={FLOOR=true,STAIR_UP=true,STAIR_DOWN=true,STAIR_UPDOWN=true,RAMP=true,SAPLING=true,SHRUB=true}
-- A tile may ask for a stair (t.dig): the way down to a new level.
local STAIR={DownStair={STAIR_DOWN=true,STAIR_UPDOWN=true},UpStair={STAIR_UP=true,STAIR_UPDOWN=true},
 UpDownStair={STAIR_UPDOWN=true}}
local function dug(t)
 if t.dig then return STAIR[t.dig][shape(t)] or false end
 return OPEN[shape(t)] or false
end
-- Standing water stops a room; an aquifer does not (0.100.107: it is dug through and walled, aquifer_seal.lua), except
-- straight above, where it would drip into the room.
local pass_aquifer=false
-- A mine's stair through an aquifer seeps a little until its faces are walled: up to 2/7 is no flood for it (0.100.117).
local function wet(q)
 local f=flags(q)
 if not (f and not f.hidden and f.flow_size>(pass_aquifer and 2 or 0)) then return false end
 -- 0.100.157: a lone puddle of 1/7 (no water beside it, no aquifer rock touching it) cannot spread or grow; a player walks
 -- past it. One such puddle on Brassvessels' z130, left from water that ran down a stair, kept the city's streets 'flooded'.
 if f.flow_size==1 then
  for dx=-1,1 do for dy=-1,1 do if not (dx==0 and dy==0) then
   local g=dfhack.maps.getTileFlags(q.x+dx,q.y+dy,q.z)
   if g and not g.hidden and (g.flow_size>0 or g.water_table) then return true end
  end end end
  local up=dfhack.maps.getTileFlags(q.x,q.y,q.z+1)
  return up~=nil and up.water_table and not up.hidden
 end
 return true
end
local function aquifer(q) local f=flags(q); return f and not f.hidden and f.water_table end
-- Brook, river and pool ground, dry or frozen too (a dry brook fills again).
local SURFACE_WATER={BROOK=true,RIVER=true,POOL=true,FROZEN_LIQUID=true}
local function surface_water(q)
 local a=attrs(q);local f=flags(q)
 return a and f and not f.hidden and SURFACE_WATER[df.tiletype_material[a.material]]
end
-- 0.100.117: a mine's stair goes down through an aquifer, walled on the way (AQ.seal), as the quarry's shaft did; the
-- aquifer straight above is no flood for it. Set for each room below.
local OPEN_ABOVE={EMPTY=true,RAMP_TOP=true,STAIR_DOWN=true,STAIR_UPDOWN=true,BROOK_TOP=true}
local function wet_near(q)
 for dx=-1,1 do for dy=-1,1 do
  if wet({x=q.x+dx,y=q.y+dy,z=q.z}) or surface_water({x=q.x+dx,y=q.y+dy,z=q.z}) then return true end
 end end
 -- 0.100.99: the level above, two tiles round (Safetytrumpets' corridor of level -1 ran diagonally beneath
 -- a brook, which drained into the fort and drowned it; only the tile straight above was looked at).
 for dx=-2,2 do for dy=-2,2 do
  local u={x=q.x+dx,y=q.y+dy,z=q.z+1}
  -- 0.100.157: water standing on a floor above cannot come down; only water over open ground (no floor: open space,
  -- a ramp's top, a stair down) does. Brassvessels' city floor on z130 lay under the drip left in z131's given-up
  -- gallery and stood 'flooded' with 63 wet tiles. Surface water (a brook) still counts wherever it lies.
  if surface_water(u) or (math.abs(dx)<=1 and math.abs(dy)<=1 and wet(u) and OPEN_ABOVE[shape(u)]) then return true end
 end end
  if pass_aquifer then return false end
 return aquifer({x=q.x,y=q.y,z=q.z+1}) or false
end
local quickfort
local function blueprint(mode,data,pos)
 quickfort=quickfort or reqscript('quickfort')
 return pcall(quickfort.apply_blueprint,{mode=mode,data=data,pos=xyz(pos)})
end
-- 0.100.443: food stockpiles without DFHack's settings files. Reading any of them that touches food (quickfort's 'f', and the
-- dining halls' ':+preparedmeals' and ':+booze') took 69 to 71 seconds at Hallcages, with the game standing still: every freeze
-- of 37 to 114 seconds in this pass was a food pile being laid. A plain custom pile costs nothing, and its lists are ticked here.
local FOOD_LISTS={meat='Meat',fish='Fish',unprepared_fish='UnpreparedFish',egg='Eggs',plants='Plants',drink_plant='PlantDrink',
 drink_animal='CreatureDrink',cheese_plant='PlantCheese',cheese_animal='CreatureCheese',seeds='Seed',leaves='PlantGrowth',
 powder_plant='PlantPowder',powder_creature='CreaturePowder',glob='Glob',glob_paste='Paste',glob_pressed='Pressed',
 liquid_plant='PlantLiquid',liquid_animal='CreatureLiquid',liquid_misc='MiscLiquid'}
local function food_kind(code)
 if code=='f' then return 'c','all' end
 local plain=code:match('^(c.-):%+preparedmeals$') if plain then return plain,'meals' end
 plain=code:match('^(c.-):%+booze$') if plain then return plain,'drink' end
end
local function lay_pile(s,w,h,at)
 local plain,kind=food_kind(s.code)
 if not plain then return blueprint('place',s.code..'('..w..'x'..h..')',at) end
 blueprint('place',plain..'('..w..'x'..h..')',at)
 local b=dfhack.buildings.findAtTile(xyz(at))
 if not (b and b:getType()==df.building_type.Stockpile) then return end
 local food,types=b.settings.food,df.global.world.raws.mat_table.organic_types
 for name,cat in pairs(FOOD_LISTS) do
  local v,n=food[name],#types[df.organic_mat_category[cat]]
  v:resize(n)
  local on=(kind=='all' or (kind=='drink' and (name=='drink_plant' or name=='drink_animal'))) and 1 or 0
  for i=0,n-1 do v[i]=on end
 end
 food.prepared_meals=kind~='drink'
 b.settings.flags.food=true
 if kind=='all' then b.storage.max_barrels=w*h end
end
local function zone_at(z)
 for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
  if b.z==z.z and b.x1==z.x and b.y1==z.y and df.civzone_type[b:getSubtype()]==z.type then return b end
 end
end
local engraved
-- Tiles that already have a digging, smoothing or engraving job (0.95.2). The game
-- clears a tile's designation when it posts the job, so a tile marked again while
-- its job waits gets a second job, and a third: by year 261 the fort carried
-- 266,000 jobs (190,000 to smooth floors on three levels) and ran at a few
-- steps a second. A tile with a waiting job is not marked again.
local pending
local function busy(q)
 if not pending then
  pending={}
  local T={}
  for _,k in ipairs({'SmoothFloor','SmoothWall','DetailFloor','DetailWall','Dig','CarveUpwardStaircase',
    'CarveDownwardStaircase','CarveUpDownStaircase','CarveRamp','DigChannel'}) do
   if df.job_type[k] then T[df.job_type[k]]=true end
  end
  local link=df.global.world.jobs.list.next
  while link do
   local j=link.item
   if j and T[j.job_type] then pending[j.pos.x..','..j.pos.y..','..j.pos.z]=j end
   link=link.next
  end
 end
 return pending[q.x..','..q.y..','..q.z] and true or false
end
-- 0.100.414: rock that is to be dug needs no smoothing. The end wall of a hallway waited to be smoothed, and while it waited it was
-- never marked for the hallway that goes on through it: a bar of rock stood across three hallways of Hallcages for a season.
-- The smoothing nobody has begun is called off, as the player does by marking the rock to be dug.
local function dig_busy(q)
 if not busy(q) then return false end
 local k=q.x..','..q.y..','..q.z
 local j=pending[k]
 local kind=df.job_type[j.job_type]
 if not (kind:find('^Smooth') or kind:find('^Detail')) then return true end
 if not p.designate or dfhack.job.getWorker(j) or not dfhack.job.removeJob(j) then return true end
 pending[k]=nil
 local f=flags(q) if f then f.smooth=0 end
 return false
end
-- Walls of one kind of block a room (0.100.0; the owner: "constructing walls from the
-- blocks that are available, ideally all in the same block type around a room").
-- The free blocks by kind (stone or wood), read once; a room's walls take the kind with enough
-- for them all (the most plentiful), each wall given its block now. Without one kind
-- enough for the room, its walls wait (the block masons are making more); with no
-- blocks at all, the old way: a planned wall the game fits with any block.
local stock
local function blocks_by_kind()
 if stock then return stock end
 stock={}
 for _,i in ipairs(df.global.world.items.other.BLOCKS) do
  local f=i.flags
  if not (f.forbid or f.in_building or f.in_job or f.trader or f.garbage_collect or f.removed or f.dump or f.hostile) then
   local k=i:getMaterial()..':'..i:getMaterialIndex()
   stock[k]=stock[k] or {}
   table.insert(stock[k],i)
  end
 end
 return stock
end
local function kind_for(n)
 local best,bn
 for k,list in pairs(blocks_by_kind()) do
  if #list>=n and (not bn or #list>bn) then best,bn=k,#list end
 end
 return best
end
local function any_blocks() for _,list in pairs(blocks_by_kind()) do if #list>0 then return true end end return false end
-- Walls for the open sides in `qs` (tiles), of one kind; returns how many were begun.
-- In lines (0.100.38; owner, 2026-12-09 22:10: "from now on only build walls in lines, opposite
-- sides first, then fill in the lines between those"): a dwarf builds a wall standing beside it,
-- so a corner walled in on both sides is never built. The two opposite rows of the sides (the
-- first and last row, corners too) go up first; the tiles between them only once no row tile
-- is still open.
local function wall_up(qs,r)
 local open={}
 local ymin,ymax
 for _,q in ipairs(qs) do
  ymin=(ymin and math.min(ymin,q.y)) or q.y;ymax=(ymax and math.max(ymax,q.y)) or q.y
 end
 local rows_open=false
 for _,q in ipairs(qs) do
  local f=flags(q)
  if (q.y==ymin or q.y==ymax) and f and not f.hidden and shape(q)~='WALL' then rows_open=true end
 end
 for _,q in ipairs(qs) do
  local f=flags(q)
  if f and not f.hidden and shape(q)=='FLOOR' and not dfhack.buildings.findAtTile(xyz(q))
   and (q.y==ymin or q.y==ymax or not rows_open) then table.insert(open,q) end
 end
 if #open==0 then return 0 end
 local kind=kind_for(#open)
 if not kind and any_blocks() then r.walls_waiting=(r.walls_waiting or 0)+#open return 0 end
 local n=0
 for _,q in ipairs(open) do
  local f=flags(q)
  if f.dig~=df.tile_dig_designation.No then f.dig=df.tile_dig_designation.No end
  local item=kind and table.remove(stock[kind])
  local done,nb=pcall(dfhack.buildings.constructBuilding,
   {type=df.building_type.Construction,subtype=df.construction_type.Wall,pos=xyz(q),items=item and {item} or nil})
  if done and nb then
   if not item then pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end) end
   n=n+1
  elseif item then table.insert(stock[kind],item) end
 end
 if kind then
  local t,ix=kind:match('^(-?%d+):(-?%d+)$')
  local mi=dfhack.matinfo.decode(tonumber(t),tonumber(ix))
  r.wall_kind=mi and dfhack.df2utf(mi:toString()) or kind
 end
 return n
end
local out={rooms={}}
-- Building jobs the game suspended (a dwarf was in the way) are taken up again by DFHack.
if p.designate then pcall(dfhack.run_command,'enable','suspendmanager') end
-- Every tile of the rooms asked for: an aquifer face is never walled where another room goes (0.100.107).
local OWN={}
for _,room in ipairs(p.rooms or {}) do
 for _,t in ipairs(room.tiles or {}) do OWN[t.x..','..t.y..','..t.z]=true end
 for _,cell in ipairs(room.cells or {}) do for _,t in ipairs(cell.tiles or {}) do OWN[t.x..','..t.y..','..t.z]=true end end
end
for _,room in ipairs(p.rooms or {}) do
 pass_aquifer=room.mine and true or false
 local cells
 local walls=0
 local room_note={}
 if room.cells then
  cells=0
  room.tiles=room.tiles or {};room.zones=room.zones or {};room.furniture=room.furniture or {}
  for _,cell in ipairs(room.cells) do
   local first=cell.furniture[1]
   local b=dfhack.buildings.findAtTile(xyz(first))
   local ok=b and df.building_type[b:getType()]==first.type
   if not ok then
    ok=true
    for _,q in ipairs(cell.sides) do
     local f=flags(q)
     if not f or not (f.hidden or shape(q)=='WALL') then ok=false end
    end
    for _,t in ipairs(cell.tiles) do if wet(t) or wet_near(t) then ok=false end end
   end
   -- A bedroom whose walls were dug away (a vein followed, a passage cut) is
   -- closed again: an open side gets a constructed wall (0.71.0). Only sides
   -- that belong to no planned room (`wall_sides`), so no corridor is walled.
   if b and ok and p.designate then
    if not room.polishing then walls=walls+wall_up(cell.wall_sides or {},room_note) end
   end
   if ok then
    cells=cells+1
    for _,t in ipairs(cell.tiles) do table.insert(room.tiles,t) end
    -- 0.100.142 (owner 2026-12-15: "for any rooms, make sure the zone for it encompasses the whole inside of the room";
    -- bedrooms were zoned on one tile, the bed): the zone covers the room's whole inside, every tile but its door.
    local zone=cell.zone
    if zone and zone.type=='Bedroom' then
     local doors={}
     for _,f in ipairs(cell.furniture or {}) do if f.type=='Door' then doors[f.x..','..f.y..','..f.z]=true end end
     local x1,y1,x2,y2=1e9,1e9,-1e9,-1e9
     for _,t in ipairs(cell.tiles) do
      if not doors[t.x..','..t.y..','..t.z] and t.z==zone.z then
       x1=math.min(x1,t.x);y1=math.min(y1,t.y);x2=math.max(x2,t.x);y2=math.max(y2,t.y)
      end
     end
     if x2>=x1 then
      zone={code=zone.code,type=zone.type,x=x1,y=y1,z=zone.z,w=x2-x1+1,h=y2-y1+1,owner=zone.owner,old={x=cell.zone.x,y=cell.zone.y}}
     end
    end
    table.insert(room.zones,zone)
    for _,f in ipairs(cell.furniture) do table.insert(room.furniture,f) end
   end
  end
 end
-- The same for bedrooms of the older plan: the room's own `wall_sides`.
 if room.wall_sides and p.designate then
  if not room.polishing then walls=walls+wall_up(room.wall_sides,room_note) end  -- 0.100.175: polish walls it
 end
 local r={left=0,wet=0,placed=0,built=0,taken=0,slots=#(room.furniture or {}),cells=cells,walls=walls}
 r.walls_waiting=room_note.walls_waiting;r.wall_kind=room_note.wall_kind
 -- A mine digs blind into the deep. What the miners can see decides: open
 -- ground that nobody dug (a cavern), growth, pools, magma or hot rock beside
 -- the gallery stops it for good.
local mine_all=room.mine and room.tiles or nil  -- The gallery as planned, before any trimming (0.100.130).
-- 0.100.116: a mine level in an aquifer is only passed through. Brassvessels' fifth mine level lay in a second, deeper
-- aquifer; its gallery was dug open and filled to 7/7. When the aquifer can be seen on the level (around the stair's foot
-- or any of the gallery's dug tiles), only the stair is cut, damp-dug, and its faces walled by AQ.seal; the gallery is
-- dropped and its marks taken back.
 if room.mine and room.tiles and #room.tiles>0 then
  local deepest=room.tiles[1].z;for _,t in ipairs(room.tiles) do if t.z<deepest then deepest=t.z end end
  local damp=false
  local under=false   -- 0.100.130: the level straight under an aquifer seeps through its ceiling: passed through too.
  for _,t in ipairs(room.tiles) do
   if t.z==deepest and (t.dig or dug(t)) then
    for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do if aquifer({x=t.x+d[1],y=t.y+d[2],z=t.z}) then damp=true end end
    if aquifer(t) then damp=true end
   end
   if t.z==deepest and t.dig then
    for dx=-2,2 do for dy=-2,2 do if aquifer({x=t.x+dx,y=t.y+dy,z=t.z+1}) then damp=true;under=true end end end
   end
  end
  -- 0.100.154: drip seen in the gallery. Brassvessels' third stair (119,35) found no aquifer rock beside its stair on
  -- z131, so its whole gallery was dug; 66 of its 78 tiles then filled with drip from aquifer rock over the far arms,
  -- and the water stood beside the stair foot, ready to run down it. Water standing in the dug gallery of a level just
  -- under an aquifer level is the evidence (what the player sees): the level is passed through, its stair walled off.
  if not under then
   local above=false
   for _,t in ipairs(room.tiles) do if t.z==deepest+1 and t.dig then above=true end end
   local wet=0
   for _,t in ipairs(room.tiles) do
    if t.z==deepest and not t.dig and dug(t) then local f=flags(t) if f and f.flow_size>0 then wet=wet+1 end end
   end
   if above and wet>=3 and room.aquifer_above then damp=true;under=true;r.drip=wet end
  end
  room.under_aquifer=under
  if damp then
   local kept,dropped={},0
   for _,t in ipairs(room.tiles) do
    if t.dig then table.insert(kept,t) else
     dropped=dropped+1;OWN[t.x..','..t.y..','..t.z]=nil  -- No longer the plan's: its aquifer face is walled (0.100.117).
     local f=flags(t)
     if p.designate and f and f.dig~=df.tile_dig_designation.No then f.dig=df.tile_dig_designation.No end
    end
   end
   room.tiles=kept;room.aquifer_level=true;r.aquifer_level=true;r.gallery_dropped=dropped
  end
 end
-- 0.100.116: a mine's gallery stops short of water instead of the whole level being given up. Brassvessels' mine5 saw
-- four wet tiles at the ends of its 78-tile gallery and was left as 'flooded'; the mine never went deeper, so the grand
-- city never found its site and nothing more was built. Like a player, the gallery is dug from the stair as far as it
-- stays three tiles clear of water the dwarves can see; the rest of it is dropped (marks taken back).
 if room.mine and room.tiles and #room.tiles>0 then
  local function k(q) return q.x..','..q.y..','..q.z end
  local bad={}
  for _,t in ipairs(room.tiles) do
   local f=flags(t)
   if f and not dug(t) and (wet(t) or wet_near(t)) then bad[k(t)]=t end
  end
  if next(bad) then
   local near={}
   for _,b in pairs(bad) do for dx=-2,2 do for dy=-2,2 do near[b.x+dx..','..(b.y+dy)..','..b.z]=true end end end
   local own={};for _,t in ipairs(room.tiles) do own[k(t)]=t end
   local first=room.tiles[1]
   local seen,queue={},{}
   if not near[k(first)] or dug(first) then seen[k(first)]=true;queue[1]=first end
   local at=1
   while at<=#queue do
    local q=queue[at];at=at+1
    for _,d in ipairs({{1,0,0},{-1,0,0},{0,1,0},{0,-1,0},{0,0,1},{0,0,-1}}) do
     local n={x=q.x+d[1],y=q.y+d[2],z=q.z+d[3]};local nk=k(n)
     local vertical=d[3]~=0
     if own[nk] and not seen[nk] and (not near[nk] or dug(own[nk])) and (not vertical or (n.x==first.x and n.y==first.y)) then
      seen[nk]=true;queue[#queue+1]=own[nk]
     end
    end
   end
   local kept,dropped={},0
   for _,t in ipairs(room.tiles) do
    if seen[k(t)] then table.insert(kept,t)
    else
     dropped=dropped+1;OWN[t.x..','..t.y..','..t.z]=nil  -- No longer the plan's: its aquifer face is walled (0.100.117).
     local f=flags(t)
     if p.designate and f and f.dig~=df.tile_dig_designation.No then f.dig=df.tile_dig_designation.No end
    end
   end
   -- Only when the level's own floor is still reached: a stair cut off above it is no mine level at all.
   local deepest=first.z;for _,t in ipairs(room.tiles) do if t.z<deepest then deepest=t.z end end
   local floor=false;for _,t in ipairs(kept) do if t.z==deepest then floor=true end end
   if #kept>1 and floor then room.tiles=kept;room.trimmed=dropped end
  end
 end
 r.trimmed=room.trimmed
 local breach
 if room.mine then
  local BAD_SHAPE={EMPTY=true,RAMP=true,RAMP_TOP=true,BROOK_BED=true,BROOK_TOP=true,SAPLING=true,SHRUB=true,
   TWIG=true,BRANCH=true,TRUNK_BRANCH=true,BOULDER=true,PEBBLES=true}
  local BAD_MAT={GRASS_LIGHT=true,GRASS_DARK=true,GRASS_DRY=true,GRASS_DEAD=true,PLANT=true,TREE=true,MUSHROOM=true,
   ROOT=true,POOL=true,BROOK=true,RIVER=true,MAGMA=true,HFS=true,UNDERWORLD_GATE=true,FIRE=true,CAMPFIRE=true}
  for _,t in ipairs(room.tiles or {}) do
   for dx=-1,1 do for dy=-1,1 do
    local q={x=t.x+dx,y=t.y+dy,z=t.z}
    local a=attrs(q);local f=flags(q)
    if a and f and not f.hidden then
     local sh,mat=df.tiletype_shape[a.shape],df.tiletype_material[a.material]
     local why
     if BAD_SHAPE[sh] then why='open ground'
     elseif BAD_MAT[mat] then why=(mat=='MAGMA' and 'magma') or 'a cavern'
     elseif f.flow_size>0 and f.liquid_type==df.tile_liquid.Magma then why='magma'
     else
      local blk=dfhack.maps.getTileBlock(xyz(q))
      if blk and blk.temperature_1[q.x%16][q.y%16]>=10100 then why='hot rock' end
     end
     -- 0.100.172: growth is no breach. Underground, cave moss spreads over dug soil floors and saplings (tower caps)
     -- take root there once a cavern is known; at Brassvessels it reached the soil levels z131-132 and every mine level
     -- whose stair passes them was called breached by 'a cavern'. A cavern itself shows open ground or its trees.
     if (sh=='SAPLING' or sh=='SHRUB') or (sh=='FLOOR' and (mat=='PLANT' or mat:match('^GRASS'))) then why=nil end
     if why and not breach then breach=why end
    end
   end end
  end
 end
-- 0.100.130: an underground lake is a breach, as a cavern is. Brassvessels' mine8 gallery opened into one (647 tiles of
-- water seen on its level); called a wet gallery, the stair was taken on down and the lake began to drain into the mine.
 -- 0.100.160: not on a level passed through (its gallery given up, its stair walled off): the water there is its own
 -- given-up gallery filling with drip (Brassvessels' mine8 under the third stair), not a lake the mine has opened.
 if room.mine and not breach and mine_all and #mine_all>0 and not room.aquifer_level then
  local x1,x2,y1,y2,zl=1e9,-1e9,1e9,-1e9,mine_all[#mine_all].z
  -- 0.100.159: only round what was really dug on the level. The planned cross reaches 30 tiles out; from Brassvessels'
  -- third stair (119,35) it took in the old lake 20 tiles off, though only the stair was cut there, and a sound stair
  -- was called a lake breach.
  -- Each dug tile looks three tiles round itself (a box round them all still reached the lake from a dug cross).
  local seen,deep={},0
  for _,t in ipairs(mine_all) do
   if t.z==zl and dug(t) then
    for x=t.x-3,t.x+3 do for y=t.y-3,t.y+3 do
     local k=x..','..y
     if not seen[k] then
      seen[k]=true
      local f=flags({x=x,y=y,z=zl})
      if f and not f.hidden and f.flow_size>=5 then deep=deep+1 end  -- Lake water stands deep; aquifer seep is 1-2/7.
     end
    end end
   end
  end
  if deep>=30 then breach='an underground lake' end
 end
 for _,t in ipairs(room.tiles or {}) do
  local f=flags(t)
  if not f then r.wet=r.wet+1
  elseif not dug(t) then
   r.left=r.left+1
   if wet(t) or wet_near(t) then r.wet=r.wet+1 end
  elseif f.flow_size>2 then r.wet=r.wet+1 end  -- A little seep from an aquifer face being walled is not a flood (0.100.107).
 end
 if breach then
  r.status='breached';r.breach=breach
  if p.designate then
   for _,t in ipairs(room.tiles or {}) do
    local f=flags(t)
    if f and f.dig~=df.tile_dig_designation.No then f.dig=df.tile_dig_designation.No end
   end
  end
 elseif cells==0 then
  r.status='skipped'  -- No sound ground for any of its bedrooms.
 elseif r.wet>0 then
  -- Water seen: leave this room, and take back what was marked.
  for _,t in ipairs(room.tiles or {}) do
   local f=flags(t)
   if f and not dug(t) and f.dig~=df.tile_dig_designation.No and p.designate then f.dig=df.tile_dig_designation.No end
  end
  r.status='flooded'
 elseif r.left>0 then
  -- An urgent room (the hall of the dead while bodies wait, 0.85.0) is dug at the
  -- game's highest priority (1), the way the designation priority screen sets it.
  local function urgent_priority(t)
   if not room.urgent then return end
   pcall(function()
    local block=dfhack.maps.getTileBlock(xyz(t))
    local ev
    for _,e in ipairs(block.block_events) do
     if df.block_square_event_designation_priorityst:is_instance(e) then ev=e end
    end
    if not ev then
     ev=df.block_square_event_designation_priorityst:new()
     for i=0,15 do for j=0,15 do ev.priority[i][j]=4000 end end
     block.block_events:insert('#',ev)
    end
    ev.priority[t.x%16][t.y%16]=1000
   end)
  end
  if p.designate then
   -- Stairs first, one at a time from the top: ground below an undug stair
   -- cannot be reached, and marking it would only sit there.
   local stair_pending=false
   for _,t in ipairs(room.tiles) do if t.dig and not t.aside and not dug(t) then stair_pending=true end end
   local first=true
   for _,t in ipairs(room.tiles) do
    local f=flags(t)
    if t.dig and t.aside then
     -- 0.100.387: a great stair's other columns, cut from the hall's own floor once the shaft's stair stands; nothing waits for them.
     local sh=shape(t)
     if not stair_pending and not dug(t) and f.dig==df.tile_dig_designation.No and not dig_busy(t) then
      local kind=(sh=='WALL' and t.dig) or ((sh=='STAIR_UP' or (sh=='FLOOR' and t.dig=='DownStair')) and 'DownStair') or nil
      if kind then f.dig=df.tile_dig_designation[kind];dfhack.maps.getTileBlock(xyz(t)).flags.designated=true;AQ.mark(t.x,t.y,t.z) end
     end
    elseif t.dig then
     -- A stair down is cut into the floor that is there; the others into rock.
     local sh=shape(t)
     -- 0.100.120: dry before deeper. Through an aquifer a mine's stair is cut one level lower only once the level above
     -- holds no more than 2/7 and every aquifer face beside it is walled: Brassvessels' first stair through the deep
     -- aquifer opened z133 while z134 still poured in, and the stair's foot drowned at 7/7.
     local hold=false
     if first and pass_aquifer and not dug(t) then
      local up={x=t.x,y=t.y,z=t.z+1};local uf=flags(up)
      if uf and dug(up) then
       if uf.flow_size>2 then hold=true end
       for _,d in ipairs(AQ_SIDES) do
        local nx,ny=up.x+d[1],up.y+d[2]
        local nt=dfhack.maps.getTileType(nx,ny,up.z)
        if nt and df.tiletype.attrs[nt].shape~=df.tiletype_shape.WALL and not OWN[nx..','..ny..','..up.z]
          and not dfhack.constructions.findAtTile(xyz2pos(nx,ny,up.z)) and AQ.aquifer_damp(nx,ny,up.z) then hold=true end
       end
      end
      if hold then r.waiting_dry=true end
     end
     if not dug(t) then
      if first and not hold and sh=='WALL' and f.dig~=df.tile_dig_designation.No and f.dig~=df.tile_dig_designation[t.dig] then
       -- Rock marked for the wrong kind of digging (a plain dig where the stair goes, 0.100.94): marked again.
       f.dig=df.tile_dig_designation[t.dig];dfhack.maps.getTileBlock(xyz(t)).flags.designated=true;AQ.mark(t.x,t.y,t.z);if pass_aquifer and t.dig then AQ.damp(t.x,t.y,t.z) end
      elseif first and not hold and f.dig==df.tile_dig_designation.No and (sh=='WALL' or (t.dig=='DownStair' and sh=='FLOOR')) then
       f.dig=df.tile_dig_designation[t.dig];dfhack.maps.getTileBlock(xyz(t)).flags.designated=true;AQ.mark(t.x,t.y,t.z);if pass_aquifer and t.dig then AQ.damp(t.x,t.y,t.z) end
      elseif first and not hold and f.dig==df.tile_dig_designation.No and sh=='STAIR_UP' and (t.dig=='UpDownStair' or t.dig=='DownStair') then
       -- 0.100.94: a stair goes on down from an up stair by cutting a down stair into it, which the game
       -- makes an up/down stair (tried on Raptorpicks 2026-12-13); an up/down designation was never made,
       -- so level -7 waited for a way down that never came.
       f.dig=df.tile_dig_designation.DownStair;dfhack.maps.getTileBlock(xyz(t)).flags.designated=true;AQ.mark(t.x,t.y,t.z);if pass_aquifer and t.dig then AQ.damp(t.x,t.y,t.z) end
      end
      first=false
     end
    elseif stair_pending then  -- Wait for the stair.
    elseif not OPEN[shape(t)] and shape(t)=='WALL' and f.dig==df.tile_dig_designation.No and not dig_busy(t) then
     f.dig=df.tile_dig_designation.Default;dfhack.maps.getTileBlock(xyz(t)).flags.designated=true
     AQ.mark(t.x,t.y,t.z);if pass_aquifer and t.dig then AQ.damp(t.x,t.y,t.z) end
     urgent_priority(t)
    elseif f.dig~=df.tile_dig_designation.No then
     urgent_priority(t)
    end
   end
  end
  -- Rock of the room that bears no mark and has no job, though no stair is waited for: something keeps it from being dug (0.100.414).
  if p.designate then
   local waits=false for _,t in ipairs(room.tiles) do if t.dig and not dug(t) then waits=true end end
   if not waits then for _,t in ipairs(room.tiles) do if not dug(t) and flags(t).dig==df.tile_dig_designation.No and not busy(t) then r.unmarked=(r.unmarked or 0)+1 end end end
  end
  r.status='digging'
 else
  r.zones=0
  for _,z in ipairs(room.zones or {}) do
   local zone=zone_at(z)
   -- 0.100.381: the enclosing rule draws a zone a row smaller when it gives an open side a wall. That zone is the room's:
   -- the full one used to be drawn again over it, and the wider one's corner lay in the doorway of the next room, which was
   -- walled up again and again (95,88 on z136 and z138). Of two, the smaller stays, with the owner.
   if not z.old then
    local inner
    for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
     if b.z==z.z and b~=zone and df.civzone_type[b:getSubtype()]==z.type and b.x1>=z.x and b.y1>=z.y and b.x2<=z.x+z.w-1 and b.y2<=z.y+z.h-1
      and (b.x2-b.x1+1)*(b.y2-b.y1+1)*10>=z.w*z.h*6 then inner=b break end end
    if inner then
     if zone and p.designate then local own=dfhack.buildings.getOwner(zone)
      if own and not dfhack.buildings.getOwner(inner) then pcall(dfhack.buildings.setOwner,inner,own) end
      pcall(dfhack.buildings.deconstruct,zone) r.doubled=(r.doubled or 0)+1 end
     zone=inner
    end
   end
   -- A bedroom zoned on one tile before 0.100.142: that zone is taken away and the whole room zoned, its owner kept.
   local keep_owner
   -- A zone smaller than the room (the old one-tile zone, even one at the room's corner) is replaced.
   if z.old and p.designate and (z.w>1 or z.h>1) and not (zone and zone.x2==z.x+z.w-1 and zone.y2==z.y+z.h-1) then
    for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
     if b.z==z.z and b:getSubtype()==df.civzone_type.Bedroom and b.x1>=z.x and b.x2<=z.x+z.w-1
       and b.y1>=z.y and b.y2<=z.y+z.h-1 and (b.x2-b.x1+1)*(b.y2-b.y1+1)<z.w*z.h then
      pcall(function() keep_owner=dfhack.buildings.getOwner(b) end)
      pcall(dfhack.buildings.deconstruct,b)
      r.rezoned=(r.rezoned or 0)+1
      zone=nil
      break
     end
    end
   end
   if not zone and p.designate then
    local first_new=df.global.building_next_id
    -- 0.100.422: never on another zone. (One of its own kind there is an old one of this room, replaced above.)
    local on for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
     if b.z==z.z and b.x1<=z.x+z.w-1 and b.x2>=z.x and b.y1<=z.y+z.h-1 and b.y2>=z.y and df.civzone_type[b:getSubtype()]~=z.type then on=b end end
    if on then r.zone_taken=df.civzone_type[on:getSubtype()]
    else blueprint('zone',z.code..'('..z.w..'x'..z.h..')',z);zone=zone_at(z) end
    if zone and keep_owner then pcall(dfhack.buildings.setOwner,zone,keep_owner) end
    -- 0.100.324: a zone code that makes another kind of zone (a noble's tomb drawn with 't', animal training) is
    -- taken away at once and reported, not left to pile up: 80 training zones stood in one tomb by year 282.
    if not zone then
     for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
      if b.z==z.z and b.x1==z.x and b.y1==z.y and b.x2==z.x+z.w-1 and b.y2==z.y+z.h-1 and b.id>=first_new then  -- only the zone just made
       r.zone_mismatch=df.civzone_type[b:getSubtype()]..' instead of '..tostring(z.type)
       pcall(dfhack.buildings.deconstruct,b)
       break
      end
     end
    end
   end
   if zone then r.zones=r.zones+1;r.zone=zone.id end
   -- An office kept for one officer (0.100.85): the zone is given to them, again if lost.
   if zone and z.owner and p.designate then
    local own=dfhack.buildings.getOwner(zone)
    if not own or own.id~=z.owner then
     local u=df.unit.find(z.owner)
     if u and dfhack.units.isAlive(u) then dfhack.buildings.setOwner(zone,u);r.owned=(r.owned or 0)+1 end
    end
   end
  end
  -- One stockpile, or several (a storage wing holds two kinds).
  local piles=room.stockpiles or (room.stockpile and {room.stockpile}) or {}
  local piled=0
  for _,s in ipairs(piles) do
   local b=dfhack.buildings.findAtTile(xyz(s))
   if s.optional and s.area and not (b and b:getType()==df.building_type.Stockpile) then
    local want=s.code:match('name="([^"]+)"')
    for _,o in ipairs(df.global.world.buildings.other.STOCKPILE) do
     if o.z==s.area.z and o.name==want and o.x1>=s.area.x and o.x1<s.area.x+s.area.w and o.y1>=s.area.y and o.y1<s.area.y+s.area.h then b=o end
    end
   end
   if not (b and b:getType()==df.building_type.Stockpile) and p.designate then
    lay_pile(s,s.w,s.h,s);b=dfhack.buildings.findAtTile(xyz(s))
    -- 0.100.174: an optional pile whose place is taken (a memorial set up on a tavern's edge) looks for free floor
    -- elsewhere in its hall, a short row at a time, never beside a door; a pile already there under its name counts.
    if s.optional and s.area and not (b and b:getType()==df.building_type.Stockpile) then
     local A=s.area local function free1(x,y)
      if shape({x=x,y=y,z=A.z})~='FLOOR' or dfhack.buildings.findAtTile(x,y,A.z) then return false end
      for dx=-1,1 do for dy=-1,1 do local o=dfhack.buildings.findAtTile(x+dx,y+dy,A.z)
       if o and (o:getType()==df.building_type.Door or o:getType()==df.building_type.Hatch) then return false end end end
      return true end
     for n=math.max(s.w,s.h),1,-1 do
      for y=A.y,A.y+A.h-1 do for x=A.x,A.x+A.w-n do
       if not (b and b:getType()==df.building_type.Stockpile) then
        local ok=true for i=0,n-1 do if not free1(x+i,y) then ok=false end end
        if ok then lay_pile(s,n,1,{x=x,y=y,z=A.z});b=dfhack.buildings.findAtTile(x,y,A.z)
         if b and b:getType()==df.building_type.Stockpile then s.x,s.y=x,y end end
       end
      end end
     end
    end
   end
   if b and b:getType()==df.building_type.Stockpile then piled=piled+1;r.stockpile=r.stockpile or b.id
    -- 0.100.179: a stone pile has wheelbarrows to fill it: one boulder to a trip by hand is slow work.
    if p.designate and b.settings.flags.stone and b.storage.max_wheelbarrows<3 then b.storage.max_wheelbarrows=3;r.wheelbarrows=3 end
   elseif s.optional then piled=piled+1;r.piles_refused=(r.piles_refused or 0)+1 end  -- 0.100.174: never holds a room back
  end
  -- Floors laid in block (the rulers' rooms): a construction on each tile, the
  -- game fitting it with blocks. Furniture waits until its tile is laid.
  local unlaid={}
  if room.blocks then
   r.blocks_left=0
   for _,t in ipairs(room.blocks) do
    local a=attrs(t)
    if not (a and df.tiletype_material[a.material]=='CONSTRUCTION') then
     r.blocks_left=r.blocks_left+1
     unlaid[t.x..','..t.y..','..t.z]=true
     if p.designate and not dfhack.buildings.findAtTile(xyz(t)) then
      local ok,nb=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Construction,
       subtype=df.construction_type.Floor,pos=xyz(t)})
      if ok and nb then pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end) end
     end
    end
   end
  end
  if room.burrow then
   local name=room.burrow.name
   local found
   for _,b in ipairs(df.global.plotinfo.burrows.list) do if b.name==name then found=b end end
   if not found and p.designate then
    local s=room.burrow
    blueprint('burrow','a{name="'..name..'" create=true civalert=true}('..s.w..'x'..s.h..')',s)
    for _,b in ipairs(df.global.plotinfo.burrows.list) do if b.name==name then found=b end end
   end
   r.burrow=found and found.id or nil
  end
  r.missing={}
  local seats_wait=false   -- 0.100.464: a hall whose turn it is not sets no new seat while its old ones stand
  -- 0.100.462 (the owner, 2026-12-23): a dining hall's seats stand as planned, one to a table with a clear tile round each pair. Those
  -- that stand elsewhere are taken up and set again, one hall at a time so there is always somewhere to eat.
  if room.respace and p.designate then
   local want={} for _,f in ipairs(room.furniture or {}) do want[f.x..','..f.y..','..f.z]=f.type end
   local stray,short={},false
   for _,t in ipairs(room.tiles) do local b=dfhack.buildings.findAtTile(xyz(t)) local ty=b and df.building_type[b:getType()]
    if (ty=='Table' or ty=='Chair') and want[t.x..','..t.y..','..t.z]~=ty then stray[#stray+1]=b end end
   for _,f in ipairs(room.furniture or {}) do if f.type=='Table' or f.type=='Chair' then local b=dfhack.buildings.findAtTile(xyz(f))
    -- 0.100.464: the hall's own meal or drink pile where a seat goes is taken up; it is laid again on free floor.
    if b and b:getType()==df.building_type.Stockpile and (b.name or ''):find('^Dining') then dfhack.buildings.deconstruct(b) b=nil end
    if not (b and df.building_type[b:getType()]==f.type and b:getBuildStage()==b:getMaxBuildStage()) and not (b and df.building_type[b:getType()]~='Table' and df.building_type[b:getType()]~='Chair') then short=true end end end
   local now=rawget(_G,'claude_respace')
   if #stray>0 and (not now or now==room.name) then rawset(_G,'claude_respace',room.name)
    r.respaced=0 for _,b in ipairs(stray) do local leaving=false for _,j in ipairs(b.jobs) do if j.job_type==df.job_type.DestroyBuilding then leaving=true end end
     if not leaving and pcall(dfhack.buildings.deconstruct,b) then r.respaced=r.respaced+1 end end
   elseif now==room.name and #stray==0 and not short then rawset(_G,'claude_respace',nil) end
   r.stray_seats=#stray
   r.respace_turn=rawget(_G,'claude_respace')==room.name or nil
   seats_wait=#stray>0 and rawget(_G,'claude_respace')~=room.name
  end
  for _,f in ipairs(room.furniture or {}) do
   local b=dfhack.buildings.findAtTile(xyz(f))
   local built,taken=false,false
   -- 0.100.375: a hatch wants a builder on a floor straight beside it. In a shaft walled all round nobody ever took the job
   -- (Brassvessels' two over the city stair waited 26 days, were called off and planned again); such a place gets none.
   local nowhere=false
   if f.type=='Hatch' and not (b and b:getBuildStage()==b:getMaxBuildStage()) and not flags(f).hidden and (shape(f) or ''):find('^STAIR') then
    nowhere=true
    for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do local q={x=f.x+d[1],y=f.y+d[2],z=f.z}
     local a=attrs(q) if a and not flags(q).hidden and df.tiletype_shape.attrs[a.shape].walkable then nowhere=false end end
    if nowhere and b and b:getType()==df.building_type.Hatch and p.designate then dfhack.buildings.deconstruct(b) end
   end
   if nowhere then taken=true;r.nowhere=true
   elseif seats_wait and not b and (f.type=='Table' or f.type=='Chair') then taken=true
   elseif unlaid[f.x..','..f.y..','..f.z] then  -- Its floor is not laid yet: wait.
   elseif b and df.building_type[b:getType()]==f.type and (not f.subtype or f.type~='Furnace' or df.furnace_type[b:getSubtype()]==f.subtype) then
    r.placed=r.placed+1
    built=b:getBuildStage()==b:getMaxBuildStage()
    if built then r.built=r.built+1 end
    -- A hatch that seals (room.lock) is kept locked; the hatch over a working mine is kept open.
    -- A hive takes a wild colony when the beekeepers find one; every other hive is gathered (0.100.363).
    if built and f.type=='Hive' and p.designate then b.hive_flags.do_install=true;b.hive_flags.do_gather=f.gather and true or false end
    if built and (f.type=='Hatch' or (f.type=='Door' and (room.lock or room.unlock))) and p.designate then
     if room.lock then b.door_flags.forbidden=true;r.locked=true
     elseif room.unlock then b.door_flags.forbidden=false;r.locked=false  -- The cavern's one entrance, opened (0.74.0).
     elseif room.mine then b.door_flags.forbidden=false end
    end
   elseif not b and p.designate then
    -- A workshop names its kind (f.subtype) and is placed by its top-left corner.
    local spec={type=df.building_type[f.type],pos=xyz(f)}
    if f.w then spec.width=f.w;spec.height=f.h end  -- A farm plot has a size.
    if f.subtype then spec.subtype=(f.type=='Furnace') and df.furnace_type[f.subtype] or df.workshop_type[f.subtype] end
    if f.custom then  -- A custom workshop (the screw press) names its building's code (0.77.0).
     for _,d in ipairs(df.global.world.raws.buildings.all) do if d.code==f.custom then spec.custom=d.id end end
    end
    local nb=dfhack.buildings.constructBuilding(spec)
    if nb then
     -- A farm plot takes no item: the planters lay it out themselves.
     if f.type~='FarmPlot' then pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end) end
     r.placed=r.placed+1
    else taken=true end
   elseif b then taken=true
   end
   if taken then r.taken=r.taken+1
   elseif not built then r.missing[f.type]=(r.missing[f.type] or 0)+1 end
  end
  -- Rooms in stone are finished the way dwarves like: floors and the walls
  -- around them smoothed, then the walls and the floor tiles against them engraved.
  if room.finish then
   engraved=engraved or (function()
    local set={}
    local ok,list=pcall(function() return df.global.world.event.engravings end)
    if not ok then ok,list=pcall(function() return df.global.world.engravings end) end
    for _,e in ipairs(ok and list or {}) do set[e.pos.x..','..e.pos.y..','..e.pos.z]=true end
    return set
   end)()
   local STONE={STONE=true,MINERAL=true,LAVA_STONE=true,FEATURE=true}
   local seen={}
   r.smoothing,r.engraving=0,0
   local function finish(q,is_wall,by_wall)
    local key=q.x..','..q.y..','..q.z
    if seen[key] then return end
    seen[key]=true
    local a=attrs(q);local f=flags(q)
    if not a or not f or f.hidden or not STONE[df.tiletype_material[a.material]] then return end
    -- Only floors and walls: smoothing a stair turns it back into a floor
    -- (seen in play: the stair to the new level was dug, then smoothed away).
    local sh=df.tiletype_shape[a.shape]
    if sh~='FLOOR' and sh~='WALL' then return end
    local on=dfhack.buildings.findAtTile(xyz(q))
    if on and not is_wall then by_wall=false
     if on:getBuildStage()<on:getMaxBuildStage() then return end   -- 0.100.418: what stands half built is finished first
    end
    local smooth=df.tiletype_special[a.special]=='SMOOTH'
    if not smooth then
     r.smoothing=r.smoothing+1
     if f.smooth==0 and p.designate and not busy(q) then f.smooth=1;dfhack.maps.getTileBlock(xyz(q)).flags.designated=true end
    -- A room begun under a character of splendour (room.engrave_all) is engraved all over.
    elseif (is_wall or by_wall or room.engrave_all) and not engraved[q.x..','..q.y..','..q.z] then
     r.engraving=r.engraving+1
     if f.smooth==0 and p.designate and not busy(q) then f.smooth=2;dfhack.maps.getTileBlock(xyz(q)).flags.designated=true end
    end
   end
   for _,t in ipairs(room.tiles or {}) do
    local by_wall=false
    for dx=-1,1 do for dy=-1,1 do
     local n={x=t.x+dx,y=t.y+dy,z=t.z}
     if shape(n)=='WALL' then by_wall=true;finish(n,true,false) end
    end end
    if not t.dig then finish(t,false,by_wall) end
   end
  end
  local zones_ok=r.zones==#(room.zones or {})
  local store_ok=piled==#piles
  r.status=(zones_ok and store_ok and r.built==r.slots-r.taken and (r.blocks_left or 0)==0) and 'done' or 'furnishing'
 end
 -- Aquifer faces the room opens onto: dug out and walled at once (0.100.107).
 -- Under an aquifer (0.100.130): the stair is walled off from the galleries dug on its level, whose ceilings seep.
 if room.mine and room.under_aquifer and p.designate then
  local foot
  for _,t in ipairs(room.tiles) do if t.dig and (not foot or t.z<foot.z) then foot=t end end
  if foot then
   r.walled_off=0
   for dx=-1,1 do for dy=-1,1 do if not (dx==0 and dy==0) then
    local x,y=foot.x+dx,foot.y+dy
    local tt=dfhack.maps.getTileType(x,y,foot.z)
    if tt and df.tiletype.attrs[tt].shape~=df.tiletype_shape.WALL and not OWN[x..','..y..','..foot.z]
      and not dfhack.constructions.findAtTile(xyz2pos(x,y,foot.z)) and not dfhack.buildings.findAtTile(xyz2pos(x,y,foot.z)) then
     local b=dfhack.buildings.constructBuilding{type=df.building_type.Construction,subtype=df.construction_type.Wall,pos=xyz2pos(x,y,foot.z)}
     if b then pcall(function() require('plugins.buildingplan').addPlannedBuilding(b) end);r.walled_off=r.walled_off+1 end
    end
   end end end
  end
 end
 -- A flooded aquifer level of a mine is still sealed: its open faces are what floods it (0.100.120).
 if r.status~='breached' and (r.status~='flooded' or room.aquifer_level) and r.status~='skipped' then
  local s=AQ.seal(room.tiles or {},OWN,p.designate,room.mine)
  if s.faces>0 or s.walled>0 then r.aquifer=s end
 end
 out.rooms[room.name]=r
end
out.decode_secs=rawget(_G,'claude_rooms_decode');out.lua_secs=os.clock()-(rawget(_G,'claude_rooms_t0') or os.clock())  -- 0.100.289
print('ROOMS_RESULT:'..json.encode(out))
