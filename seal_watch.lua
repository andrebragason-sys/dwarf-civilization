-- Runs inside the game every 30 ticks (DFHack "repeat"), independent of the
-- overseer's own pace. For every ring registered by quarry.lua it seals an
-- aquifer level one tile at a time: dig one wet tile, put a wall on it the
-- moment it is dug, and only then dig the next. At most one ring tile is ever
-- open to the aquifer, so the water has no time to rise.
local rings=rawget(_G,'claude_seal')
if not rings then return end
local function xyz(q) return {x=q.x,y=q.y,z=q.z} end
local function attrs(q) local t=dfhack.maps.getTileType(xyz(q)); return t and df.tiletype.attrs[t] end
local function shape(q) local a=attrs(q); return a and df.tiletype_shape[a.shape] end
local function material(q) local a=attrs(q); return a and df.tiletype_material[a.material] end
local function flags(q) return dfhack.maps.getTileFlags(xyz(q)) end
for key,ring in pairs(rings) do
 local busy=false
 local todo={}
 for _,t in ipairs(ring.tiles) do
  local sh=shape(t);local f=flags(t)
  if sh=='WALL' and material(t)=='CONSTRUCTION' then
   -- sealed
  elseif sh=='WALL' and not f.hidden and not f.water_table then
   -- dry natural wall: nothing to do
  elseif sh=='WALL' then
   if f.dig~=df.tile_dig_designation.No then busy=true else table.insert(todo,t) end
  else
   -- Dug: wall it now.
   busy=true
   local b=dfhack.buildings.findAtTile(xyz(t))
   if not b then
    local nb=dfhack.buildings.constructBuilding{type=df.building_type.Construction,subtype=df.construction_type.Wall,pos=xyz(t)}
    if nb then require('plugins.buildingplan').addPlannedBuilding(nb) end
   end
  end
 end
 if not busy and #todo>0 then
  local t=todo[1]
  flags(t).dig=df.tile_dig_designation.Default
  dfhack.maps.getTileBlock(xyz(t)).flags.designated=true
 end
 if not busy and #todo==0 then rings[key]=nil end
end
