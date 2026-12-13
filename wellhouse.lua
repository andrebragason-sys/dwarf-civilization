-- The well house (0.100.87): one phase at a time from a plan in map coordinates (fortress_wellhouse.py).
-- `p`: save, site, phase, act, started, plan = {W, access={{x,y,z,dig?}}, door, room={{x,y,z}}, stair={x,y},
-- lines={far,middle,near} (each three {x,y}), well={x,y}, ring={{x,y,z}}}. Returns done=true when the game
-- shows the phase finished; with act, designates or places what the phase still needs.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local B=df.building_type
local D=df.tile_dig_designation
local P=p.plan
local W=P.W
local out={phase=p.phase,done=false,designated=0,built=0,waiting={}}
local function shape(x,y,z) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype_shape[df.tiletype.attrs[tt].shape] or 'NONE' end
local function des(x,y,z,kind)
 local block=dfhack.maps.getTileBlock(xyz2pos(x,y,z)) if not block then return end
 local d=block.designation[x%16][y%16]
 if d.dig~=kind then d.dig=kind;block.flags.designated=true;out.designated=out.designated+1 end
end
local function open(s) return s=='FLOOR' or s=='RAMP' or s=='RAMP_TOP' or s=='EMPTY' or s:find('STAIR')~=nil end
local STAIR={DownStair={STAIR_DOWN=true,STAIR_UPDOWN=true},UpStair={STAIR_UP=true,STAIR_UPDOWN=true},UpDownStair={STAIR_UPDOWN=true}}
local function building(x,y,z,t) local b=dfhack.buildings.findAtTile(xyz2pos(x,y,z)) return b and b:getType()==t and b end
local function built(b) return b and b:getBuildStage()>=b:getMaxBuildStage() end
-- Dig a list of tiles (a stair where t.dig says so); true when all are dug.
local function dig_all(list)
 local ok=true
 for _,t in ipairs(list) do
  local s=shape(t.x,t.y,t.z)
  if t.dig then
   if not STAIR[t.dig][s] then ok=false;if p.act then des(t.x,t.y,t.z,D[t.dig]) end end
  elseif not open(s) then ok=false;if p.act then des(t.x,t.y,t.z,D.Default) end end
 end
 return ok
end
local function at_level(list,z) local r={} for _,t in ipairs(list) do r[#r+1]={x=t.x,y=t.y,z=z} end return r end
local ph=p.phase
if ph=='access' then
 out.done=dig_all(P.access)
elseif ph=='room' then
 local ok=dig_all(P.room)
 ok=dig_all({{x=P.stair.x,y=P.stair.y,z=W,dig='DownStair'},{x=P.stair.x,y=P.stair.y,z=W-1,dig='UpStair'}}) and ok
 local d=P.door
 if not building(d.x,d.y,d.z,B.Door) then
  if p.act and open(shape(d.x,d.y,d.z)) then
   if dfhack.buildings.constructBuilding{type=B.Door,pos=xyz2pos(d.x,d.y,d.z)} then out.built=out.built+1 else table.insert(out.waiting,'door') end
  end
  ok=false
 end
 out.done=ok
elseif ph:match('^f%d_%d$') then
 -- Floor 1 (W-1) is dug from the stair; floors 2 and 3 are channelled from the floor above.
 local floor,k=tonumber(ph:sub(2,2)),tonumber(ph:sub(4,4))+1
 local ok=true
 for _,t in ipairs(P.lines[k]) do
  if floor==1 then
   if not open(shape(t.x,t.y,W-1)) then ok=false;if p.act then des(t.x,t.y,W-1,D.Default) end end
  else
   local z=W-floor+1
   local s=shape(t.x,t.y,z)
   if s~='EMPTY' and s~='RAMP_TOP' then ok=false;if p.act then des(t.x,t.y,z,D.Channel) end end
  end
 end
 out.done=ok
elseif ph=='stair2' or ph=='stair3' then
 local n=ph=='stair2' and 1 or 2
 out.done=dig_all({{x=P.stair.x,y=P.stair.y,z=W-n,dig='UpDownStair'},{x=P.stair.x,y=P.stair.y,z=W-n-1,dig='UpStair'}})
elseif ph=='shaft' then
 local s=shape(P.well.x,P.well.y,W)
 if s~='EMPTY' and s~='RAMP_TOP' then if p.act then des(P.well.x,P.well.y,W,D.Channel) end else out.done=true end
elseif ph=='well' then
 local w=building(P.well.x,P.well.y,W,B.Well)
 if not w then
  if p.act then if dfhack.buildings.constructBuilding{type=B.Well,pos=xyz2pos(P.well.x,P.well.y,W)} then out.built=out.built+1 else table.insert(out.waiting,'well') end end
 else out.done=built(w) end
elseif ph=='smooth' or ph=='engrave' then
 -- Every wall and floor of the room and its ring (but the well, the stair and the door) smoothed, then engraved.
 local level=ph=='smooth' and 1 or 2
 local ok=true
 for _,t in ipairs(P.ring) do
  local skip=(t.x==P.well.x and t.y==P.well.y) or (t.x==P.stair.x and t.y==P.stair.y) or (t.x==P.door.x and t.y==P.door.y)
  local block=dfhack.maps.getTileBlock(xyz2pos(t.x,t.y,W)) local tt=dfhack.maps.getTileType(t.x,t.y,W)
  if not skip and block and tt then
   local a=df.tiletype.attrs[tt] local s=df.tiletype_shape[a.shape]
   if s=='WALL' or s=='FLOOR' then
    local d=block.designation[t.x%16][t.y%16]
    if level==1 then
     if df.tiletype_special[a.special]~='SMOOTH' then ok=false
      if p.act and d.smooth~=1 then d.smooth=1;block.flags.designated=true;out.designated=out.designated+1 end end
    else
     if not p.started then ok=false
      if p.act and d.smooth~=2 then d.smooth=2;block.flags.designated=true;out.designated=out.designated+1 end
     elseif d.smooth~=0 then ok=false end
    end
   end
  end
 end
 out.done=ok
end
-- Water in the chamber below the room.
local water=0
for _,z in ipairs{W-1,W-2,W-3} do for _,l in ipairs(P.lines) do for _,t in ipairs(l) do
 local f=dfhack.maps.getTileFlags(t.x,t.y,z) if f and f.liquid_type==df.tile_liquid.Water then water=water+f.flow_size end end end end
out.water=water
print('WELLHOUSE_RESULT:'..json.encode(out))
