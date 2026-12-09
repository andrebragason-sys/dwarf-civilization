-- Find, or dig, a way down to open fresh water. `p` (save, site, mode) is
-- supplied by the Python wrapper. Mode "inspect" changes nothing; "designate"
-- marks one channel above a riverbank wall so it becomes a ramp to the water.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local citizens=dfhack.units.getCitizens(true,true)
if #citizens==0 then print('WATER_RESULT:'..require('json').encode({status='no_citizens'})) return end
local anchor=citizens[1].pos
local sides={{1,0},{-1,0},{0,1},{0,-1}}
local function shape(q)
 local t=dfhack.maps.getTileType(q)
 return t and df.tiletype_shape[df.tiletype.attrs[t].shape]
end
local function fresh_water(q)
 local f=dfhack.maps.getTileFlags(q)
 -- 0.100.17: at least 3/7 deep. Puddles (1/7 on a smoothed floor, left by spills and the flooded
 -- jail level) dry up within days and were taken for a shore, so fresh water came and went.
 return f and not f.hidden and f.flow_size>=3 and (f.liquid_type==false or f.liquid_type==0) and not f.water_salt
end
local function reached_by_all(q)
 for _,u in ipairs(citizens) do if not dfhack.maps.canWalkBetween(u.pos,q) then return false end end
 return true
end
local best,shore,pending
-- The shore found before (0.100.16): still fresh water beside a dry tile some citizen can walk to
-- counts, wherever the first citizen happens to stand (the search is centred on one dwarf, and
-- answered 'no site' whenever that dwarf was far from the river).
if p.known and p.known.water and p.known.shore then
 local w,n=p.known.water,p.known.shore
 local nf=dfhack.maps.getTileFlags(n)
 if fresh_water(w) and nf and nf.flow_size==0 and not nf.hidden then
  for _,u in ipairs(citizens) do if dfhack.maps.canWalkBetween(u.pos,n) then shore={water=w,shore=n} break end end
 end
end
for z=anchor.z-2,anchor.z+2 do for x=anchor.x-40,anchor.x+40 do for y=anchor.y-40,anchor.y+40 do
 local w={x=x,y=y,z=z}
 if not shore and fresh_water(w) then
  for _,d in ipairs(sides) do
   local n={x=x+d[1],y=y+d[2],z=z}
   local nf=dfhack.maps.getTileFlags(n)
   if nf and nf.flow_size==0 and not nf.hidden and dfhack.maps.canWalkBetween(anchor,n) then
    if not shore then shore={water=w,shore=n} end
   elseif nf and nf.flow_size==0 and shape(n)=='WALL' then
    local above={x=n.x,y=n.y,z=n.z+1}
    local af=dfhack.maps.getTileFlags(above)
    local s=shape(above)
    if af and not af.hidden and (s=='FLOOR' or s=='SHRUB' or s=='SAPLING') and not dfhack.buildings.findAtTile(above)
     and reached_by_all(above) then
     if af.dig==df.tile_dig_designation.Channel then pending={above=above,water=w} end
     local dist=math.abs(x-anchor.x)+math.abs(y-anchor.y)+4*math.abs(z-anchor.z)
     if af.dig==df.tile_dig_designation.No and (not best or dist<best.dist) then best={dist=dist,above=above,water=w} end
    end
   end
  end
 end
end end end
local out
if shore then out={status='reachable',water=shore.water,shore=shore.shore}
elseif pending then out={status='designated',above=pending.above,water=pending.water}
elseif not best then out={status='no_site'}
elseif p.mode~='designate' then out={status='candidate',above=best.above,water=best.water}
else
 dfhack.maps.getTileFlags(best.above).dig=df.tile_dig_designation.Channel
 dfhack.maps.getTileBlock(best.above).flags.designated=true
 out={status='designated',above=best.above,water=best.water,new=true}
end
print('WATER_RESULT:'..require('json').encode(out))
