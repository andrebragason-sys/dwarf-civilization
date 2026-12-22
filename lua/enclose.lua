-- Rooms walled in (0.100.339; owner 2026-12-21 19:14: "Offices and rooms with zones inside need to be enclosed (walled
-- aside from doors and windows)"). For every office, bedroom and dining room zone, the ring of tiles round it is looked at;
-- each open tile (a floor, shrub or sapling with nothing built on it) is closed as a player would: a door where the tile
-- is a way through (two or more open floors beyond it, outside the room), a wall where it is not. Constructions are
-- planned with buildingplan, so the masons build them from what is in store; at most p.most a pass.
-- `p`: save, site, act, most. Result: rooms (looked at), open (rooms not closed in), planned (walls, doors), left.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={rooms=0,open=0,walls=0,doors=0,left=0,examples={}}
-- 0.100.358: dormitories and barracks too (the plan check found the four overflow dormitories open on their mine
-- galleries). A barracks is never redrawn smaller: its squads' room assignments would be lost; its open side waits.
local KINDS={Office=true,Bedroom=true,DiningHall=true,Dormitory=true,Barracks=true}
local NOSHRINK={Barracks=true}
local function attrs(x,y,z) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype.attrs[tt] end
local function closed(x,y,z)
 local a=attrs(x,y,z)
 if not a then return true end
 if a.shape==df.tiletype_shape.WALL then return true end
 local b=dfhack.buildings.findAtTile(x,y,z)
 if b then
  local t=df.building_type[b:getType()]
  if t=='Door' or t:find('Window') or t=='Floodgate' or t=='Hatch' then return true end
  if t=='Construction' then return true end   -- a wall being built (or a floor: left as it is)
  return true                                 -- anything else built there is not ours to move
 end
 return false
end
local function openable(x,y,z)
 local a=attrs(x,y,z)
 if not a then return false end
 local sh=df.tiletype_shape[a.shape]
 local f=dfhack.maps.getTileFlags(x,y,z)
 return (sh=='FLOOR' or sh=='SHRUB' or sh=='SAPLING' or sh=='PEBBLES') and f and not f.hidden and f.flow_size==0
end
local function walk(x,y,z) local a=attrs(x,y,z) if not a then return false end local sh=df.tiletype_shape[a.shape] return sh~='WALL' and sh~='EMPTY' and sh~='NONE' end
-- 0.100.380: whether the room still joins the fort with its gaps closed. Any door in the ring used to count as a way in, but
-- a door may only lead on into another closed room: at Brassvessels three doorways were walled up again and again (95,88
-- on z136 and z138, 101,34 on z127), thirty rescues in a morning, one child at thirst 20,000. The ground is walked from
-- inside, round built and planned walls and the gaps, until it has met more than p.enough tiles.
local function gets_out(z,shut)
 local seen,q,head={},{},1
 local function add(x,y,zz) local k=x..','..y..','..zz if seen[k] or shut[k] then return end
  local a=attrs(x,y,zz) if not a or not walk(x,y,zz) then return end
  local b=dfhack.buildings.findAtTile(x,y,zz) if b and b:getType()==df.building_type.Construction then return end
  if b and b:getType()==df.building_type.Door and b.door_flags.forbidden then return end
  seen[k]=true q[#q+1]={x,y,zz,df.tiletype_shape[a.shape]} end
 for x=z.x1,z.x2 do for y=z.y1,z.y2 do add(x,y,z.z) end end
 local own=#q
 while head<=#q do if #q-own>(p.enough or 1500) then return true end
  local t=q[head] head=head+1
  for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}}) do add(t[1]+d[1],t[2]+d[2],t[3]) end
  if t[4]=='STAIR_UPDOWN' or t[4]=='STAIR_DOWN' then local a=attrs(t[1],t[2],t[3]-1) if a and df.tiletype_shape[a.shape]:find('STAIR_UP') then add(t[1],t[2],t[3]-1) end end
  if t[4]=='STAIR_UPDOWN' or t[4]=='STAIR_UP' then local a=attrs(t[1],t[2],t[3]+1) if a and (df.tiletype_shape[a.shape]=='STAIR_DOWN' or df.tiletype_shape[a.shape]=='STAIR_UPDOWN') then add(t[1],t[2],t[3]+1) end end
 end
 return false
