-- Windows set in place (0.100.72; production chain 'glassmaking'): the green glass windows the glass
-- furnace makes are built in a corner of the offices first (the office's owner first), then the dining
-- and meeting halls, one to a room, where a corner tile is open floor between two walls, away from any door,
-- so nothing is walled off. `p`: save, site, limit (windows free to set), act.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={placed={},rooms=0,with_window=0}
local B=df.building_type
local function wall(x,y,z)
 local tt=dfhack.maps.getTileType(x,y,z)
 return tt and df.tiletype.attrs[tt].shape==df.tiletype_shape.WALL
end
local function building_at(x,y,z) return dfhack.buildings.findAtTile(xyz2pos(x,y,z)) end
local function door_near(x,y,z)
 for dx=-1,1 do for dy=-1,1 do local b=building_at(x+dx,y+dy,z)
  if b and (b:getType()==B.Door or b:getType()==B.Hatch) then return true end end end
 return false
end
local function open(x,y,z)
 local tt=dfhack.maps.getTileType(x,y,z) local f=dfhack.maps.getTileFlags(x,y,z)
 if not tt or not f or f.hidden or f.outside or f.flow_size>0 then return false end
 local a=df.tiletype.attrs[tt]
 if a.shape~=df.tiletype_shape.FLOOR then return false end
 local b=building_at(x,y,z)
 return not b or b:getType()==B.Civzone
end
local function has_window(z)
 for _,b in ipairs(z.contained_buildings) do if b:getType()==B.WindowGlass or b:getType()==B.Window then return true end end
 for x=z.x1,z.x2 do for y=z.y1,z.y2 do local b=building_at(x,y,z.z)
  if b and (b:getType()==B.WindowGlass or b:getType()==B.Window) then return true end end end
 return false
end
local function corner(z)
 for _,c in ipairs{{z.x1,z.y1,-1,-1},{z.x2,z.y1,1,-1},{z.x1,z.y2,-1,1},{z.x2,z.y2,1,1}} do
  local x,y,sx,sy=c[1],c[2],c[3],c[4]
  if open(x,y,z.z) and wall(x+sx,y,z.z) and wall(x,y+sy,z.z) and not door_near(x,y,z.z) then return x,y end
 end
end
local rooms={}
for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 local rank=(z.type==df.civzone_type.Office and (z.assigned_unit_id~=-1 and 1 or 2)) or (z.type==df.civzone_type.DiningHall and 3)
  or (z.type==df.civzone_type.MeetingHall and 4)
 if rank then table.insert(rooms,{z=z,rank=rank}) end
end
table.sort(rooms,function(a,b) if a.rank~=b.rank then return a.rank<b.rank end return a.z.id<b.z.id end)
out.rooms=#rooms
-- Windows already planned and not yet built wait for the free ones: never more planned than made.
local pending=0
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==B.WindowGlass and b:getBuildStage()<b:getMaxBuildStage() then pending=pending+1 end
end
out.pending=pending
local left=(p.limit or 0)-pending
for _,r in ipairs(rooms) do
 if has_window(r.z) then out.with_window=out.with_window+1
 elseif left>0 then
  local x,y=corner(r.z)
  if x then
   if p.act then
    local bld,err=dfhack.buildings.constructBuilding{type=B.WindowGlass,pos=xyz2pos(x,y,r.z.z),width=1,height=1}
    if bld then left=left-1;table.insert(out.placed,{room=df.civzone_type[r.z.type],x=x,y=y,z=r.z.z})
    else out.error=tostring(err) end
   else left=left-1;table.insert(out.placed,{room=df.civzone_type[r.z.type],x=x,y=y,z=r.z.z,dry=true}) end
  end
 end
end
print('WINDOWS_RESULT:'..json.encode(out))
