-- Runs inside the game every 30 ticks (DFHack "repeat"), independent of the
-- overseer's own pace. For every ring registered by quarry.lua it seals an
-- aquifer level a whole floor at a time:
--   1. wait until there is building material for every wall the floor needs
--      (blocks, logs, boulders or bars: any material will do);
--   2. dig all the floor's wet ring tiles at once;
--   3. the moment a tile is dug, place a wall on it with one of those items,
--      so every wall of the floor goes up together.
local rings=rawget(_G,'claude_seal')
if not rings then return end
local utils=require('utils')
local function xyz(q) return {x=q.x,y=q.y,z=q.z} end
local function attrs(q) local t=dfhack.maps.getTileType(xyz(q)); return t and df.tiletype.attrs[t] end
local function shape(q) local a=attrs(q); return a and df.tiletype_shape[a.shape] end
local function material(q) local a=attrs(q); return a and df.tiletype_material[a.material] end
local function flags(q) return dfhack.maps.getTileFlags(xyz(q)) end

-- Free building material, nearest first to the ring's centre.
local KINDS={'BLOCKS','WOOD','BOULDER','BAR'}
-- At most `upto` are gathered (0.100.37: with no material within reach the whole item list,
-- thousands of boulders, was walked every 30 ticks and the game fell to one frame a second).
local function materials(centre,upto)
 local found={}
 for rank,kind in ipairs(KINDS) do
  if #found>=upto then break end
  for _,i in ipairs(df.global.world.items.other[kind]) do
   if #found>=upto then break end
   local f=i.flags
   if not (f.in_job or f.in_building or f.forbid or f.dump or f.removed or f.garbage_collect or f.trader
     or f.owned or f.hostile or f.on_fire or f.construction or f.in_inventory) then
    local x,y,z=dfhack.items.getPosition(i)
    if x and dfhack.maps.canWalkBetween({x=x,y=y,z=z},centre) then
     -- Any material will do; blocks and logs first, metal bars last.
     table.insert(found,{item=i,d=20*rank+math.abs(x-centre.x)+math.abs(y-centre.y)+3*math.abs(z-centre.z)})
    end
   end
  end
 end
 table.sort(found,function(a,b) return a.d<b.d end)
 return found
end

-- A smoothing ring (0.100.46): the four rough faces beside the stair are smoothed, which
-- stops a light aquifer's leak; the designation is kept if the game drops it.
-- A job already made for a tile (0.100.54): the game takes a designation into a job and clears the
-- flag, so setting the flag again while that job waits makes a second job; once the first has
-- smoothed the face, the second carves it into a fortification (seen at (154,172,116): a DetailWall
-- and a CarveFortification waiting on a face already smooth). rooms.lua always checked this.
local function job_at(q)
 for _,j in utils.listpairs(df.global.world.jobs.list) do
  if j.pos and j.pos.x==q.x and j.pos.y==q.y and j.pos.z==q.z then return j end
 end
