-- The mine's bypass (0.100.116): Brassvessels' shaft met water at its fifth level and the stair below stood flooded,
-- so the mine could go no deeper there. A player cuts a new stair from the last dry level, away from the water. `p`:
-- save, site, z (the last sound level), tiles (that level's gallery), centre {x,y} (the old shaft). Picks the dug tile
-- of the gallery farthest from any water the dwarves can see on that level and the six below; only seen tiles count.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local water={}
local c=p.centre
for z=p.z,p.z-6,-1 do
 for x=c.x-36,c.x+36 do for y=c.y-36,c.y+36 do
  local q={x=x,y=y,z=z}
  if dfhack.maps.isValidTilePos(q) then
   local f=dfhack.maps.getTileFlags(q)
   if f and not f.hidden and f.flow_size>0 then water[#water+1]=q end
  end
 end end
end
local cs=dfhack.units.getCitizens(true,true)
local from=cs[1] and cs[1].pos
local best,bd=nil,-1
for _,t in ipairs(p.tiles) do
 local q={x=t.x,y=t.y,z=p.z}
 local a=df.tiletype.attrs[dfhack.maps.getTileType(q)]
 local shape=df.tiletype_shape[a.shape]
 local f=dfhack.maps.getTileFlags(q)
 if (shape=='FLOOR' or shape=='STAIR_UP' or shape=='STAIR_UPDOWN') and f.flow_size==0 and (not from or dfhack.maps.canWalkBetween(from,q))
   and math.max(math.abs(q.x-c.x),math.abs(q.y-c.y))>=6 then
  local d=99
  for _,w in ipairs(water) do d=math.min(d,math.max(math.abs(w.x-q.x),math.abs(w.y-q.y))) end
  if d>bd then best,bd=q,d end
 end
end
print('MINE_BYPASS_RESULT:'..json.encode({best=best,distance=bd,water=#water}))
