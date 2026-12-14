-- The west well house (0.100.79; owner approved on the layout page, 2026-12-11 08:06; plan of 2026-12-10 22:31).
-- Site x48-54 y91-95. Ground 142: stone-block walls round x48-54/y91-95, door (54,93), stair (52,93), upper
-- well (49,93). 141: 3x3 well room x49-51/y92-94, the stair outside it at (52,93), a door at (53,93).
-- 140 (dry clay): the 3x3 below the room, dug from the stair. 139 (the shallow aquifer) and 138: dug one
-- floor at a time by channelling from the floor above, the line furthest from the stair first (x49), then
-- the middle (x50), then the nearest (x51); nothing below 138. Then the well shaft (49,93) on 141 and 142,
-- the lower well, the upper well; once the lower well works its room is smoothed, then engraved.
-- `p`: save, site, phase, act. Each call checks the phase it is given, designates what it needs (act) and
-- returns done=true when the game shows it finished.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local B=df.building_type
local D=df.tile_dig_designation
local out={phase=p.phase,done=false,designated=0,built=0,waiting={}}
local function shape(x,y,z) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype_shape[df.tiletype.attrs[tt].shape] or 'NONE' end
-- Damp dig (0.100.106): DFHack's dig marker keeps the game from cancelling the job on damp stone.
local function damp(pos) pcall(function() require('plugins.dig').addTileDampDig(pos) end) end
local function des(x,y,z,kind)
 local block=dfhack.maps.getTileBlock(xyz2pos(x,y,z)) if not block then return end
 local d=block.designation[x%16][y%16]
 if d.dig~=kind then d.dig=kind;block.flags.designated=true;out.designated=out.designated+1 end
 if kind~=D.No then damp(xyz2pos(x,y,z)) end
