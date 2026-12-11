-- Walls built into an open level so its rooms are walled (0.100.74; owner 2026-12-10 22:10 on the layout page:
-- the repair of level 137 approved, "make sure the bedrooms are reachable by new corridors if necessary").
-- `p`: save, site, z, walls = {{x,y},...}, doors = {{x,y},...}, act. Builds stone-block walls and doors only
-- on open floor with nothing on it, and only if every bed reachable on the level before stays reachable.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local B=df.building_type
local z=p.z
local out={z=z,walls=0,doors=0,skipped={},unreachable={},status='checked'}
local solid={}
for _,w in ipairs(p.walls) do solid[w[1]..','..w[2]]=true end
local function key(x,y) return x..','..y end
local function free_floor(x,y)
 local tt=dfhack.maps.getTileType(x,y,z) local f=dfhack.maps.getTileFlags(x,y,z)
 if not tt or f.hidden or f.flow_size>0 then return false end
 if df.tiletype.attrs[tt].shape~=df.tiletype_shape.FLOOR then return false end
 local b=dfhack.buildings.findAtTile(xyz2pos(x,y,z))
 return not b or b:getType()==B.Civzone or b:getType()==B.Stockpile
end
local function passable(x,y,planned)
 if planned and solid[key(x,y)] then return false end
 local tt=dfhack.maps.getTileType(x,y,z) local f=dfhack.maps.getTileFlags(x,y,z)
 if not tt or f.hidden then return false end
 local s=df.tiletype.attrs[tt].shape
 if s==df.tiletype_shape.WALL or s==df.tiletype_shape.EMPTY or s==df.tiletype_shape.NONE then return false end
 local b=dfhack.buildings.findAtTile(xyz2pos(x,y,z))
 if b and b:getType()==B.Construction then return false end
 return true
end
local function reach(planned)
 local seen,stack={},{}
 for _,s in ipairs(p.start or {}) do stack[#stack+1]=s end
 while #stack>0 do local c=table.remove(stack) local k=key(c[1],c[2])
  if not seen[k] and passable(c[1],c[2],planned) then seen[k]=true
   for _,d in ipairs{{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}} do
    local nx,ny=c[1]+d[1],c[2]+d[2]
    if nx>=p.x1 and nx<=p.x2 and ny>=p.y1 and ny<=p.y2 then stack[#stack+1]={nx,ny} end end end end
 return seen
end
local before,after=reach(false),reach(true)
for _,b in ipairs(df.global.world.buildings.other.BED) do
 if b.z==z and b.centerx>=p.x1 and b.centerx<=p.x2 and b.centery>=p.y1 and b.centery<=p.y2 then
  local k=key(b.centerx,b.centery)
  if before[k] and not after[k] then table.insert(out.unreachable,{b.centerx,b.centery}) end end end
for _,w in ipairs(p.walls) do if not free_floor(w[1],w[2]) then table.insert(out.skipped,{w[1],w[2]}) end end
for _,d in ipairs(p.doors) do if not free_floor(d[1],d[2]) then table.insert(out.skipped,{d[1],d[2],'door'}) end end
if #out.unreachable>0 then out.status='refused: beds would be cut off'
elseif #out.skipped>0 then out.status='refused: tiles not free'
elseif p.act then
 for _,w in ipairs(p.walls) do
  local b,err=dfhack.buildings.constructBuilding{type=B.Construction,subtype=df.construction_type.Wall,pos=xyz2pos(w[1],w[2],z),
   filters={{item_type=df.item_type.BLOCKS,vector_id=df.job_item_vector_id.BLOCKS,quantity=1}}}
  if b then out.walls=out.walls+1 else out.error=tostring(err) end end
 for _,d in ipairs(p.doors) do
  local b,err=dfhack.buildings.constructBuilding{type=B.Door,pos=xyz2pos(d[1],d[2],z)}
  if b then out.doors=out.doors+1 else out.error=tostring(err) end end
 out.status='planned'
else out.status='would build' end
print('REPAIR_RESULT:'..json.encode(out))