end
local home do local n={} for _,u in ipairs(dfhack.units.getCitizens(true)) do local g=dfhack.maps.getWalkableGroup(u.pos) if g~=0 then n[g]=(n[g] or 0)+1 if not home or n[g]>n[home] then home=g end end end end
local never={} for _,t in ipairs(p.never or {}) do never[t[1]..','..t[2]..','..t[3]]=true end
local planned=0
local shrink={}
local most=p.most or 20
for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 -- A room of one tile (a bed in a cell of bed, cabinet, chest and door) is the cell's business, not the zone's: only zones
 -- of two tiles or more each way are walled round.
 if KINDS[df.civzone_type[z.type]] and z.x2>z.x1 and z.y2>z.y1 then
  out.rooms=out.rooms+1
  local inz=function(x,y) return x>=z.x1 and x<=z.x2 and y>=z.y1 and y<=z.y2 end
  local ring=function(x,y) return not inz(x,y) and x>=z.x1-1 and x<=z.x2+1 and y>=z.y1-1 and y<=z.y2+1 end
  local gaps={}
  for x=z.x1-1,z.x2+1 do for y=z.y1-1,z.y2+1 do
   if ring(x,y) and not closed(x,y,z.z) then table.insert(gaps,{x,y}) end
  end end
  -- 0.100.380: walls built or planned before may have shut the room's only way already. Then one of them comes down, one
  -- with open ground beyond it, and a door goes there (at once where the wall is only planned, else at the next pass).
  if #gaps==0 then
   local mine,unbuilt=dfhack.maps.getWalkableGroup(xyz2pos(math.floor((z.x1+z.x2)/2),math.floor((z.y1+z.y2)/2),z.z)),false
   if mine==0 then for x=z.x1,z.x2 do for y=z.y1,z.y2 do if mine==0 then mine=dfhack.maps.getWalkableGroup(xyz2pos(x,y,z.z)) end end end end
   local walls={}
   for x=z.x1-1,z.x2+1 do for y=z.y1-1,z.y2+1 do local corner=(x<z.x1 or x>z.x2) and (y<z.y1 or y>z.y2)
    if ring(x,y) and not corner then local b=dfhack.buildings.findAtTile(x,y,z.z) local con=dfhack.constructions.findAtTile(xyz2pos(x,y,z.z))
     local plan=b and b:getType()==df.building_type.Construction
     if plan then unbuilt=true end
     if plan or con then for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do local nx,ny=x+d[1],y+d[2]
      if not inz(nx,ny) and not ring(nx,ny) and walk(nx,ny,z.z) and dfhack.maps.getWalkableGroup(xyz2pos(nx,ny,z.z))==home then walls[#walls+1]={x,y,b} break end end end end
   end end
   if #walls>0 and (unbuilt or mine~=home) and not gets_out(z,{}) then
    local w=walls[math.floor((#walls+1)/2)] for _,v in ipairs(walls) do if v[3] then w=v end end
    out.shut=(out.shut or 0)+1 if #out.examples<6 then table.insert(out.examples,{zone=z.id,kind=df.civzone_type[z.type],x=w[1],y=w[2],z=z.z,what='reopened'}) end
    if p.act then
     if w[3] then dfhack.buildings.deconstruct(w[3])
      local ok,nb=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Door,pos=xyz2pos(w[1],w[2],z.z)})
      if ok and nb then pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end) out.doors=out.doors+1 end
     else pcall(dfhack.constructions.designateRemove,xyz2pos(w[1],w[2],z.z)) end
    end
   end
  end
  if #gaps>0 then
   out.open=out.open+1
   -- Is there a way in already (a door in the ring)?
   local has_door=false
   for x=z.x1-1,z.x2+1 do for y=z.y1-1,z.y2+1 do
    if ring(x,y) then local b=dfhack.buildings.findAtTile(x,y,z.z) if b and b:getType()==df.building_type.Door then has_door=true end end
   end end
   if has_door then local shut={} for _,g in ipairs(gaps) do shut[g[1]..','..g[2]..','..z.z]=true end
    if not gets_out(z,shut) then has_door=false out.no_other_way=(out.no_other_way or 0)+1 end end
   -- A side whose ring runs on as a corridor past both ends is a passage: never walled (a wall there would cut the way).
   local function corridor(x,y)
    if x==z.x1-1 or x==z.x2+1 then return walk(x,z.y1-2,z.z) and walk(x,z.y2+2,z.z) end
    return walk(z.x1-2,y,z.z) and walk(z.x2+2,y,z.z)
   end
   local corridor_sides={}
   for _,g in ipairs(gaps) do
    local x,y=g[1],g[2]
    local corner=(x==z.x1-1 or x==z.x2+1) and (y==z.y1-1 or y==z.y2+1)
    if not corner and corridor(x,y) then
     out.corridor=(out.corridor or 0)+1
     local side=(x==z.x1-1 and 'W') or (x==z.x2+1 and 'E') or (y==z.y1-1 and 'N') or 'S'
     corridor_sides[side]=true
    elseif openable(x,y,z.z) then
     -- A way through: open floor beyond it, outside the room and its ring, on two or more sides.
     local beyond=0
     for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
      local nx,ny=x+d[1],y+d[2]
      if not inz(nx,ny) and not ring(nx,ny) and walk(nx,ny,z.z) then beyond=beyond+1 end
     end
     if never[x..','..y..','..z.z] then beyond=2 end   -- somebody was shut in here once: a doorway for good
     local door=(beyond>=2 or (not has_door and beyond>=1)) and not corner
     -- 0.100.381: an open corner with ground beyond it is somebody else's doorway or street, not this room's gap.
     if corner and beyond>=1 then out.kept_open=(out.kept_open or 0)+1 goto next_gap end
     if door then has_door=true end
     -- With no way in yet, a gap that is not itself the doorway may be walled only if a doorway is still to come.
     if not door and not has_door then
      local later=false for _,h in ipairs(gaps) do local hx,hy=h[1],h[2] local hc=(hx==z.x1-1 or hx==z.x2+1) and (hy==z.y1-1 or hy==z.y2+1)
       if not hc and openable(hx,hy,z.z) then for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do local nx,ny=hx+d[1],hy+d[2] if not inz(nx,ny) and not ring(nx,ny) and walk(nx,ny,z.z) then later=true end end end end
      if not later then out.kept_open=(out.kept_open or 0)+1 goto next_gap end
     end
     if planned<most then
      if p.act then
       local spec=door and {type=df.building_type.Door,pos=xyz2pos(x,y,z.z)}
                  or {type=df.building_type.Construction,subtype=df.construction_type.Wall,pos=xyz2pos(x,y,z.z)}
       local ok,nb=pcall(dfhack.buildings.constructBuilding,spec)
       if ok and nb then
        pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end)
        planned=planned+1
        if door then out.doors=out.doors+1 else out.walls=out.walls+1 end
       end
      else
       planned=planned+1
       if door then out.doors=out.doors+1 else out.walls=out.walls+1 end
      end
      if #out.examples<6 then table.insert(out.examples,{zone=z.id,kind=df.civzone_type[z.type],x=x,y=y,z=z.z,what=door and 'door' or 'wall'}) end
     else out.left=out.left+1 end
    end
    ::next_gap::
   end
   -- 0.100.340 (owner 2026-12-21 19:26: "A side of a room should never run through a corridor, it can share a wall with a
   -- corridor but if it runs through it is invalid"): a room whose side lies open on a corridor gets a wall of its own on
   -- its edge row, with a door in the middle, and its zone is drawn one row smaller, so room and corridor share a wall.
   for side in pairs(corridor_sides) do
    local line={}
    if side=='W' then for y=z.y1,z.y2 do table.insert(line,{z.x1,y}) end
    elseif side=='E' then for y=z.y1,z.y2 do table.insert(line,{z.x2,y}) end
    elseif side=='N' then for x=z.x1,z.x2 do table.insert(line,{x,z.y1}) end
    else for x=z.x1,z.x2 do table.insert(line,{x,z.y2}) end end
    local wide=(side=='W' or side=='E') and (z.x2-z.x1) or (z.y2-z.y1)
    local free=wide>=2
    for _,t in ipairs(line) do
     if dfhack.buildings.findAtTile(t[1],t[2],z.z) or not openable(t[1],t[2],z.z) then free=false end
    end
    if NOSHRINK[df.civzone_type[z.type]] then free=false end
    if not free then out.corridor_blocked=(out.corridor_blocked or 0)+1
    elseif planned+#line<=most then
     local mid=math.floor((#line+1)/2)
     for i,t in ipairs(line) do
      if p.act then
       local spec=i==mid and {type=df.building_type.Door,pos=xyz2pos(t[1],t[2],z.z)}
                  or {type=df.building_type.Construction,subtype=df.construction_type.Wall,pos=xyz2pos(t[1],t[2],z.z)}
       local ok,nb=pcall(dfhack.buildings.constructBuilding,spec)
       if ok and nb then pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end) end
      end
      planned=planned+1
      if i==mid then out.doors=out.doors+1 else out.walls=out.walls+1 end
     end
     table.insert(shrink,{zone=z,side=side})
     out.walled_off=(out.walled_off or 0)+1
    else out.left=out.left+#line end
   end
  end
 end
end
-- Zones drawn one row smaller after the walk (the list of zones is not changed while it is walked).
local CODE={Office='o',Bedroom='b',DiningHall='h',Dormitory='D'}
for _,s in ipairs(shrink) do
 local z=s.zone
 local x1,y1,x2,y2=z.x1,z.y1,z.x2,z.y2
 if s.side=='W' then x1=x1+1 elseif s.side=='E' then x2=x2-1 elseif s.side=='N' then y1=y1+1 else y2=y2-1 end
 local kind=df.civzone_type[z.type]
 if p.act then
  local owner=dfhack.buildings.getOwner(z)
  local zz=z.z
  pcall(dfhack.buildings.deconstruct,z)
  local ok=pcall(reqscript('quickfort').apply_blueprint,{mode='zone',data=CODE[kind]..'('..(x2-x1+1)..'x'..(y2-y1+1)..')',pos=xyz2pos(x1,y1,zz)})
  if ok and owner then
   for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
    if b.z==zz and b.x1==x1 and b.y1==y1 and df.civzone_type[b.type]==kind then pcall(dfhack.buildings.setOwner,b,owner) end
   end
  end
  out.redrawn=(out.redrawn or 0)+(ok and 1 or 0)
 end
end
print('ENCLOSE_RESULT:'..json.encode(out))