end
local function open(s) return s=='FLOOR' or s=='RAMP' or s=='RAMP_TOP' or s=='EMPTY' or s:find('STAIR') end
local function building(x,y,z,t) local b=dfhack.buildings.findAtTile(xyz2pos(x,y,z)) return b and b:getType()==t and b end
local function built(b) return b and b:getBuildStage()>=b:getMaxBuildStage() end
local room={} for x=49,51 do for y=92,94 do room[#room+1]={x,y} end end
local function line(x) return {{x,92},{x,93},{x,94}} end
local ph=p.phase
if ph=='surface' then
 -- Ring walls (existing rock walls count), the door, the stair down, the 141 room and its door.
 local ring={} for x=48,54 do ring[#ring+1]={x,91};ring[#ring+1]={x,95} end
 for y=92,94 do ring[#ring+1]={48,y};if y~=93 then ring[#ring+1]={54,y} end end
 local ok=true
 for _,t in ipairs(ring) do local s=shape(t[1],t[2],142)
  local c=building(t[1],t[2],142,B.Construction)
  if s~='WALL' then
   if not c then
    if p.act then local b=dfhack.buildings.constructBuilding{type=B.Construction,subtype=df.construction_type.Wall,pos=xyz2pos(t[1],t[2],142),
      filters={{item_type=df.item_type.BLOCKS,vector_id=df.job_item_vector_id.BLOCKS,quantity=1}}}
     if b then out.built=out.built+1 else table.insert(out.waiting,'wall '..t[1]..','..t[2]..' '..s) end end
    ok=false
   elseif not built(c) then ok=false end
  end end
 local door=building(54,93,142,B.Door)
 if not door then if p.act then if dfhack.buildings.constructBuilding{type=B.Door,pos=xyz2pos(54,93,142)} then out.built=out.built+1 end end ok=false
 elseif not built(door) then ok=false end
 if shape(51,94,142)=='WALL' then if p.act then des(51,94,142,D.Default) end ok=false end   -- a lump of soil inside the house
 local st={{142,D.DownStair,'STAIR_DOWN'},{141,D.UpDownStair,'STAIR_UPDOWN'},{140,D.UpStair,'STAIR_UP'}}
 for _,s in ipairs(st) do if not shape(52,93,s[1]):find('STAIR') then if p.act then des(52,93,s[1],s[2]) end ok=false end end
 for _,t in ipairs(room) do if not open(shape(t[1],t[2],141)) then if p.act then des(t[1],t[2],141,D.Default) end ok=false end end
 if not open(shape(53,93,141)) then if p.act then des(53,93,141,D.Default) end ok=false
 elseif not building(53,93,141,B.Door) then if p.act then dfhack.buildings.constructBuilding{type=B.Door,pos=xyz2pos(53,93,141)} end end
 out.done=ok
elseif ph=='dry' then
 local ok=true
 for _,t in ipairs(room) do if not open(shape(t[1],t[2],140)) then if p.act then des(t[1],t[2],140,D.Default) end ok=false end end
 out.done=ok
elseif ph:match('^aq_') or ph:match('^deep_') then
 -- Channel one line from the floor above: aq_ from 140 into 139, deep_ from 139 into 138.
 local x=tonumber(ph:match('(%d+)$')) local z=ph:match('^aq_') and 140 or 139
 local ok=true
 for _,t in ipairs(line(x)) do local s=shape(t[1],t[2],z)
  if s~='EMPTY' and not s:find('RAMP_TOP') then if p.act then des(t[1],t[2],z,D.Channel) end ok=false end end
 out.done=ok
elseif ph=='stair_down' then
 local ok=true
 local st={{140,D.UpDownStair,'STAIR_UPDOWN'},{139,D.UpDownStair,'STAIR_UPDOWN'},{138,D.UpStair,'STAIR_UP'}}
 for _,s in ipairs(st) do if shape(52,93,s[1])~=s[3] then if p.act then des(52,93,s[1],s[2]) end ok=false end end
 out.done=ok
elseif ph=='shaft' then
 local ok=true
 for _,z in ipairs{141,142} do local s=shape(49,93,z) if s~='EMPTY' and not s:find('RAMP_TOP') then if p.act then des(49,93,z,D.Channel) end ok=false;break end end
 out.done=ok
elseif ph=='wells' then
 local ok=true
 for _,z in ipairs{141,142} do local w=building(49,93,z,B.Well)
  if not w then if p.act then if dfhack.buildings.constructBuilding{type=B.Well,pos=xyz2pos(49,93,z)} then out.built=out.built+1 else table.insert(out.waiting,'well '..z) end end ok=false;break
  elseif not built(w) then ok=false;break end end
 out.done=ok
elseif ph=='smooth' or ph=='engrave' then
 -- Smoothing: done when every wall and floor tile of the room (but the well and the stair) is smooth.
 -- Engraving: designated once (p.started), done when no designation is left waiting.
 local level=ph=='smooth' and 1 or 2
 local ok=true
 for x=48,52 do for y=91,95 do
  if not (x==49 and y==93) and not (x==52 and y==93) then
   local block=dfhack.maps.getTileBlock(xyz2pos(x,y,141)) local tt=dfhack.maps.getTileType(x,y,141)
   if block and tt then
    local a=df.tiletype.attrs[tt] local s=df.tiletype_shape[a.shape]
    if s=='WALL' or s=='FLOOR' then
     local d=block.designation[x%16][y%16]
     if level==1 then
      local sp=df.tiletype_special[a.special]
      if sp~='SMOOTH' then ok=false
       if p.act and d.smooth~=1 then d.smooth=1;block.flags.designated=true;out.designated=out.designated+1 end end
     else
      if not p.started then ok=false
       if p.act and d.smooth~=2 then d.smooth=2;block.flags.designated=true;out.designated=out.designated+1 end
      elseif d.smooth~=0 then ok=false end
     end
    end end end end end
 out.done=ok
end
-- Water in the chamber, for the record.
local water=0 for _,z in ipairs{139,138} do for _,t in ipairs(room) do local f=dfhack.maps.getTileFlags(t[1],t[2],z) if f and f.flow_size>0 and not f.liquid_type then water=water+f.flow_size end end end
out.water=water
print('WELLDIG_RESULT:'..json.encode(out))