end
-- First call on the dwarves (0.100.60): the smoothing of a shaft face is a race against the water,
-- so it is given the game's highest designation priority (1), as the player sets it on a
-- designation (DFHack quickfort dig.lua: a designation_priority block event, priority*1000).
local function first_priority(q)
 local block=dfhack.maps.getTileBlock(xyz(q))
 local ev
 for _,v in ipairs(block.block_events) do
  if v:getType()==df.block_square_event_type.designation_priority then ev=v end
 end
 if not ev then
  block.block_events:insert('#',{new=df.block_square_event_designation_priorityst})
  ev=block.block_events[#block.block_events-1]
 end
 ev.priority[q.x%16][q.y%16]=1000
end
local function smooth_ring(key,ring)
 local left=0
 local at={}
 for _,t in ipairs(ring.tiles) do
  local a=attrs(t)
  local smooth=a and df.tiletype_special[a.special]=='SMOOTH'
  local tight=shape(t)=='WALL' and (material(t)=='CONSTRUCTION' or smooth or not flags(t).water_table)
  local f=flags(t)
  at[t.x..','..t.y..','..t.z]=true
  if smooth and f.smooth~=0 then
   -- The smooth flag on a wall already smooth means "carve a fortification" (DFHack quickfort
   -- dig.lua), and a fortification lets the water through (0.100.49): never leave it set.
   f.smooth=0
  elseif not tight and shape(t)=='WALL' then
   left=left+1
   if f.smooth~=1 and not job_at(t) then f.smooth=1;dfhack.maps.getTileBlock(xyz(t)).flags.designated=true end
   if f.smooth==1 then pcall(first_priority,t) end
  end
 end
 -- A fortification already ordered on one of these faces is called off.
 local carve=df.job_type.CarveFortification
 if carve then
  local kept={}
  for _,j in utils.listpairs(df.global.world.jobs.list) do
   if j.pos and at[j.pos.x..','..j.pos.y..','..j.pos.z] then
    local tt=dfhack.maps.getTileType(j.pos)
    local smooth=tt and df.tiletype_special[df.tiletype.attrs[tt].special]=='SMOOTH'
    -- A fortification is never wanted here, nor a second smoothing of a face already smooth, nor
    -- a copy of a smoothing job (0.100.59: 48 copies waited on four faces).
    local key=j.pos.x..','..j.pos.y..','..j.pos.z
    local copy=(j.job_type==df.job_type.SmoothWall) and kept[key] and not dfhack.job.getWorker(j)
    if j.job_type==carve or (smooth and (j.job_type==df.job_type.DetailWall or j.job_type==df.job_type.SmoothWall)) or copy then
     pcall(dfhack.job.removeJob,j)
    elseif j.job_type==df.job_type.SmoothWall then kept[key]=true end
   end
  end
 end
 if left==0 then rings[key]=nil end
end

for key,ring in pairs(rings) do
 if ring.smooth then smooth_ring(key,ring) goto continue end
 do
 local wet,dug,sealed={}, {},0
 for _,t in ipairs(ring.tiles) do
  local sh=shape(t);local f=flags(t)
  if sh=='WALL' and material(t)=='CONSTRUCTION' then sealed=sealed+1
  elseif sh=='WALL' and not f.hidden and not f.water_table then sealed=sealed+1  -- dry natural wall
  elseif sh=='WALL' then table.insert(wet,t)
  elseif not dfhack.buildings.findAtTile(xyz(t)) then table.insert(dug,t)
  end
 end
 if sealed==#ring.tiles then rings[key]=nil
 else
  local need=#wet+#dug
  -- A search that came up short waits a game day before the next (0.100.37).
  local now=df.global.cur_year_tick+df.global.cur_year*403200
  local stock={}
  if need>0 and (ring.retry_at==nil or now>=ring.retry_at or now<ring.retry_at-2400) then
   stock=materials(ring.centre,need+4)
   ring.retry_at=(#stock<need) and (now+1200) or nil
   ring.material=#stock
  end
  -- 3. Wall the dug tiles in lines (0.100.38; owner, 2026-12-09 22:10: "that corner wall will
  --    never get built, because there are blocks on both sides of it ... only build walls in
  --    lines, opposite sides first, then fill in the lines between those"). A dwarf builds a
  --    wall standing beside it, never across a corner: the two opposite rows of the ring
  --    (corners too) go up first while the middle row is still open to stand on; the two
  --    sides between them only once both rows are walled.
  local cy=ring.centre.y
  local function is_wall(q) return shape(q)=='WALL' end
  local rows_done=true
  for _,t in ipairs(ring.tiles) do
   if t.y~=cy and not (is_wall(t) and (material(t)=='CONSTRUCTION' or not flags(t).water_table)) then rows_done=false end
  end
  local now_dug={}
  for _,t in ipairs(dug) do if t.y~=cy or rows_done then table.insert(now_dug,t) end end
  -- A row tile already shut in (walls on every side it could be built from, as the corner of
  -- the first ring was at 21:44): the side wall beside it is taken down, the row tile is built
  -- from there, and the side goes up again after the rows.
  ring.freed=ring.freed or {}
  for _,t in ipairs(ring.tiles) do
   if t.y~=cy and not is_wall(t) then
    local stand=false
    for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
     local q={x=t.x+d[1],y=t.y+d[2],z=t.z}
     if not is_wall(q) then stand=true end
    end
    local k=t.x..','..t.y
    if not stand and not ring.freed[k] then
     local side={x=t.x,y=cy,z=t.z}
     if is_wall(side) and material(side)=='CONSTRUCTION' and pcall(dfhack.constructions.designateRemove,xyz(side)) then
      ring.freed[k]=true
     end
    end
   end
  end
  local n=1
  for _,t in ipairs(now_dug) do
   local m=stock[n]
   if m then
    n=n+1
    dfhack.buildings.constructBuilding{type=df.building_type.Construction,subtype=df.construction_type.Wall,
     pos=xyz(t),items={m.item}}
   end
  end
  -- 1-2. Start the floor only with material in hand for all of it.
  if not ring.started and #wet>0 and #stock>=need then
   for _,t in ipairs(wet) do
    flags(t).dig=df.tile_dig_designation.Default
    dfhack.maps.getTileBlock(xyz(t)).flags.designated=true
   end
   ring.started=true
  elseif ring.started then
   for _,t in ipairs(wet) do  -- Keep the floor's digging going if the game cancelled any.
    if flags(t).dig==df.tile_dig_designation.No then
     flags(t).dig=df.tile_dig_designation.Default
     dfhack.maps.getTileBlock(xyz(t)).flags.designated=true
    end
   end
  end
 end
 end
 ::continue::
end
