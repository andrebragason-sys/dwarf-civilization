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

for key,ring in pairs(rings) do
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
  -- 3. Wall every dug tile now.
  local n=1
  for _,t in ipairs(dug) do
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
