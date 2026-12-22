-- Where a gold drain stair can go (0.100.371; owner 2026-12-22 10:09: "ideally this goes down some levels (avoiding the fort
-- interior so we do not flood it) and then sideways and downwards until it reaches a cavern to let the water out into").
-- Read only: it finds the way, it digs nothing. `p`: save, site, from={x,y,z}, cavern_top (the highest floor of a cavern the
-- fort has already found), keep={{x,y,z,w,h}} (planned rooms), margin (rock kept between the drain and the fort, 2), least
-- (levels straight down first, 3), radius (40).
-- The way keeps `margin` tiles of rock from everything dug, built or planned, on every level it passes. Rock no dwarf has seen
-- counts as rock: it is dug blind, as a player would, and what is hidden is never looked at.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={from=p.from}
-- p.wet={{top,bottom}}: the aquifer's levels as the fort has met them. The tunnel sideways never lies in one; a shaft may pass
-- through, and wet_levels says how many it passes (they are dug with the damp warning, like the mine's own stair).
local function wet(z) for _,w in ipairs(p.wet or {}) do if z<=w[1] and z>=w[2] then return true end end return false end
local M,R,LEAST=p.margin or 2,p.radius or 40,p.least or 3
local X,Y=dfhack.maps.getTileSize()
local plan={} for _,k in ipairs(p.keep or {}) do for x=k.x-M,k.x+(k.w or 1)-1+M do for y=k.y-M,k.y+(k.h or 1)-1+M do plan[x..','..y..','..k.z]=true end end end
local memo={}
local function rock(x,y,z)   -- one tile: unseen, or natural wall with no water in it
 local k=x..','..y..','..z local v=memo[k] if v~=nil then return v end
 v=false
 if x>=1 and y>=1 and x<X-1 and y<Y-1 then
  local f=dfhack.maps.getTileFlags(x,y,z)
  if f then
   if f.hidden then v=true
   else local a=df.tiletype.attrs[dfhack.maps.getTileType(x,y,z)]
    v=df.tiletype_shape[a.shape]=='WALL' and df.tiletype_material[a.material]~='CONSTRUCTION' and f.flow_size==0 and not f.water_table end
  end
 end
 memo[k]=v return v
end
local function clear(x,y,z)
 if plan[x..','..y..','..z] then return false end
 for dx=-M,M do for dy=-M,M do if not rock(x+dx,y+dy,z) then return false end end end return true
end
local s=p.from
-- Straight down from the gold tile, as far as the rock lets it.
local down=0 while s.z-down-1>p.cavern_top and clear(s.x,s.y,s.z-down-1) do down=down+1 end
out.straight=down
if down<LEAST then out.why='only '..down..' levels of clear rock under the drain, '..LEAST..' wanted: move it away from the halls' print('DRAIN_RESULT:'..json.encode(out)) return end
local best
for depth=LEAST,down do
 local z=s.z-depth
 if best then break end
 if not wet(z) then for d=4,R do
  for dx=-d,d do for _,dy in ipairs({d-math.abs(dx),math.abs(dx)-d}) do
   if not best then
    local cx,cy=s.x+dx,s.y+dy local ok=true
    for zz=z,p.cavern_top+1,-1 do if not clear(cx,cy,zz) then ok=false break end end
    if ok then   -- the tunnel: along x, then along y
     local sx=dx>0 and 1 or -1 for x=s.x,cx,sx do if not clear(x,s.y,z) then ok=false break end end
     if ok then local sy=dy>0 and 1 or -1 for y=s.y,cy,sy do if not clear(cx,y,z) then ok=false break end end end
    end
    if ok then best={turn={x=s.x,y=s.y,z=z},shaft={x=cx,y=cy,z=z},bottom={x=cx,y=cy,z=p.cavern_top}} end
   end
  end end
  if best then break end
 end end
end
if best then out.ok=true out.route=best out.levels_down=s.z-best.turn.z out.sideways=math.abs(best.shaft.x-s.x)+math.abs(best.shaft.y-s.y) out.then_down=best.shaft.z-p.cavern_top
 out.wet_levels=0 for z=s.z-1,p.cavern_top+1,-1 do if wet(z) then out.wet_levels=out.wet_levels+1 end end
else out.why='no clear way down within '..R..' tiles: the halls are in the way' end
print('DRAIN_RESULT:'..json.encode(out))
