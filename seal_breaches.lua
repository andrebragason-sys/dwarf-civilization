-- Seal the fort's openings onto natural water (0.100.101). `p`: save, site, x, y, z (the fort's stair on the
-- surface), act. Brassvessels' corridors of level -1 ran into two murky pools whose water lies on that level; the
-- pools drained into the fort. Every dug tile of the fort's levels with brook, river or pool ground beside it (on its
-- level, or one up) gets a wall planned on it, so the water left inside can dry and no more comes in. Tiles that
-- already hold a building or a construction are left; the fort's own stair is never walled.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local WATER={[df.tiletype_material.BROOK]=true,[df.tiletype_material.RIVER]=true,
 [df.tiletype_material.POOL]=true,[df.tiletype_material.FROZEN_LIQUID]=true}
local OPEN={[df.tiletype_shape.FLOOR]=true,[df.tiletype_shape.RAMP]=true,[df.tiletype_shape.STAIR_UP]=true,
 [df.tiletype_shape.STAIR_DOWN]=true,[df.tiletype_shape.STAIR_UPDOWN]=true}
local function attrs(x,y,z) local t=dfhack.maps.getTileType(x,y,z) return t and df.tiletype.attrs[t] end
local function natural(x,y,z)
 local a=attrs(x,y,z) if not a or not WATER[a.material] then return false end
 local f=dfhack.maps.getTileFlags(x,y,z) return f and not f.hidden
end
local out={found=0,planned=0,already=0,failed=0,tiles={}}
local bp=require('plugins.buildingplan')
for z=p.z-8,p.z do for x=math.max(1,p.x-70),p.x+70 do for y=math.max(1,p.y-70),p.y+70 do
 local a=attrs(x,y,z)
 if a and OPEN[a.shape] and not WATER[a.material] and not (x==p.x and y==p.y) then
  local f=dfhack.maps.getTileFlags(x,y,z)
  if f and not f.hidden then
   local touch=false
   for dx=-1,1 do for dy=-1,1 do
    if (dx~=0 or dy~=0) and natural(x+dx,y+dy,z) then touch=true end
    if natural(x+dx,y+dy,z+1) then touch=true end
   end end
   if touch then
    out.found=out.found+1
    if dfhack.buildings.findAtTile(xyz2pos(x,y,z)) or dfhack.constructions.findAtTile(xyz2pos(x,y,z)) then
     out.already=out.already+1
    elseif p.act then
     local b,err=dfhack.buildings.constructBuilding{type=df.building_type.Construction,subtype=df.construction_type.Wall,pos=xyz2pos(x,y,z)}
     if b then pcall(bp.addPlannedBuilding,b);out.planned=out.planned+1;if #out.tiles<20 then table.insert(out.tiles,{x=x,y=y,z=z}) end
     else out.failed=out.failed+1;out.error=tostring(err) end
    end
   end
  end
 end
end end end
print('SEAL_RESULT:'..require('json').encode(out))
