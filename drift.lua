-- An exploration drift (0.100.152; owner 2026-12-16 00:04: "continue figuring out ways of getting to the depths ... until
-- it can get down there"). A mine level's gallery is a narrow cross, so a new stair can only be cut as far from the
-- water as the cross reaches (Brassvessels' best was six tiles from the lake). A player drives a tunnel the other way
-- first. `p`: save, site, z (the dry level), tiles (its dug gallery), length, avoid ({x,y} of stairs given up).
-- From the gallery's dug tiles, eight directions each: the tunnel whose far end lies farthest from any water the
-- dwarves have seen on this level and the six below, with no seen water within two tiles of its course and every
-- tile on the map. Fair play: only seen tiles count; hidden rock is dug blind.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local L=p.length or 24
local mx,my=dfhack.maps.getTileSize()
local water={}
local cx,cy=p.tiles[1].x,p.tiles[1].y
for z=p.z,p.z-6,-1 do
 for x=math.max(0,cx-70),math.min(mx-1,cx+70) do for y=math.max(0,cy-70),math.min(my-1,cy+70) do
  local f=dfhack.maps.getTileFlags(x,y,z)
  if f and not f.hidden and f.flow_size>0 then water[#water+1]={x,y,z} end
 end end
end
local function dist(x,y)
 local d=99
 for _,w in ipairs(water) do d=math.min(d,math.max(math.abs(w[1]-x),math.abs(w[2]-y))) end
 for _,a in ipairs(p.avoid or {}) do d=math.min(d,math.max(math.abs(a.x-x),math.abs(a.y-y))) end
 return d
end
local DIRS={{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}}
local best,bscore=nil,-1
local origins={}
for i,t in ipairs(p.tiles) do
 local tt=dfhack.maps.getTileType(t.x,t.y,p.z)
 local sh=tt and df.tiletype_shape[df.tiletype.attrs[tt].shape]
 if sh=='FLOOR' and i%3==1 then origins[#origins+1]=t end
end
for _,o in ipairs(origins) do
 for _,d in ipairs(DIRS) do
  local ok,path=true,{}
  for k=1,L do
   local x,y=o.x+d[1]*k,o.y+d[2]*k
   if x<2 or y<2 or x>mx-3 or y>my-3 then ok=false break end
   for ox=-2,2 do for oy=-2,2 do
    local f=dfhack.maps.getTileFlags(x+ox,y+oy,p.z)
    if f and not f.hidden and f.flow_size>0 then ok=false end
   end end
   if not ok then break end
   path[#path+1]={x=x,y=y,z=p.z}
  end
  if ok then
   local e=path[#path]
   local s=dist(e.x,e.y)
   if s>bscore then best,bscore=path,s end
  end
 end
end
print('DRIFT_RESULT:'..json.encode({tiles=best,distance=bscore,water=#water,origins=#origins}))
