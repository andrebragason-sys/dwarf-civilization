-- Where a stair to the deep quarries may go down (0.100.471; the owner, 2026-12-23 11:40: "make quarries around and below the cavern").
-- `p`: save, site, mode. 'find': z0 (the fort's lowest floor), down (levels), keep ({x: [[y1,y2],...]} the floor's own plan), near {x,y},
-- far (tiles the stair keeps from the cavern as the dwarves have seen it). From every floor tile of z0 that is walked, no room and no
-- building, a tunnel of six tiles straight out into solid rock, and the stair at its end: nothing the dwarves know of round it on any
-- level may be open, wet or part of a cavern. An aquifer is no hindrance in a stair (its walls are built up as it goes down).
-- 'watch': the hatch over the stair; whether what lies under it reaches the cavern. Unseen tiles are never looked into.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json') local out={}
if p.mode=='watch' then
 local under=CHOKE.below(p.hatch.x,p.hatch.y,p.hatch.z) out.cavern=under.cavern out.tiles=under.n
 local b=dfhack.buildings.findAtTile(p.hatch.x,p.hatch.y,p.hatch.z) local is=b and b:getType()==df.building_type.Hatch
 out.hatch=is or false if is and under.cavern then b.door_flags.forbidden=true out.locked=true end
 print('QUARRYWAY_RESULT:'..json.encode(out)) return
end
local mx,my=dfhack.maps.getTileSize()
local home for _,b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do if not home and b:getBuildStage()>=b:getMaxBuildStage() then home=xyz2pos(b.centerx,b.centery,b.z) end end
if not home then print('QUARRYWAY_RESULT:'..json.encode(out)) return end
-- Ground the fort already walks as deep as a quarry may lie, and no cavern: no other way is wanted.
for z=p.top,math.max(1,p.top-10),-1 do for bx=0,mx-1,16 do for by=0,my-1,16 do local b=not out.walked and dfhack.maps.getTileBlock(bx,by,z)
 if b then for i=0,15 do for j=0,15 do local d=b.designation[i][j] if not out.walked and b.walkable[i][j]>0 and not d.hidden and not d.feature_global and dfhack.maps.canWalkBetween(home,xyz2pos(bx+i,by+j,z)) then out.walked=true end end end end end end end
if out.walked then print('QUARRYWAY_RESULT:'..json.encode(out)) return end
-- What the dwarves know under the floor: 1 a cavern, 2 any other open or watery tile, as a map seen from above.
local bad,cave={},{} for x=0,mx-1 do bad[x]={} cave[x]={} end
local low
for z=p.z0-1,math.max(1,p.z0-p.down),-1 do for bx=0,mx-1,16 do for by=0,my-1,16 do local b=dfhack.maps.getTileBlock(bx,by,z)
 if b then for i=0,15 do for j=0,15 do local d=b.designation[i][j] if not d.hidden then
  local a=df.tiletype.attrs[b.tiletype[i][j]]
  if df.tiletype_shape[a.shape]~='WALL' or d.flow_size>0 then bad[bx+i][by+j]=true if d.feature_global then cave[bx+i][by+j]=true low=math.min(low or z,z) end end end end end end end end end
out.cavern_low=low
-- How far every column lies from the cavern (steps in eight directions, up to 40).
local dist,edge={},{} for x=0,mx-1 do dist[x]={} for y in pairs(cave[x]) do dist[x][y]=0 edge[#edge+1]={x,y} end end
for n=1,40 do local new={} for _,q in ipairs(edge) do for dx=-1,1 do for dy=-1,1 do local x,y=q[1]+dx,q[2]+dy
 if x>=0 and y>=0 and x<mx and y<my and not dist[x][y] then dist[x][y]=n new[#new+1]={x,y} end end end end edge=new end
local keep=function(x,y) for _,r in ipairs((p.keep or {})[tostring(x)] or {}) do if y>=r[1]-1 and y<=r[2]+1 then return true end end return false end
local function rock(x,y,z) local f=dfhack.maps.getTileFlags(x,y,z) if not f then return false end if f.hidden then return true end
 local a=df.tiletype.attrs[dfhack.maps.getTileType(x,y,z)] return df.tiletype_shape[a.shape]=='WALL' and not f.water_table and df.tiletype_material[a.material]~='CONSTRUCTION' end
local found={}
for bx=0,mx-1,16 do for by=0,my-1,16 do local b=dfhack.maps.getTileBlock(bx,by,p.z0) if b then for i=0,15 do for j=0,15 do
 if b.walkable[i][j]>0 and not b.designation[i][j].hidden and not b.designation[i][j].outside and b.occupancy[i][j].building==0 then local x,y=bx+i,by+j
  if df.tiletype_shape[df.tiletype.attrs[b.tiletype[i][j]].shape]=='FLOOR' then
  for _,d in ipairs{{1,0},{-1,0},{0,1},{0,-1}} do local cx,cy=x+6*d[1],y+6*d[2]
   if cx>=8 and cy>=8 and cx<mx-8 and cy<my-8 and rock(x+d[1],y+d[2],p.z0) and (dist[cx][cy] or 41)>=p.far then
    local ok=true
    for n=1,8 do for s=-2,2 do local tx,ty=x+n*d[1]+s*d[2],y+n*d[2]+s*d[1] if ok and ((n>1 or s==0) and (not rock(tx,ty,p.z0) or (n>1 and keep(tx,ty)))) then ok=false end end end
    if ok then for ax=cx-6,cx+6 do for ay=cy-6,cy+6 do if bad[ax] and bad[ax][ay] then ok=false end end end end
    if ok and #(dfhack.buildings.findCivzonesAt(xyz2pos(x,y,p.z0)) or {})==0 and dfhack.maps.canWalkBetween(home,xyz2pos(x,y,p.z0)) then
     found[#found+1]={x=x,y=y,cx=cx,cy=cy,far=dist[cx][cy] or 41,walk=math.abs(x-p.near.x)+math.abs(y-p.near.y)} end end end end end end end end end end
-- Far enough is far enough: past twenty tiles from the cavern the nearest to the main stair is best.
table.sort(found,function(a,b) local fa,fb=math.min(a.far,20),math.min(b.far,20) if fa~=fb then return fa>fb end if a.walk~=b.walk then return a.walk<b.walk end return a.x*1000+a.y<b.x*1000+b.y end)
-- The best few, each well apart from the others.
out.sites={} out.fits=#found
for _,f in ipairs(found) do local apart=true for _,g in ipairs(out.sites) do if math.abs(f.cx-g.cx)+math.abs(f.cy-g.cy)<24 then apart=false end end
 if apart and #out.sites<6 then out.sites[#out.sites+1]=f end end
print('QUARRYWAY_RESULT:'..json.encode(out))
