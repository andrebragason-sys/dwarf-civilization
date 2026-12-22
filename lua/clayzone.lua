-- Pottery's first step (0.100.328; owner 2026-12-21 10:06 "implement everything that is left": pottery). As a player
-- does: a clay collection zone on clay soil under the roof, where the dwarves can walk. Clay soils are the layers whose
-- material is a clay (clay, sandy or silty clay, clay loams, fire clay); only tiles the dwarves can see are looked at.
-- The search walks the map's blocks from the top down in slices of under 0.3 s a pass and is kept between passes.
-- `p`: save, site, act. Result: zone (its id, once there is one), made, searching, at.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={}
-- 0.100.337: a clay pit never in another zone's ground (the first was laid in the manager's office): one that is, is
-- taken away and another found.
local function zoned(x,y,z,except)
 local ok,list=pcall(dfhack.buildings.findCivzonesAt,xyz2pos(x,y,z))
 if not ok or not list then return false end
 for _,b in ipairs(list) do if b.id~=except then return true end end
 return false
end
local clay={}
-- 0.100.370: only soils that can be fired are clay to the game. A name with CLAY in it was enough before, so the pit lay on
-- silty clay loam and 'Collect clay' was called off 54 times for want of a valid zone; such a pit is taken up and another found.
for i,m in ipairs(df.global.world.raws.inorganics.all) do
 if not m.material.flags.IS_STONE then for _,c in ipairs(m.material.reaction_product.id) do if c.value=='FIRED_MAT' then clay[i]=true end end end
end
local function claymat(x,y,z,des)
 local rx,ry=dfhack.maps.getTileBiomeRgn(xyz2pos(x,y,z))
 local ok,rb=pcall(dfhack.maps.getRegionBiome,rx,ry)
 if not ok or not rb then return false end
 local gb=df.world_geo_biome.find(rb.geo_index)
 local layer=gb and gb.layers[des.geolayer_index]
 return layer and clay[layer.mat_index] or false
end
for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 if b.type==df.civzone_type.ClayCollection then
  local des=dfhack.maps.getTileFlags(b.x1,b.y1,b.z)
  local poor=not des or not claymat(b.x1,b.y1,b.z,des)
  if (poor or zoned(b.x1,b.y1,b.z,b.id)) and p.act then pcall(dfhack.buildings.deconstruct,b);out.moved=true;out.poor=poor or nil;rawset(_G,'claude_clay',nil)
  else out.zone=b.id end
 end
end
if out.zone then print('CLAYZONE_RESULT:'..json.encode(out)) return end
local home
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
 if f and not f.outside then home=u.pos;break end
end
local group=home and dfhack.maps.getWalkableGroup(home) or 0
local X,Y,Z=df.global.world.map.x_count,df.global.world.map.y_count,df.global.world.map.z_count
-- From just above the highest dwarf down: the open sky above holds no floor.
local top=0
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do if u.pos.z>top then top=u.pos.z end end
local st=rawget(_G,'claude_clay') or {z=math.min(Z-1,top+2),bx=0,by=0}
rawset(_G,'claude_clay',st)
local function good(x,y,z)
 local b=dfhack.maps.getTileBlock(x,y,z)
 if not b then return false end
 local des=b.designation[x%16][y%16]
 -- Underground only (not a patch of shade on the surface): the dwarves dig clay in the fort.
 if des.hidden or des.outside or not des.subterranean or des.flow_size>0 then return false end
 local a=df.tiletype.attrs[b.tiletype[x%16][y%16]]
 if a.material~=df.tiletype_material.SOIL or a.shape~=df.tiletype_shape.FLOOR then return false end
 if dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))~=group or dfhack.buildings.findAtTile(x,y,z) or zoned(x,y,z) then return false end
 return claymat(x,y,z,des)
end
local t0=os.clock()
local found
while not found and st.z>=0 and os.clock()-t0<0.25 do
 local b=dfhack.maps.getTileBlock(st.bx,st.by,st.z)
 if b then
  for x=0,15 do for y=0,15 do
   if not found and good(st.bx+x,st.by+y,st.z) then found={st.bx+x,st.by+y,st.z} end
  end end
 end
 st.bx=st.bx+16
 if st.bx>=X then st.bx=0;st.by=st.by+16 end
 if st.by>=Y then st.by=0;st.z=st.z-1 end
end
out.searching=not found and st.z>=0
out.at=st.z
if not found and st.z<0 then out.none=true;rawset(_G,'claude_clay',nil) end
if found then
 -- As wide as the clay floor runs from the tile found, up to 3x3.
 local x,y,z=found[1],found[2],found[3]
 local w,h=1,1
 if good(x+1,y,z) and good(x+2,y,z) then w=3 elseif good(x+1,y,z) then w=2 end
 local rowok=function(dy) for dx=0,w-1 do if not good(x+dx,y+dy,z) then return false end end return true end
 if rowok(1) and rowok(2) then h=3 elseif rowok(1) then h=2 end
 out.found={x=x,y=y,z=z,w=w,h=h}
 if p.act then
  local ok=pcall(reqscript('quickfort').apply_blueprint,{mode='zone',data='c('..w..'x'..h..')',pos=xyz2pos(x,y,z)})
  out.made=ok
  rawset(_G,'claude_clay',nil)
 end
end
print('CLAYZONE_RESULT:'..json.encode(out))
