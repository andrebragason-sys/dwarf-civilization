-- Aquifer rules for ordinary digging (0.100.107; owner 2026-12-14: "For ordinary room and core digging, it's fine to dig
-- into an aquifer as long as the walls are put up in place instantly and we ensure there are no gaps leading water into
-- the fort. In this case however we should be sure we are not digging into a lake/river or underground lake or body of
-- water."). Prepended to rooms.lua and core.lua.
--  * Only an aquifer's dampness is dug through (DFHack's damp-dig marker): a tile that is aquifer, or has aquifer beside it
--    or above it. Any other damp stone keeps the game's own stop: it is the sign of hidden water, a lake or a river.
--  * Every aquifer wall a dug tile opens onto (north, south, east or west, outside the room) is dug out and a constructed
--    wall planned on it at once: constructed walls do not leak. Standing water still stops the room, as before.
local AQ={}
local AQ_SIDES={{1,0},{-1,0},{0,1},{0,-1}}
function AQ.flags(x,y,z) return dfhack.maps.getTileFlags(x,y,z) end
function AQ.aquifer(x,y,z) local f=AQ.flags(x,y,z) return f and not f.hidden and f.water_table or false end
function AQ.damp(x,y,z) pcall(function() require('plugins.dig').addTileDampDig(xyz2pos(x,y,z)) end) end
function AQ.aquifer_damp(x,y,z)
 if AQ.aquifer(x,y,z) or AQ.aquifer(x,y,z+1) then return true end
 for _,d in ipairs(AQ_SIDES) do if AQ.aquifer(x+d[1],y+d[2],z) then return true end end
 return false
end
-- Mark a designated tile for damp dig when its dampness is the aquifer's.
function AQ.mark(x,y,z) if AQ.aquifer_damp(x,y,z) then AQ.damp(x,y,z) return true end return false end
-- The aquifer faces of the dug tiles in `tiles` (own: set 'x,y,z' of tiles that belong to the plan): dig them out and wall them.
-- mine (0.100.118): the tiles are a mine's stair. Digging a face out clears its aquifer flag, so the face the seal dug was
-- never known again and never walled (the deep aquifer stair at Brassvessels stood open on four sides). Beside a mine's
-- stair nothing else is dug, so any dug tile there that touches the aquifer is the seal's own face and gets its wall.
function AQ.seal(tiles, own, act, mine)
 local WALL=df.tiletype_shape.WALL
 local out={faces=0,dug=0,walls_planned=0,walled=0}
 local seen={}
 for _,t in ipairs(tiles) do
  local tt=dfhack.maps.getTileType(t.x,t.y,t.z)
  if tt and df.tiletype.attrs[tt].shape~=WALL then
   for _,d in ipairs(AQ_SIDES) do
    local x,y,z=t.x+d[1],t.y+d[2],t.z
    local k=x..','..y..','..z
    local f=AQ.flags(x,y,z)
    local nt=dfhack.maps.getTileType(x,y,z)
    local face=f and nt and not f.hidden and (f.water_table or (mine and df.tiletype.attrs[nt].shape~=WALL and AQ.aquifer_damp(x,y,z)))
    if not own[k] and not seen[k] and face then
     seen[k]=true
     local sh=df.tiletype.attrs[nt].shape
     local pos=xyz2pos(x,y,z)
     if dfhack.constructions.findAtTile(pos) then out.walled=out.walled+1
     elseif sh==WALL then
      out.faces=out.faces+1
      if act and f.dig==df.tile_dig_designation.No then
       f.dig=df.tile_dig_designation.Default;dfhack.maps.getTileBlock(pos).flags.designated=true;AQ.damp(x,y,z);out.dug=out.dug+1
      end
     elseif not dfhack.buildings.findAtTile(pos) then
      out.faces=out.faces+1
      if act then
       local b=dfhack.buildings.constructBuilding{type=df.building_type.Construction,subtype=df.construction_type.Wall,pos=pos}
       if b then pcall(function() require('plugins.buildingplan').addPlannedBuilding(b) end);out.walls_planned=out.walls_planned+1 end
      end
     else
      out.faces=out.faces+1  -- A wall already planned there.
     end
    end
   end
  end
 end
 return out
end
