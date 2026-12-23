-- A place for a well over a cavern lake (0.100.427; the owner, 2026-12-23 00:02, asked whether to dig one now and keep looking for
-- the aquifer: "it should do both"). Only water and rock the dwarves have seen are read; ground they have not seen is dug blind.
-- The well stands in a room of its own beside a hallway of the fort: a corridor three wide, a chamber five by five, the shaft in its
-- middle over the lake, and beside the shaft a stair by which the miners open it a level at a time. A hatch over that stair is
-- locked when the shaft is through, so that nothing climbs out of the cavern by it.
-- `p`: save, site, rooms ({"x,y,z"=true}: the fort's rooms, never to be cut into), top (highest level to look at), far (longest corridor).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={lakes=0}
local FAR=p.far or 30
local mx,my=dfhack.maps.getTileSize()
local function flags(x,y,z) return dfhack.maps.getTileFlags(x,y,z) end
local function attrs(x,y,z) local t=dfhack.maps.getTileType(x,y,z) return t and df.tiletype.attrs[t] end
local function shape(x,y,z) local a=attrs(x,y,z) return a and df.tiletype_shape[a.shape] end
local DIG={STONE=true,SOIL=true,MINERAL=true,LAVA_STONE=true}
-- Rock, seen or not: nothing dug, nothing built, no water seen in it.
local function rock(x,y,z)
 if x<2 or y<2 or x>=mx-2 or y>=my-2 or (p.rooms or {})[x..','..y..','..z] then return false end
 local f=flags(x,y,z) if not f then return false end
 if f.hidden then return f.dig==df.tile_dig_designation.No end
 local a=attrs(x,y,z)
 return df.tiletype_shape[a.shape]=='WALL' and DIG[df.tiletype_material[a.material]]==true and not f.water_table and f.dig==df.tile_dig_designation.No
end
local group
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do local f=flags(u.pos.x,u.pos.y,u.pos.z) local g=dfhack.maps.getWalkableGroup(u.pos) if f and f.subterranean and g~=0 then group=g break end end
local function hall(x,y,z)
 if (p.rooms or {})[x..','..y..','..z] then return false end
 local f=flags(x,y,z)
 return f and not f.hidden and f.subterranean and not f.outside and shape(x,y,z)=='FLOOR' and dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==group
  and not dfhack.buildings.findAtTile(x,y,z) and #(dfhack.buildings.findCivzonesAt(xyz2pos(x,y,z)) or {})==0
end
local best
if group then
 for _,b in ipairs(df.global.world.map.map_blocks) do
  local wz=b.map_pos.z
  if wz<(p.top or 0)-1 then for i=0,15,2 do for j=0,15,2 do
   local d=b.designation[i][j]
   local x,y=b.map_pos.x+i,b.map_pos.y+j
   if not d.hidden and not d.outside and d.subterranean and d.flow_size>=6 and not d.liquid_type and not d.water_salt then
    local under=flags(x,y,wz-1)
    local deep=under and not under.hidden and under.flow_size>=6   -- two levels of water: it is not drunk dry
    if deep then
     out.lakes=out.lakes+1
     -- The lowest rock over the water.
     local c for z=wz+1,(p.top or 0) do local f=flags(x,y,z) if f.hidden or shape(x,y,z)=='WALL' then c=z break end
      local s=shape(x,y,z) if not (s=='EMPTY' or s=='RAMP_TOP') or f.flow_size>0 then break end end
     if c then for L=c+1,(p.top or 0) do
      -- The dug-out column, from the chamber's floor down.
      local col=true for z=c,L do if not rock(x,y,z) then col=false break end end
      if not col then break end
      for _,d4 in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
       local dx,dy=d4[1],d4[2]
       local n
       for k=3,FAR do
        if best and k+2*(L-c)>=best.cost then break end
        local a,m,e=hall(x+dx*k-dy,y+dy*k-dx,L),hall(x+dx*k,y+dy*k,L),hall(x+dx*k+dy,y+dy*k+dx,L)
        if a and m and e then n=k break end
        -- a hand's breadth of rock is left between the corridor and any room beside it
        local r=p.rooms or {}
        if r[(x+dx*k-2*dy)..','..(y+dy*k-2*dx)..','..L] or r[(x+dx*k+2*dy)..','..(y+dy*k+2*dx)..','..L] then break end
        if not (rock(x+dx*k-dy,y+dy*k-dx,L) and rock(x+dx*k,y+dy*k,L) and rock(x+dx*k+dy,y+dy*k+dx,L)) then break end
       end
       if n then
        local ok=true
        for u=-3,3 do for v=-3,3 do   -- the chamber and its walls
         local wx,wy=x+u,y+v
         local along=(dx~=0 and u*dx or v*dy)
         if ok and along<n and not rock(wx,wy,L) then ok=false end end end
        -- The miners' stair, on the side away from the hallway: rock all the way down to the cavern's ceiling.
        local sx,sy=x-dx,y-dy
        for z=c,L do if not rock(sx,sy,z) then ok=false break end end
        if ok then best={cost=n+2*(L-c),x=x,y=y,L=L,c=c,water=wz,n=n,dx=dx,dy=dy,sx=sx,sy=sy} end
       end
      end
     end end
    end
   end
  end end end
 end
end
if best then
 local b=best
 local dig,seen={},{}
 local function add(x,y,z,how) local k=x..','..y..','..z if not seen[k] then seen[k]=true dig[#dig+1]={x=x,y=y,z=z,dig=how} end end
 seen[b.x..','..b.y..','..b.L]=true   -- the shaft's own tile is opened by the channels
 for z=b.L,b.c,-1 do add(b.sx,b.sy,z,z==b.L and 'DownStair' or z==b.c and 'UpStair' or 'UpDownStair') end
 for k=b.n-1,3,-1 do for w=-1,1 do add(b.x+b.dx*k+b.dy*w,b.y+b.dy*k+b.dx*w,b.L,'Default') end end
 for u=-2,2 do for v=-2,2 do add(b.x+u,b.y+v,b.L,'Default') end end
 local stages={dig}
 -- 0.100.428: every level but the last at once, each from its own step of the stair; the last, into the cavern, when the hatch stands.
 local shaft={} for z=b.L,b.c+1,-1 do shaft[#shaft+1]={x=b.x,y=b.y,z=z,dig='Channel'} end
 stages[#stages+1]=shaft stages[#stages+1]={{x=b.x,y=b.y,z=b.c,dig='Channel'}}
 out.lake={kind='lake',start={x=b.x+b.dx*b.n,y=b.y+b.dy*b.n,z=b.L},well={x=b.x,y=b.y,z=b.L},stages=stages,hatch={x=b.sx,y=b.sy,z=b.L},
  water=b.water,corridor=b.n-3,ceiling=b.c}
elseif out.lakes==0 then out.why='no deep water seen in a cavern'
else out.why='no hallway within reach of the lake' end
print('LAKE_RESULT:'..json.encode(out))
