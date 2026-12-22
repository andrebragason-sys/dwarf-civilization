-- Where a well fed from wet stone could be dug (0.100.379; owner 2026-12-22 12:28: "dig into the aquifer (without touching the
-- river sides or beneath it) and get a steady small stream of water"). Read only: it finds places, it marks nothing.
-- `p`: save, site, comb (the wet level the tunnels lie on: the lowest of that aquifer), levels={well levels to try, all under
-- the wet stone}, turns={{door={x,y}, well={x,y}, tiles={{x,y,f}}}} (the work turned and mirrored; f = 1 tunnels, 2 shaft,
-- 3 corner, 4 well room, 5 cistern, 6 deep), most, slice (seconds).
-- The door tile is a hall's own floor. Rock no dwarf has seen counts as rock and is never looked into. All keeps a tile of rock
-- from what is dug, built or wet; the tunnels keep four tiles from open water seen on their level or the four above it, so
-- they lie neither beside the river nor under it.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local X,Y=dfhack.maps.getTileSize()
local T=df.tiletype.attrs
local function shape(x,y,z) local t=dfhack.maps.getTileType(x,y,z) if t then return df.tiletype_shape[T[t].shape],df.tiletype_material[T[t].material] end end
-- A finished hall: smoothed or laid floor. The dug-out ore veins are walked too, but nobody wants the town's well in one.
local function finished(x,y,z) local t=dfhack.maps.getTileType(x,y,z) local a=t and T[t]
 return a and df.tiletype_shape[a.shape]=='FLOOR' and (df.tiletype_special[a.special]=='SMOOTH' or df.tiletype_material[a.material]=='CONSTRUCTION') end
local memo={}
local function rock(x,y,z)
 local k=(z*Y+y)*X+x local v=memo[k] if v~=nil then return v end
 v=false
 if x>=1 and y>=1 and x<X-1 and y<Y-1 then local f=dfhack.maps.getTileFlags(x,y,z)
  if f then if f.hidden then v=true else local s,m=shape(x,y,z) v=s=='WALL' and m~='CONSTRUCTION' and m~='TREE' and f.flow_size==0 end end end
 memo[k]=v return v
end
local function clear(x,y,z) for dx=-1,1 do for dy=-1,1 do if not rock(x+dx,y+dy,z) then return false end end end return true end
local open={} for z=p.comb,p.comb+4 do for y=0,Y-1 do for x=0,X-1 do local f=dfhack.maps.getTileFlags(x,y,z)
 if f and not f.hidden and f.flow_size>0 then for dx=-4,4 do for dy=-4,4 do open[(y+dy)*X+x+dx]=true end end end end end end
local count,home={},nil
for _,u in ipairs(dfhack.units.getCitizens(true)) do local g=dfhack.maps.getWalkableGroup(u.pos) if g~=0 then count[g]=(count[g] or 0)+1 if not home or count[g]>count[home] then home=g end end end
-- Where the dwarves gather: a well is worth most near a meeting hall, a tavern or a hospital.
local meet={} for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do local n=df.civzone_type[b.type]
 if n=='MeetingHall' or n=='DiningHall' or n=='Hospital' then meet[#meet+1]={math.floor((b.x1+b.x2)/2),math.floor((b.y1+b.y2)/2),b.z} end end
-- A passage is three tiles wide (owner, 2026-12-16), with rock on both sides of it.
local function wide(x,y,z,v) for s=-2,2 do if not rock(x+v[2]*s,y+v[1]*s,z) then return false end end return true end
local cand,halls={},0
for _,z in ipairs(p.levels) do for y=2,Y-3 do for x=2,X-3 do local f=dfhack.maps.getTileFlags(x,y,z)
 if f and not f.hidden and not f.outside and dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==home and finished(x,y,z)
  and (rock(x+1,y,z) or rock(x-1,y,z) or rock(x,y+1,z) or rock(x,y-1,z)) and not dfhack.buildings.findAtTile(x,y,z) and #(dfhack.buildings.findCivzonesAt(xyz2pos(x,y,z)) or {})==0 then
  local d for _,m in ipairs(meet) do local e=math.abs(m[1]-x)+math.abs(m[2]-y)+4*math.abs(m[3]-z) if not d or e<d then d=e end end
  halls=halls+1
  -- The door may stand a straight passage away from the hall, up to p.reach tiles of plain rock.
  for _,v in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do for k=0,p.reach or 24 do
   if k>0 and not (k==1 and rock(x+v[1],y+v[2],z) or k>1 and wide(x+v[1]*k,y+v[2]*k,z,v)) then break end
   if k%3==0 then cand[#cand+1]={x=x+v[1]*k,y=y+v[2]*k,z=z,d=(d or 999)+k,k=k,hall={x,y}} end end end end end end end
table.sort(cand,function(a,b) if a.d~=b.d then return a.d<b.d end if a.z~=b.z then return a.z>b.z end if a.x~=b.x then return a.x<b.x end return a.y<b.y end)
local out={halls=halls,doors=#cand,tried=0,sites={}} local t0=os.clock()
for _,c in ipairs(cand) do if #out.sites>=(p.most or 8) or os.clock()-t0>(p.slice or 1) then break end
 local far=true for _,s in ipairs(out.sites) do if s.level==c.z and math.abs(s.door[1]-c.x)+math.abs(s.door[2]-c.y)<12 then far=false break end end
 if far then for ti,t in ipairs(p.turns) do
  out.tried=out.tried+1
  local ox,oy=c.x-t.door[1],c.y-t.door[2] local ok=true
  for _,q in ipairs(t.tiles) do local x,y,f=ox+q[1],oy+q[2],q[3]
   if not (f==4 and x==c.x and y==c.y) then
    local a,b=c.z+4-f,c.z+4-f if f==1 then a,b=p.comb,p.comb elseif f==2 then a,b=p.comb-1,c.z+2 end
    local near=c.k==0 and f==4 and math.max(math.abs(x-c.x),math.abs(y-c.y))<=1
    for z=a,b,-1 do if not (near and rock(x,y,z) or not near and clear(x,y,z)) or (f<=2 and open[y*X+x]) then ok=false break end end
    if not ok then break end end end
  if ok then out.sites[#out.sites+1]={level=c.z,turn=ti,ox=ox,oy=oy,door={c.x,c.y},hall=c.hall,passage=math.max(0,c.k-1),near=c.d} break end
 end end end
out.secs=os.clock()-t0
print('WELLSITE_RESULT:'..json.encode(out))
