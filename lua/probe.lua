-- Trial shafts for the aquifer (0.100.423; the owner, 2026-12-22 22:44: "is it just me or has a well not been built in this fort?").
-- The embark screen spoke of an aquifer; the ground under the fort holds none that anybody has met, and the mine that was to look
-- for it ended in a cavern. As a player does, a one-tile stair is sunk at places spread over the map, a level at a time, until a
-- wall beside it is seen to be wet, or the shaft comes near the cavern. Dug blind: only what the digging uncovers is read. Never
-- within WATER_CLEAR tiles of open water, nor within FORT_CLEAR of anything the dwarves have dug.
-- `p`: save, site, act, floor (the lowest level to dig), shaft ({x,y,top}, the one being sunk, or nil to choose), tried ([{x,y}]).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={}
local WATER_CLEAR,FORT_CLEAR,STEP=10,12,12
local mx,my=dfhack.maps.getTileSize()
local function flags(x,y,z) return dfhack.maps.getTileFlags(x,y,z) end
local function shape(x,y,z) local t=dfhack.maps.getTileType(x,y,z) return t and df.tiletype_shape[df.tiletype.attrs[t].shape] end
local home=dfhack.units.getCitizens(true,true)[1]
local group=home and dfhack.maps.getWalkableGroup(home.pos) or 0
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do local g=dfhack.maps.getWalkableGroup(u.pos) if g~=0 then group=g break end end
if not p.shaft then
 -- Open water the dwarves see, and the ground they have dug, by blocks.
 local wet,dug={},{}
 for _,b in ipairs(df.global.world.map.map_blocks) do
  local x0,y0,z=b.map_pos.x,b.map_pos.y,b.map_pos.z
  for x=0,15,2 do for y=0,15,2 do local d=b.designation[x][y]
   if not d.hidden then
    -- 0.100.429: wet rock uncovered by any digging ends the search: Hallcages' aquifer showed in the wall of its lake well.
    if d.water_table and not out.aquifer then out.aquifer={x=x0+x,y=y0+y,z=z} end
    if d.flow_size>0 and not d.liquid_type and d.outside then wet[#wet+1]={x0+x,y0+y}
    elseif d.subterranean and z>=(p.floor or 0) then local s=df.tiletype_shape[df.tiletype.attrs[b.tiletype[x][y]].shape] if s=='FLOOR' or s:find('STAIR') then dug[math.floor((x0+x)/6)..','..math.floor((y0+y)/6)]={x0+x,y0+y} end end
   end
  end end
 end
 if out.aquifer or p.look then out.looked=true print('PROBE_RESULT:'..json.encode(out)) return end
 local function near(l,x,y,r) for _,q in pairs(l) do if math.abs(q[1]-x)<=r and math.abs(q[2]-y)<=r then return true end end return false end
 local top=df.global.world.map.z_count-1
 local best
 for x=STEP,mx-STEP,STEP do for y=STEP,my-STEP,STEP do
  local z for q=top,1,-1 do local s=shape(x,y,q) if s and s~='EMPTY' and s~='RAMP_TOP' then z=q break end end
  local f=z and flags(x,y,z)
  if f and f.outside and not f.hidden and (shape(x,y,z)=='FLOOR') and not dfhack.buildings.findAtTile(x,y,z) and dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==group
    and not near(wet,x,y,WATER_CLEAR) and not near(dug,x,y,FORT_CLEAR) then
   -- As far as may be from every place looked at already; of equals, the nearest to home.
   local d=1e9 for _,t in ipairs(p.tried or {}) do d=math.min(d,math.max(math.abs(t.x-x),math.abs(t.y-y))) end
   local h=home and math.max(math.abs(home.pos.x-x),math.abs(home.pos.y-y)) or 0
   if #(p.tried or {})==0 then d=0 end
   local score=math.min(d,60)-0.3*h
   if d>=20 or #(p.tried or {})==0 then if not best or score>best.score then best={x=x,y=y,top=z,score=score} end end
  end
 end end
 if best then best.score=nil out.shaft=best p.shaft=best else out.none=true end
end
if p.shaft then
 local s=p.shaft
 local deepest
 local wall,met
 for z=s.top,(p.floor or 2),-1 do
  local sh=shape(s.x,s.y,z)
  local stair=sh=='STAIR_DOWN' or sh=='STAIR_UPDOWN' or sh=='STAIR_UP'
  if not stair then break end
  deepest=z
  for dx=-1,1 do for dy=-1,1 do local f=flags(s.x+dx,s.y+dy,z)
   if f and not f.hidden then
    if f.water_table and (dx~=0 or dy~=0) then met={x=s.x+dx,y=s.y+dy,z=z} end
    local q=shape(s.x+dx,s.y+dy,z) if f.subterranean and q=='EMPTY' then wall='open ground' end end
  end end
  if flags(s.x,s.y,z).water_table then met={x=s.x,y=s.y,z=z} end
 end
 out.deepest=deepest
 if met then out.aquifer=met
 elseif p.drop then out.ended='nobody dug it any deeper'
 elseif wall then out.ended=wall
 elseif deepest and deepest<=(p.floor or 2) then out.ended='the cavern lies below'
 else
  -- LEVELS at a time are marked: the game itself calls off a dig when damp stone is met, and one a look took a season a shaft.
  local LEVELS=3
  local first=deepest and deepest-1 or s.top
  for z=first,math.max(p.floor or 2,first-LEVELS+1),-1 do
   local f=flags(s.x,s.y,z)
   if f and f.dig==df.tile_dig_designation.No then
    out.marked=z
    if p.act then
     f.dig=(z==s.top) and df.tile_dig_designation.DownStair or df.tile_dig_designation.UpDownStair
     dfhack.maps.getTileBlock(s.x,s.y,z).flags.designated=true
    end
   end
  end
  local z=first
  out.waiting=z
 end
 if (out.aquifer or out.ended) and p.act then   -- What was marked below is called off.
  for z=(deepest or s.top+1)-1,(deepest or s.top)-4,-1 do local f=flags(s.x,s.y,z) if f then f.dig=df.tile_dig_designation.No end end
 end
end
print('PROBE_RESULT:'..json.encode(out))
