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
local KINDS={Office=true,Bedroom=true,DiningHall=true}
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
local planned=0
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
  if #gaps>0 then
   out.open=out.open+1
   -- Is there a way in already (a door in the ring)?
   local has_door=false
   for x=z.x1-1,z.x2+1 do for y=z.y1-1,z.y2+1 do
    if ring(x,y) then local b=dfhack.buildings.findAtTile(x,y,z.z) if b and b:getType()==df.building_type.Door then has_door=true end end
   end end
   -- A side whose ring runs on as a corridor past both ends is a passage: never walled (a wall there would cut the way).
   local function corridor(x,y)
    if x==z.x1-1 or x==z.x2+1 then return walk(x,z.y1-2,z.z) and walk(x,z.y2+2,z.z) end
    return walk(z.x1-2,y,z.z) and walk(z.x2+2,y,z.z)
   end
   for _,g in ipairs(gaps) do
    local x,y=g[1],g[2]
    local corner=(x==z.x1-1 or x==z.x2+1) and (y==z.y1-1 or y==z.y2+1)
    if not corner and corridor(x,y) then out.corridor=(out.corridor or 0)+1
    elseif openable(x,y,z.z) then
     -- A way through: open floor beyond it, outside the room and its ring, on two or more sides.
     local beyond=0
     for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
      local nx,ny=x+d[1],y+d[2]
      if not inz(nx,ny) and not ring(nx,ny) and walk(nx,ny,z.z) then beyond=beyond+1 end
     end
     local door=(beyond>=2 or (not has_door and beyond>=1)) and not corner
     if door then has_door=true end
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
   end
  end
 end
end
print('ENCLOSE_RESULT:'..json.encode(out))
