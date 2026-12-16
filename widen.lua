-- A narrow passage widened (0.100.165; owner 2026-12-16 08:54: "I see there is a diagonally dug hallway at lvl -6, lets
-- make sure it is at least 3 tiles wide"). `p`: save, site, z, seed {x,y} (a tile of the passage), keep (the 'x,y' of
-- tiles that belong to planned rooms on the level). The passage is the dug ground reached from the seed without
-- entering a planned room (up to 3,000 tiles); every rock tile beside it (eight ways) that is not beside a planned room
-- is returned to dig, so the passage is at least three tiles wide and no room's wall is cut. Only seen tiles count.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local z=p.z
local keep={} for _,k in ipairs(p.keep or {}) do keep[k]=true end
local function k(x,y) return x..','..y end
local function shape(x,y) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype_shape[df.tiletype.attrs[tt].shape] end
local function open(x,y) local s=shape(x,y) return s and s~='WALL' end
local near_room={}
for kk in pairs(keep) do local x,y=kk:match('(-?%d+),(-?%d+)') x,y=tonumber(x),tonumber(y)
 for dx=-1,1 do for dy=-1,1 do near_room[k(x+dx,y+dy)]=true end end end
local q,seen,head={{p.seed.x,p.seed.y}},{[k(p.seed.x,p.seed.y)]=true},1
while head<=#q and #q<3000 do
 local t=q[head];head=head+1
 for dx=-1,1 do for dy=-1,1 do
  local x,y=t[1]+dx,t[2]+dy
  if not seen[k(x,y)] and open(x,y) and not keep[k(x,y)] then seen[k(x,y)]=true;q[#q+1]={x,y} end
 end end
end
local dig,added={},{}
for _,t in ipairs(q) do
 for dx=-1,1 do for dy=-1,1 do
  local x,y=t[1]+dx,t[2]+dy
  local f=dfhack.maps.getTileFlags(x,y,z)
  if not added[k(x,y)] and shape(x,y)=='WALL' and f and not f.hidden and not near_room[k(x,y)]
    and not dfhack.constructions.findAtTile(xyz2pos(x,y,z)) then
   added[k(x,y)]=true;dig[#dig+1]={x=x,y=y,z=z}
  end
 end end
end
print('WIDEN_RESULT:'..json.encode({passage=#q,tiles=dig}))
