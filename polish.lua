-- Rooms polished (0.100.166; owner 2026-12-16 08:54: "Lets create mechanism (post creation of a room of any type), that
-- will polish it up, via digging out the wall segments, then building out of rock 'blocks' (of one type per room) ...
-- Once the walls are fully in place they should all be designated for engraving"). `p`: save, site, act, phase, room
-- (its inside tiles {x,y,z}), ring (the wall tiles, for later phases), mat ({type,index}).
--   plan    : the ring (natural rock walls touching the room's inside, four ways (0.100.169: a corner met only diagonally is left as rock); never beside water or under or
--             beside aquifer rock, never hidden, never a building) and the block kind: the most valuable kind of rock
--             block the fort holds enough of (free blocks, one kind per room);
--   dig     : the ring marked for digging (damp-dig); how many ring walls still stand;
--   build   : a constructed wall of the chosen blocks on every dug ring tile, each with its own block;
--   engrave : every ring wall marked for engraving (v50 engraves constructed walls); how many are engraved.
-- Constructed walls can be engraved since the Steam release (players' reports; checked in play 2026-12-16: a seal wall
-- at Brassvessels marked smooth=2 was engraved within a minute).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={phase=p.phase}
local function key(x,y,z) return x..','..y..','..z end
local function attrs(x,y,z) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype.attrs[tt] end
local function shape(x,y,z) local a=attrs(x,y,z) return a and df.tiletype_shape[a.shape] end
local function built(x,y,z) return dfhack.constructions.findAtTile(xyz2pos(x,y,z))~=nil end
local function pocket(x,y,z)   -- an open tile with a wall on all four sides
 if shape(x,y,z)=='WALL' then return false end
 for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do if shape(x+d[1],y+d[2],z)~='WALL' then return false end end
 return true
end
local function free_block(i)
 local f=i.flags
 return not (f.in_job or f.forbid or f.trader or f.construction or f.in_building or f.dump or f.garbage_collect or f.removed or f.owned)
end
local function blocks_by_kind()
 local kinds={}
 for _,i in ipairs(df.global.world.items.other.BLOCKS) do
  if free_block(i) then
   local m=dfhack.matinfo.decode(i)
   if m and m.material and m.material.flags.IS_STONE then
    local k=i:getMaterial()..':'..i:getMaterialIndex()
    local r=kinds[k] or {type=i:getMaterial(),index=i:getMaterialIndex(),count=0,value=m.material.material_value or 0,name=m:toString()}
    r.count=r.count+1;kinds[k]=r
   end
  end
 end
 return kinds
end
if p.phase=='plan' then
 local inside={}
 for _,t in ipairs(p.room) do inside[key(t.x,t.y,t.z)]=true end
 local ring,seen={},{}
 for _,t in ipairs(p.room) do
  for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do local dx,dy=d[1],d[2]
   local x,y,z=t.x+dx,t.y+dy,t.z
   local k=key(x,y,z)
   if not inside[k] and not seen[k] then
    seen[k]=true
    local f=dfhack.maps.getTileFlags(x,y,z)
    local a=attrs(x,y,z)
    if f and a and not f.hidden and df.tiletype_shape[a.shape]=='WALL' and not built(x,y,z)
      and not dfhack.buildings.findAtTile(xyz2pos(x,y,z)) then
     local risky=f.water_table
     local up=dfhack.maps.getTileFlags(x,y,z+1)
     if up and up.water_table then risky=true end
     for ox=-1,1 do for oy=-1,1 do
      local g=dfhack.maps.getTileFlags(x+ox,y+oy,z)
      if g and (g.flow_size>0 or g.water_table) then risky=true end
     end end
     if not risky then ring[#ring+1]={x=x,y=y,z=z} end
    end
   end
  end
 end
 out.ring=ring
 local best
 for _,r in pairs(blocks_by_kind()) do
  if r.count>=#ring and (not best or r.value>best.value or (r.value==best.value and r.count>best.count)) then best=r end
 end
 local most=0 for _,r in pairs(blocks_by_kind()) do most=math.max(most,r.count) end
 out.mat=best and {type=best.type,index=best.index,name=best.name,count=best.count} or nil
 out.most=most
elseif p.phase=='dig' then
 local standing,marked=0,0
 for _,t in ipairs(p.ring) do
  if shape(t.x,t.y,t.z)=='WALL' and not built(t.x,t.y,t.z) then
   standing=standing+1
   local f=dfhack.maps.getTileFlags(t.x,t.y,t.z)
   if p.act and f and f.dig==df.tile_dig_designation.No then
    f.dig=df.tile_dig_designation.Default;dfhack.maps.getTileBlock(t.x,t.y,t.z).flags.designated=true;marked=marked+1
    pcall(function() require('plugins.dig').addTileDampDig(xyz2pos(t.x,t.y,t.z)) end)
   end
  end
 end
 out.standing=standing;out.marked=marked
elseif p.phase=='build' then
 local pool={}
 for _,i in ipairs(df.global.world.items.other.BLOCKS) do
  if free_block(i) and i:getMaterial()==p.mat.type and i:getMaterialIndex()==p.mat.index then pool[#pool+1]=i end
 end
 -- 0.100.173: only blocks a builder can walk to. City rulers 2 waited hours on 14 walls whose blocks lay where nobody
 -- could reach them (one at 110,14,126, on no walkable ground); no builder ever took those jobs.
 local function stand(t)   -- the floor a builder stands on beside a ring tile
  for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
   local q=xyz2pos(t.x+d[1],t.y+d[2],t.z)
   if dfhack.maps.getWalkableGroup(q)~=0 then return q end
  end
 end
 local function reach(item,q)
  local ip=xyz2pos(dfhack.items.getPosition(item))
  return q and ip.x>=0 and dfhack.maps.canWalkBetween(ip,q)
 end
 local ref
 for _,t in ipairs(p.ring) do ref=ref or stand(t) end
 do local ok={} for _,i in ipairs(pool) do if reach(i,ref) then ok[#ok+1]=i else out.unreachable=(out.unreachable or 0)+1 end end pool=ok end
 local walls,placed,waiting=0,0,0
 for _,t in ipairs(p.ring) do
  local pos=xyz2pos(t.x,t.y,t.z)
  if built(t.x,t.y,t.z) then walls=walls+1
  elseif pocket(t.x,t.y,t.z) then
   -- 0.100.169: a dug corner walled on all four sides can only be built from a diagonal, and suspendmanager keeps
   -- such a job suspended for ever (seen on the offices, 2026-12-16): give it up; the room is closed without it.
   local b=dfhack.buildings.findAtTile(pos)
   if b and p.act then dfhack.buildings.deconstruct(b) end
   out.corners=(out.corners or 0)+1
  elseif dfhack.buildings.findAtTile(pos) then waiting=waiting+1
   -- A waiting wall whose block cannot be reached, and nobody at it, is taken down to be placed again.
   local b=dfhack.buildings.findAtTile(pos) local j=b.jobs[0]
   if j and not dfhack.job.getWorker(j) and #j.items>0 and not reach(j.items[0].item,stand(t)) then
    out.redo=(out.redo or 0)+1
    if p.act then dfhack.buildings.deconstruct(b) end
   end
  elseif shape(t.x,t.y,t.z)~='WALL' then
   local item=table.remove(pool)
   if item and p.act then
    local ok,b=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Construction,subtype=df.construction_type.Wall,pos=pos,items={item}})
    if ok and b then placed=placed+1 end
   elseif not item then out.short=(out.short or 0)+1 end
  end
 end
 out.walls=walls;out.placed=placed;out.waiting=waiting;out.of=#p.ring
elseif p.phase=='engrave' then
 local engraved={}
 local ok,list=pcall(function() return df.global.world.event.engravings end)
 if not ok then ok,list=pcall(function() return df.global.world.engravings end) end
 for _,e in ipairs(ok and list or {}) do engraved[key(e.pos.x,e.pos.y,e.pos.z)]=true end
 local done,marked=0,0
 for _,t in ipairs(p.ring) do
  if engraved[key(t.x,t.y,t.z)] then done=done+1
  elseif pocket(t.x,t.y,t.z) then out.corners=(out.corners or 0)+1
  elseif built(t.x,t.y,t.z) then
   local f=dfhack.maps.getTileFlags(t.x,t.y,t.z)
   if p.act and f and f.smooth==0 then f.smooth=2;dfhack.maps.getTileBlock(t.x,t.y,t.z).flags.designated=true;marked=marked+1 end
  end
 end
 out.engraved=done;out.marked=marked;out.of=#p.ring
end
print('POLISH_RESULT:'..json.encode(out))
