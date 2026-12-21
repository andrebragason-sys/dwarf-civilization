-- A site for a memorial or crypt hall (0.100.313): the eight places off the mine galleries were all refused (dug or
-- built ground there). Searches the given levels near the fort's stair for a round or diamond hall of solid rock (every
-- tile the dwarves can see is natural wall, nothing built, no aquifer; hidden tiles are dug blind and not looked into)
-- with a way in: a straight tunnel along one axis from the hall's edge to dug floor the dwarves can walk to, at most
-- twelve tiles. A slice of the search a pass (under 0.3 s), resumed where it stopped.
-- `p`: zs (levels), cx, cy (where to search round), span (how far each way), reach (11 round / 14 diamond), shape, key.
local json=require('json')
local st=rawget(_G,'claude_hallsite') or {}
rawset(_G,'claude_hallsite',st)
if st.key~=p.key then st.key=p.key;st.zi=1;st.cx=nil;st.cy=nil end
local reach,shape=p.reach,p.shape
local function inside(u,v) if shape=='round' then return u*u+v*v<=reach*reach+reach else return math.abs(u)+math.abs(v)<=reach end end
local home
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
 if f and not f.outside then home=u.pos;break end
end
local group=home and dfhack.maps.getWalkableGroup(home) or 0
local X,Y=df.global.world.map.x_count,df.global.world.map.y_count
local function solid(x,y,z)
 if x<2 or y<2 or x>=X-2 or y>=Y-2 then return false end
 local f=dfhack.maps.getTileFlags(x,y,z)
 if not f then return false end
 if f.hidden then return true end
 if f.water_table or f.flow_size>0 then return false end
 local tt=dfhack.maps.getTileType(x,y,z)
 local a=tt and df.tiletype.attrs[tt]
 if not a or a.shape~=df.tiletype_shape.WALL or a.material==df.tiletype_material.CONSTRUCTION then return false end
 if dfhack.buildings.findAtTile(x,y,z) then return false end
 return true
end
local function site_ok(cx,cy,z)
 for u=-reach-1,reach+1 do for v=-reach-1,reach+1 do
  if inside(u,v) or inside(u-1,v) or inside(u+1,v) or inside(u,v-1) or inside(u,v+1) then
   if not solid(cx+u,cy+v,z) then return false end
  end
 end end
 return true
end
local function way_in(cx,cy,z)
 local best
 for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
  local k=reach
  while inside(d[1]*(k+1),d[2]*(k+1)) do k=k+1 end   -- the hall's edge along this axis
  local path={}
  for s=1,12 do
   local x,y=cx+d[1]*(k+s),cy+d[2]*(k+s)
   local f=dfhack.maps.getTileFlags(x,y,z)
   if not f or f.hidden then break end
   local tt=dfhack.maps.getTileType(x,y,z)
   local a=tt and df.tiletype.attrs[tt]
   if a and (a.shape==df.tiletype_shape.FLOOR or a.shape==df.tiletype_shape.STAIR_UPDOWN or a.shape==df.tiletype_shape.STAIR_UP
     or a.shape==df.tiletype_shape.STAIR_DOWN) and dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==group and group>0 then
    if #path>=1 and (not best or #path<#best) then best=path end
    break
   end
   if not solid(x,y,z) then break end
   table.insert(path,{x=x,y=y,z=z})
  end
 end
 return best
end
local out={state='searching'}
local t0=os.clock()
while st.zi<=#p.zs and os.clock()-t0<0.3 do
 local z=p.zs[st.zi]
 st.cy=st.cy or (p.cy-p.span)
 st.cx=st.cx or (p.cx-p.span)
 local found
 while st.cy<=p.cy+p.span and os.clock()-t0<0.3 do
  if site_ok(st.cx,st.cy,z) then
   local w=way_in(st.cx,st.cy,z)
   if w then found={cx=st.cx,cy=st.cy,z=z,way=w} end
  end
  st.cx=st.cx+3
  if st.cx>p.cx+p.span then st.cx=p.cx-p.span;st.cy=st.cy+3 end
  if found then break end
 end
 if found then out={state='found',site=found};rawset(_G,'claude_hallsite',{}) break end
 if st.cy>p.cy+p.span then st.zi=st.zi+1;st.cx=nil;st.cy=nil end
end
if out.state=='searching' and st.zi>#p.zs then out.state='none';rawset(_G,'claude_hallsite',{}) end
out.level=p.zs[st.zi]
print('HALLSITE_RESULT:'..json.encode(out))
