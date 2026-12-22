-- Where a river-fed well could be dug (0.100.375; owner 2026-12-22 10:09: "with this system we should be able to design wells
-- and cisterns and liquid systems"). Read only: it finds places, it marks nothing. `p`: save, site, river (the river's level),
-- levels={well levels to try}, turns={{tap={x,y}, bank={x,y}, river={x,y}, door={x,y}, tiles={{x,y,f}}}} (the work turned and
-- mirrored; f = 1 bank, 2 the tap's level, 3 shaft, 4 corner, 5 well room, 6 cistern, 7 deep), reach (longest corridor), most.
-- A river tile and its bank must have been seen. Rock no dwarf has seen counts as rock and is never looked into; everything
-- keeps one tile of rock from what is dug, built or wet.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local X,Y=dfhack.maps.getTileSize()
local T=df.tiletype.attrs
local function shape(x,y,z) local t=dfhack.maps.getTileType(x,y,z) return t and df.tiletype_shape[T[t].shape],t and df.tiletype_material[T[t].material] end
local memo={}
local function rock(x,y,z)
 local k=(z*Y+y)*X+x local v=memo[k] if v~=nil then return v end
 v=false
 if x>=1 and y>=1 and x<X-1 and y<Y-1 then local f=dfhack.maps.getTileFlags(x,y,z)
  if f then if f.hidden then v=true else local s,m=shape(x,y,z) v=s=='WALL' and m~='CONSTRUCTION' and m~='TREE' and f.flow_size==0 end end end
 memo[k]=v return v
end
local function clear(x,y,z) for dx=-1,1 do for dy=-1,1 do if not rock(x+dx,y+dy,z) then return false end end end return true end
-- The halls: floors the dwarves walk, by level, with nothing built or zoned on them.
local count,home={},nil
for _,u in ipairs(dfhack.units.getCitizens(true)) do local g=dfhack.maps.getWalkableGroup(u.pos) if g~=0 then count[g]=(count[g] or 0)+1 if not home or count[g]>count[home] then home=g end end end
local halls={} for _,z in ipairs(p.levels) do halls[z]={} for y=1,Y-2 do for x=1,X-2 do
 local f=dfhack.maps.getTileFlags(x,y,z)
 if f and not f.hidden and dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==home and shape(x,y,z)=='FLOOR' and not dfhack.buildings.findAtTile(x,y,z) and #(dfhack.buildings.findCivzonesAt(xyz2pos(x,y,z)) or {})==0 then halls[z][#halls[z]+1]={x,y} end end end end
local function corridor(x,y,z,h)   -- an elbow of clear rock from the door to a hall: along x first, or along y first
 for way=1,2 do local ok,cx,cy,path,n=true,x,y,{},0
  local function go(ax,ay) while ok and (ax and cx~=h[1] or ay and cy~=h[2]) do
    if ax then cx=cx+(h[1]>cx and 1 or -1) else cy=cy+(h[2]>cy and 1 or -1) end
    if cx==h[1] and cy==h[2] then return end
    if not rock(cx,cy,z) then ok=false end n=n+1 path[n]={cx,cy} end end
  if way==1 then go(true,false) go(false,true) else go(false,true) go(true,false) end
  if ok then return path end end
end
local cand={}
for y=2,Y-3 do for x=2,X-3 do local f=dfhack.maps.getTileFlags(x,y,p.river)
 if f and not f.hidden then local s,m=shape(x,y,p.river)
  if m=='RIVER' and f.flow_size>0 then for ti,t in ipairs(p.turns) do
   local ox,oy=x-t.river[1],y-t.river[2] local sx,sy=ox+t.tap[1],oy+t.tap[2]
   local sf=dfhack.maps.getTileFlags(sx,sy,p.river) local bx,by=ox+t.bank[1],oy+t.bank[2]
   if sf and not sf.hidden and rock(sx,sy,p.river) and shape(sx,sy,p.river+1)=='FLOOR' and shape(bx,by,p.river+1)=='FLOOR'
     and dfhack.maps.getWalkableGroup(xyz2pos(bx,by,p.river+1))==home and not dfhack.buildings.findAtTile(sx,sy,p.river+1) then
    local dx,dy=ox+t.door[1],oy+t.door[2]
    for _,z in ipairs(p.levels) do local best,h for _,q in ipairs(halls[z]) do local d=math.abs(q[1]-dx)+math.abs(q[2]-dy) if not best or d<best then best,h=d,q end end
     if best and best<=p.reach then cand[#cand+1]={d=best,z=z,t=ti,ox=ox,oy=oy,door={dx,dy},hall=h} end end
   end end end end end end
table.sort(cand,function(a,b) if a.d~=b.d then return a.d<b.d end return a.z>b.z end)
local out={tried=#cand,sites={}}
for _,c in ipairs(cand) do if #out.sites>=(p.most or 8) then break end
 local far=true for _,s in ipairs(out.sites) do if s.level==c.z and math.abs(s.ox-c.ox)+math.abs(s.oy-c.oy)<10 then far=false break end end
 if far then local ok=true local function zs(f) if f==2 then return p.river,p.river elseif f==3 then return p.river-1,c.z+2 elseif f==4 then return c.z+1,c.z+1 end return c.z+5-f,c.z+5-f end
  for _,q in ipairs(p.turns[c.t].tiles) do if q[3]>1 then local a,b=zs(q[3])
   for z=a,b,-1 do local x,y=c.ox+q[1],c.oy+q[2] if not (q[3]==2 and rock(x,y,z) or q[3]>2 and clear(x,y,z)) then ok=false break end end if not ok then break end end end
  if ok then local path=corridor(c.door[1],c.door[2],c.z,c.hall)
   if path then out.sites[#out.sites+1]={level=c.z,turn=c.t,ox=c.ox,oy=c.oy,door=c.door,hall=c.hall,corridor=#path,path=path} end end end end
print('SITE_RESULT:'..json.encode(out))
