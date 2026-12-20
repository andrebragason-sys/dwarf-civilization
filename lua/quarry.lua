-- Find stone by digging down, through aquifers if need be. `p`: save, site,
-- mode ('start' | 'advance'), plan, designate, start (a dug floor tile in the core).
--
-- A stair shaft goes down one level at a time. When the dwarves uncover an
-- aquifer at the shaft's newest level, that level is sealed at once: the eight
-- tiles around the stair are dug out and a constructed wall is built on each,
-- from blocks or whatever building material the dwarves bring. A constructed
-- wall does not seep, so the stair stays dry and the shaft can go on down.
-- When the stair reaches stone, a small room is dug there for boulders.
-- Fair play: only uncovered tiles are judged; hidden ground is dug into blind.
--
-- A smoothing shaft (plan.smooth, 0.100.46) seals a wet level without walls: in a light
-- aquifer only rough wall faces leak, into the open tiles north, south, east and west of them
-- and below them, and "smoothed, mined, carved staircase, or channeled aquifer tiles no longer
-- produce water" (DF wiki, Aquifer). So the four faces beside the stair are smoothed, the
-- stair itself is carved, and nothing is left open to fill. A shaft whose stair floods past
-- 4/7 while its level is being sealed is given up (miners stop at 4/7, builders at 2/7).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local function emit(t) print('QUARRY_RESULT:'..json.encode(t)) end
local function xyz(q) return {x=q.x,y=q.y,z=q.z} end
local function attrs(q) local t=dfhack.maps.getTileType(xyz(q)); return t and df.tiletype.attrs[t] end
local function shape(q) local a=attrs(q); return a and df.tiletype_shape[a.shape] end
local function material(q) local a=attrs(q); return a and df.tiletype_material[a.material] end
local function flags(q) return dfhack.maps.getTileFlags(xyz(q)) end
local function at(q,dx,dy,dz) return {x=q.x+(dx or 0),y=q.y+(dy or 0),z=q.z+(dz or 0)} end
local STONE={STONE=true,MINERAL=true,LAVA_STONE=true}
local OPEN={FLOOR=true,STAIR_UP=true,STAIR_DOWN=true,STAIR_UPDOWN=true,RAMP=true,EMPTY=true}
local function aquifer(q) local f=flags(q); return f and not f.hidden and f.water_table end
-- Damp dig (0.100.106; owner 2026-12-14: "When purposefully digging through an aquifer of course we should be using the
-- dig through damp method"): DFHack's dig marker keeps the game from cancelling the job on damp stone.
local function damp(pos) pcall(function() require('plugins.dig').addTileDampDig(pos) end) end
local function designate(q,kind)
 local f=flags(q)
 if f.dig~=df.tile_dig_designation[kind] then
  f.dig=df.tile_dig_designation[kind];dfhack.maps.getTileBlock(xyz(q)).flags.designated=true
 end
 if kind~='No' then damp(xyz(q)) end
end
local RING={{-1,-1},{0,-1},{1,-1},{-1,0},{1,0},{-1,1},{0,1},{1,1}}
local ORTHO={{0,-1},{-1,0},{1,0},{0,1}}
-- A face that no longer leaks: constructed, smoothed, or seen to be dry rock.
-- A job already made for a tile (0.100.54): the game takes a designation into a job and clears the
-- flag, so setting the flag again while that job waits makes a second job; once the first has
-- smoothed the face, the second carves it into a fortification (seen at (154,172,116): a DetailWall
-- and a CarveFortification waiting on a face already smooth). rooms.lua always checked this.
local function job_at(q)
 for _,j in require("utils").listpairs(df.global.world.jobs.list) do
  if j.pos and j.pos.x==q.x and j.pos.y==q.y and j.pos.z==q.z then return j end
 end
end
-- First call on the dwarves (0.100.60): the smoothing of a shaft face is a race against the water,
-- so it is given the game's highest designation priority (1), as the player sets it on a
-- designation (DFHack quickfort dig.lua: a designation_priority block event, priority*1000).
local function first_priority(q)
 local block=dfhack.maps.getTileBlock(xyz(q))
 local ev
 for _,v in ipairs(block.block_events) do
  if v:getType()==df.block_square_event_type.designation_priority then ev=v end
 end
 if not ev then
  block.block_events:insert('#',{new=df.block_square_event_designation_priorityst})
  ev=block.block_events[#block.block_events-1]
 end
 ev.priority[q.x%16][q.y%16]=1000
end
local function smoothed(q)
 local a=attrs(q)
 return a and df.tiletype_special[a.special]=='SMOOTH'
end
local function tight(q)
 return shape(q)=='WALL' and not flags(q).hidden and (material(q)=='CONSTRUCTION' or smoothed(q) or not aquifer(q))
end
local function construction_at(q)
 local b=dfhack.buildings.findAtTile(xyz(q))
 if b and b:getType()==df.building_type.Construction then return b end
end
local function constructed_wall(q)
 return shape(q)=='WALL' and material(q)=='CONSTRUCTION'
end

-- Free building material within walking reach: blocks, logs, boulders or bars.
-- Counting stops at `upto` so a big stockpile costs little.
local function free_material(centre,upto)
 local n=0
 for _,kind in ipairs({'BLOCKS','WOOD','BOULDER','BAR'}) do
  for _,i in ipairs(df.global.world.items.other[kind]) do
   local f=i.flags
   if not (f.in_job or f.in_building or f.forbid or f.dump or f.removed or f.garbage_collect or f.trader
     or f.owned or f.hostile or f.on_fire or f.construction or f.in_inventory) then
    local x,y,z=dfhack.items.getPosition(i)
    if x and dfhack.maps.canWalkBetween({x=x,y=y,z=z},centre) then
     n=n+1;if n>=upto then return n end
    end
   end
  end
 end
 return n
end
-- Never dig a new level before there is material to wall a whole floor of it.
local SEAL_NEED=8

local plan=p.plan
if p.mode=='forget' then
 -- An abandoned shaft: stop sealing its rings.
 local rings=rawget(_G,'claude_seal') or {}
 for _,st in ipairs(p.starts or {}) do
  for key in pairs(rings) do if key:find('^'..st.x..','..st.y..',') then rings[key]=nil end end
 end
 emit({status='forgotten'}) return
end
if p.mode=='start' and p.sump then
 -- A side stair two tiles from the main shaft, down to two levels below the
 -- flooded stair, then one tile dug across at the wet level: the water runs off
 -- into the side stair and the main stair is dry to stand on again.
 local m,w=p.sump.main,p.sump.wet
 for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
  local st={x=m.x+2*d[1],y=m.y+2*d[2],z=m.z}
  local link={x=m.x+d[1],y=m.y+d[2],z=m.z}
  local f,o=flags(st)
  if f and not f.hidden and o.building==0 and shape(st)=='FLOOR' and OPEN[shape(link)] and f.dig==df.tile_dig_designation.No then
   plan={kind='sump',start=st,bottom=st.z,levels=0,phase='down',sealed={},log={},target_z=w.z-2,
    connect={x=w.x+d[1],y=w.y+d[2],z=w.z},wet=xyz(w)}
   emit({status='started',plan=plan}) return
  end
 end
 emit({status='no_site'}) return
end
if p.mode=='start' then
 -- A shaft must go down through solid ground. Refuse a place where the dwarves
 -- have already seen open space or water below or right beside the column
 -- (an old tunnel, the well's pit): its stair cannot be carved, or it floods.
 for _,s in ipairs(p.candidates or {p.start}) do
  local bad
  -- The stair down is dug from the start tile itself: it must be bare floor.
  local f0,o0=flags(s)
  if not f0 or o0.building~=0 or shape(s)~='FLOOR' then bad='the place is not bare floor (a workshop or furniture stands there)' end
  for dz=1,6 do for dx=-2,2 do for dy=-2,2 do
   local q={x=s.x+dx,y=s.y+dy,z=s.z-dz}
   local f=flags(q)
   if f and not f.hidden and (f.flow_size>0 or (math.abs(dx)<=1 and math.abs(dy)<=1 and shape(q)~='WALL')) then
    bad=bad or ('open or wet ground seen at '..q.x..','..q.y..','..q.z)
   end
  end end end
  if not bad then
   plan={start=xyz(s),bottom=s.z,levels=0,phase='down',sealed={},log={}}
   emit({status='started',plan=plan}) return
  end
 end
 emit({status='no_site',reason='every hall place has open or wet ground seen below it'}) return
end

local s=plan.start
local out={plan=plan}
local stair={x=s.x,y=s.y,z=plan.bottom}

-- Has the newest stair been dug?
local function stair_done(q)
 local sh=shape(q)
 return sh=='STAIR_UPDOWN' or sh=='STAIR_DOWN' or sh=='STAIR_UP'
end

if plan.phase=='down' then
 if plan.levels>0 and not stair_done(stair) then
  local _,top=flags(s)
  if not stair_done(s) and top.building~=0 then
   plan.phase='blocked';plan.reason='the shaft cannot start: a building stands on its top tile'
   out.status='blocked' emit(out) return
  end
  if shape(stair)~='WALL' and not flags(stair).hidden then
   -- Already open ground (an old tunnel): no stair can be carved here.
   plan.phase='blocked';plan.reason='the shaft met open ground at level '..stair.z
   out.status='blocked' emit(out) return
  end
  if p.designate then designate(stair,'UpDownStair') end
  out.status='digging' emit(out) return
 end
 local sealed_here=false
 for _,z in ipairs(plan.sealed or {}) do if z==stair.z then sealed_here=true end end
 if plan.levels>0 and not sealed_here then
  -- The new level is open: what did the digging uncover?
  -- A shaft sent through (0.100.36: the sealed shaft past the deep aquifer) does not stop at stone.
  if STONE[material(stair)] and not plan.through then
   plan.phase='quarry';plan.quarry_z=stair.z
   table.insert(plan.log,'stone at level '..stair.z)
  else
   local wet=aquifer(stair)
   for _,d in ipairs(plan.smooth and ORTHO or RING) do if aquifer(at(stair,d[1],d[2],0)) then wet=true end end
   if wet then
    plan.phase='sealing';plan.seal_z=stair.z
    table.insert(plan.log,'aquifer at level '..stair.z)
   end
  end
 end
 if plan.phase=='down' and plan.target_z and plan.bottom<=plan.target_z then
  plan.phase=plan.connect and 'connect' or 'done'
 end
 if plan.phase=='down' then
  if plan.levels>=25 then plan.phase='blocked';plan.reason='no stone within 25 levels' out.status='blocked' emit(out) return end
  if plan.levels==0 and p.designate then designate(s,'DownStair') end
  local nxt={x=s.x,y=s.y,z=plan.bottom-1}
  local f=flags(nxt)
  if not f.hidden and f.flow_size>1 and OPEN[shape(nxt)] then
   -- Water stands in the stair below: drain it into a side stair first.
   plan.phase='flooded';plan.wet=xyz(nxt)
   table.insert(plan.log,'water in the stair at level '..nxt.z)
   out.status='needs_drain';out.wet=plan.wet emit(out) return
  end
  if not f.hidden and (f.flow_size>0 or (shape(nxt)~='WALL' and not OPEN[shape(nxt)])) and not OPEN[shape(nxt)] then
   plan.phase='blocked';plan.reason='open water or an odd tile below the shaft' out.status='blocked' emit(out) return
  end
  -- Any new level may open into an aquifer, and the ring must be walled the
  -- moment it is dug: wait until a whole floor's walls are in hand.
  local have=plan.smooth and SEAL_NEED or free_material(s,SEAL_NEED)
  if have<SEAL_NEED then
   out.status='waiting_material';out.material=have;out.need=SEAL_NEED emit(out) return
  end
  if p.designate then designate(nxt,'UpDownStair') end
  plan.bottom=nxt.z;plan.levels=plan.levels+1
  out.status='digging' emit(out) return
 end
end

-- The watcher (seal_watch.lua) is written into the game's scripts and run every 30 ticks. 0.100.60:
-- only the walled ring's branch did this, so from 0.100.46 to 0.100.59 the game ran the watcher of
-- 0.100.45, which knew no smoothing ring: it dug the faces out to wall them, and every fix to it since
-- (copies called off, no fortifications) never reached the game.
local function install_watch()
 if not p.watch_source then return end
 local path='dfhack-config/scripts/claude-seal-watch.lua'
 local f=io.open(path,'r');local old=f and f:read('*a');if f then f:close() end
 if old~=p.watch_source then
  f=assert(io.open(path,'w'));f:write(p.watch_source);f:close()
 end
 dfhack.run_command('repeat','--name','claude-seal','--time','30','--timeUnits','ticks',
  '--command','[','claude-seal-watch',']')
end

if plan.phase=='sealing' and plan.smooth then
 local z=plan.seal_z
 local centre={x=s.x,y=s.y,z=z}
 local tiles={}
 for _,d in ipairs(ORTHO) do table.insert(tiles,at(centre,d[1],d[2],0)) end
 local done,rough,open,fort=0,0,0,0
 for _,q in ipairs(tiles) do
  if tight(q) then
   done=done+1
   -- The smooth flag on a wall already smooth means "carve a fortification" (DFHack quickfort
   -- dig.lua: do_fortification sets smooth=1 on a smooth wall); 0.100.49: faces of two shafts
   -- were carved into fortifications, which let the water through.
   if smoothed(q) and flags(q).smooth~=0 then flags(q).smooth=0 end
  elseif shape(q)=='FORTIFICATION' then
   fort=fort+1
  elseif shape(q)=='WALL' then
   rough=rough+1
   if p.designate and not smoothed(q) and not job_at(q) then
    local f=flags(q)
    if f.smooth~=1 then f.smooth=1;dfhack.maps.getTileBlock(xyz(q)).flags.designated=true;pcall(first_priority,q) end
   end
  elseif flags(q).flow_size<=1 then
   -- Open and dry: an old tunnel beside the stair (0.100.48: three sound shafts were given up
   -- at z116 for the deep shafts' dry tunnels there). Floors do not leak; water reaching it
   -- from further off shows in the stair, and 4/7 there gives the shaft up.
   done=done+1;open=open+1
  else open=open+1 end
 end
 out.water=flags(centre).flow_size
 out.ring={smoothed=done,rough=rough,open=open,fortified=fort}
 if p.designate and p.watch_source then
  local rings=rawget(_G,'claude_seal') or {}
  rawset(_G,'claude_seal',rings)
  local key=s.x..','..s.y..','..z
  if not rings[key] then rings[key]={tiles=tiles,centre=centre,smooth=true} end
  install_watch()
 end
 if done==#tiles then
  table.insert(plan.sealed,z)
  plan.phase='down';plan.seal_z=nil
  table.insert(plan.log,'smoothed level '..z)
  out.status='sealed'
 elseif out.water>=4 or fort>0 then
  plan.phase='blocked';plan.reason='flooded at level '..z
  table.insert(plan.log,plan.reason)
  out.status='blocked'
 else
  out.status='sealing'
 end
 emit(out) return
end

if plan.phase=='sealing' then
 local z=plan.seal_z
 local centre={x=s.x,y=s.y,z=z}
 -- The sealing itself runs inside the game every 30 ticks (seal_watch.lua via
 -- DFHack repeat), a whole floor at a time: it waits until there is building
 -- material for every wall, digs the floor's wet tiles together and walls
 -- each one the moment it is dug, so it never waits for the overseer.
 local tiles={}
 for _,d in ipairs(RING) do table.insert(tiles,at(centre,d[1],d[2],0)) end
 if p.designate then
  local rings=rawget(_G,'claude_seal') or {}
  rawset(_G,'claude_seal',rings)
  local key=s.x..','..s.y..','..z
  -- Keep a ring already being sealed: it remembers that its floor was started.
  if not rings[key] then rings[key]={tiles=tiles,centre=centre} end
  out.material=rings[key].material
  out.started=rings[key].started or false
  if p.watch_source then
   -- Install the watcher as a DFHack script (dfhack-config/scripts) and run it
   -- every 30 ticks; a script name has no spaces to break the command line.
   local path='dfhack-config/scripts/claude-seal-watch.lua'
   local f=io.open(path,'r');local old=f and f:read('*a');if f then f:close() end
   if old~=p.watch_source then
    f=assert(io.open(path,'w'));f:write(p.watch_source);f:close()
   end
   dfhack.run_command('repeat','--name','claude-seal','--time','30','--timeUnits','ticks',
    '--command','[','claude-seal-watch',']')
  end
 end
 local walled,open,waiting,deep=0,0,0,0
 out.water=flags(centre).flow_size
 for _,q in ipairs(tiles) do
  local sh=shape(q)
  if constructed_wall(q) then walled=walled+1
  elseif sh=='WALL' and not aquifer(q) and not flags(q).hidden then walled=walled+1
  elseif sh=='WALL' then waiting=waiting+1
  else open=open+1; if flags(q).flow_size>=3 then deep=deep+1 end end
 end
 out.ring={walled=walled,open=open,waiting=waiting,deep=deep}
 if walled==#RING then
  table.insert(plan.sealed,z)
  plan.phase='down';plan.seal_z=nil
  table.insert(plan.log,'sealed level '..z)
  out.status='sealed'
 elseif plan.through and out.water>=4 and open>0 then
  -- The stair and the open ring tiles stand too deep to build in (z115, 2026-12-10: 7/7 in
  -- the cross after the rows waited months for their walls): this shaft is given up.
  plan.phase='blocked';plan.reason='flooded at level '..z
  table.insert(plan.log,plan.reason)
  out.status='blocked'
 else
  out.status='sealing'
 end
 emit(out) return
end

if plan.phase=='flooded' then
 local water=flags(plan.wet).flow_size
 out.water=water
 if water<=1 then plan.phase='down';out.status='drained' else out.status='needs_drain';out.wet=plan.wet end
 emit(out) return
end

if plan.phase=='connect' then
 local c=plan.connect
 if OPEN[shape(c)] then plan.phase='done';out.status='connected'
 else
  if p.designate then designate(c,'Default') end
  out.status='connecting'
 end
 emit(out) return
end

if plan.phase=='quarry' then
 local centre={x=s.x,y=s.y,z=plan.quarry_z}
 local left=0
 for _,d in ipairs(RING) do
  local q=at(centre,d[1],d[2],0)
  if shape(q)=='WALL' and material(q)~='CONSTRUCTION' then
   if not aquifer(q) then left=left+1;if p.designate then designate(q,'Default') end end
  end
 end
 out.left=left
 out.status=(left==0) and 'quarried' or 'quarrying'
 if left==0 then plan.phase='done' end
 emit(out) return
end

out.status=plan.phase
emit(out)
