-- Is digging moving? Counts dig designations on the map, dig jobs
-- that exist for them, and dwarves actually working one. A designation the game
-- never turned into a job is usually unreachable; one with a job nobody takes
-- usually lacks a miner. `p`: save, site.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local utils=require('utils')
local DIG={Dig=true,CarveUpwardStaircase=true,CarveDownwardStaircase=true,CarveUpDownStaircase=true,
 CarveRamp=true,DigChannel=true,SmoothFloor=false}
local out={designated=0,jobs=0,working=0,miners=0,unreached={}}
local jobbed={}
-- A second job of the same kind on the same tile, nobody at work on it, is
-- dropped (0.95.2: 266,000 jobs had piled up, most of them copies, and the game
-- crawled). Digging, smoothing and engraving jobs only.
local TILE={Dig=true,CarveUpwardStaircase=true,CarveDownwardStaircase=true,CarveUpDownStaircase=true,
 CarveRamp=true,DigChannel=true,SmoothFloor=true,SmoothWall=true,DetailFloor=true,DetailWall=true}
local once,copies={},{}
out.job_count=0
local link=df.global.world.jobs.list.next
while link do
 local j=link.item
 if j then out.job_count=out.job_count+1 end
 if j and TILE[df.job_type[j.job_type]] then
  local k=j.job_type..':'..j.pos.x..','..j.pos.y..','..j.pos.z
  if once[k] then if not dfhack.job.getWorker(j) then copies[#copies+1]=j end else once[k]=true end
 end
 if j and DIG[df.job_type[j.job_type]] then
  out.jobs=out.jobs+1
  jobbed[j.pos.x..','..j.pos.y..','..j.pos.z]=true
  if dfhack.job.getWorker(j) then out.working=out.working+1 end
 end
 link=link.next
end
-- Dig jobs are made when a miner takes a designation, so a missing job alone
-- means nothing. A designation no dwarf can walk next to is dead, though.
local citizens=dfhack.units.getCitizens(true,true)
local from=citizens[1] and citizens[1].pos
local function shape(q) local t=dfhack.maps.getTileType(q) return t and df.tiletype_shape[df.tiletype.attrs[t].shape] end
-- A miner digs from a walkable tile beside it on the same level, or from a
-- stair straight above or below it; nothing else.
local function reachable(q)
 if not from then return true end
 for dx=-1,1 do for dy=-1,1 do
  if not (dx==0 and dy==0) then
   local n={x=q.x+dx,y=q.y+dy,z=q.z}
   if dfhack.maps.isValidTilePos(n) and dfhack.maps.canWalkBetween(from,n) then return true end
  end
 end end
 local up,down={x=q.x,y=q.y,z=q.z+1},{x=q.x,y=q.y,z=q.z-1}
 if dfhack.maps.isValidTilePos(up) and (shape(up)=='STAIR_DOWN' or shape(up)=='STAIR_UPDOWN') and dfhack.maps.canWalkBetween(from,up) then return true end
 if dfhack.maps.isValidTilePos(down) and (shape(down)=='STAIR_UP' or shape(down)=='STAIR_UPDOWN') and dfhack.maps.canWalkBetween(from,down) then return true end
 return false
end
out.unreached_count=0
-- Marked tiles (the first 600), by place.
local marked,order={},{}
local function key(q) return q.x..','..q.y..','..q.z end
for _,b in ipairs(df.global.world.map.map_blocks) do
 if b.flags.designated then
  for x=0,15 do for y=0,15 do
   if b.designation[x][y].dig~=df.tile_dig_designation.No then
    out.designated=out.designated+1
    -- Every marked tile (0.100.113): with only the first 600, a fort with more marks (Brassvessels' main hall, 464 tiles,
    -- on top of the rest) lost the chain partway, the far end of its corridors was cleared as unreachable twice and
    -- the hall left. A corridor is dug from its near end: what lies behind marked rock is waiting, not unreachable.
    if #order<20000 then
     local q={x=b.map_pos.x+x,y=b.map_pos.y+y,z=b.map_pos.z,block=b,bx=x,by=y}
     marked[key(q)]=q;order[#order+1]=q
    end
   end
  end end
 end
end
-- A marked tile can be dug if a miner can stand by it now, or will once the
-- marked tile beside it is dug: the inside of a solid room is not dead ground.
local reach,queue={},{}
for _,q in ipairs(order) do if reachable(q) then reach[key(q)]=true;queue[#queue+1]=q end end
-- A tile whose dig job is waiting shows no mark (the game clears it when it posts
-- the job), yet it is the way in to the marked ground behind it (0.95.2: every
-- marked tile of the rooms being dug was counted unreachable, and the watchdog
-- cleared ten a day). Such a tile, if a miner can reach it, carries the flood on.
for k in pairs(jobbed) do
 local x,y,z=k:match('(-?%d+),(-?%d+),(-?%d+)')
 local q={x=tonumber(x),y=tonumber(y),z=tonumber(z)}
 if q.x and not marked[k] and reachable(q) then marked[k]=q;reach[k]=true;queue[#queue+1]=q end
end
local at=1
while at<=#queue do
 local q=queue[at];at=at+1
 for dx=-1,1 do for dy=-1,1 do for dz=-1,1 do
  if (dz==0 and not (dx==0 and dy==0)) or (dz~=0 and dx==0 and dy==0) then
   local k=key({x=q.x+dx,y=q.y+dy,z=q.z+dz})
   if marked[k] and not reach[k] then reach[k]=true;queue[#queue+1]=marked[k] end
  end
 end end end
end
for _,q in ipairs(order) do
 local k=key(q)
 if not reach[k] then
  out.unreached_count=out.unreached_count+1
  if #out.unreached<10 then table.insert(out.unreached,k) end
  if p.clear and p.clear[k] then q.block.designation[q.bx][q.by].dig=df.tile_dig_designation.No;out.cleared=(out.cleared or 0)+1 end
 end
end
-- A miner without a pick cannot dig. The game sometimes never sends one to
-- fetch a pick that lies free; asking it to look at the dwarf's equipment
-- again does (seen in play: two picks lay on the ground for hours).
local is_pick,spare={},0
for _,i in ipairs(df.global.world.items.other.WEAPON) do
 local def=dfhack.items.getSubtypeDef(i:getType(),i:getSubtype())
 if def and def.skill_melee==df.job_skill.MINING then
  is_pick[i.id]=true
  local f=i.flags
  if not (f.forbid or f.in_job or f.trader or f.removed or f.garbage_collect) and not dfhack.items.getHolderUnit(i) then spare=spare+1 end
 end
end
out.unequipped=0
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local resting=false  -- A miner lying wounded is not counted (0.87.0).
 pcall(function() resting=(u.job.current_job and u.job.current_job.job_type==df.job_type.Rest) or u.health.flags.rq_diagnosis end)
 if u.status.labors.MINE and not resting then
  out.miners=out.miners+1
  local has=false
  for _,inv in ipairs(u.inventory) do if is_pick[inv.item.id] then has=true end end
  if not has then
   out.unequipped=out.unequipped+1
   if spare>0 then pcall(function() u.uniform.pickup_flags.update=true end) end
  end
 end
end
out.spare_picks=spare
-- Building jobs the game suspended (a fight left bodies on the site, a dwarf
-- stood in the way) are taken up again; DFHack's unsuspend leaves alone the
-- ones that wait for materials or would wall a builder in.
-- 0.100.418: furniture before polish. DFHack's suspendmanager holds back whatever stands on floor still to be smoothed, and with
-- 3,900 smoothing jobs and a few stoneworkers that was every table, chair, door and cabinet of Hallcages, for seasons. Smoothing
-- nobody has begun under a building that waits is called off (the finished room is smoothed afterwards), and the building goes on.
out.unpolished=0
do
 local smooth
 for _,j in utils.listpairs(df.global.world.jobs.list) do
  if j.job_type==df.job_type.ConstructBuilding and j.flags.suspend then
   local b=dfhack.job.getHolder(j)
   if b then
    if not smooth then smooth={}
     for _,s in utils.listpairs(df.global.world.jobs.list) do local t=df.job_type[s.job_type]
      if t and (t:find('^Smooth') or t:find('^Detail')) then smooth[s.pos.x..','..s.pos.y..','..s.pos.z]=s end end end
    local cleared,held=0,false
    for x=b.x1,b.x2 do for y=b.y1,b.y2 do
     local k=x..','..y..','..b.z local s=smooth[k]
     local block=dfhack.maps.getTileBlock(x,y,b.z)
     if s then if not dfhack.job.getWorker(s) and dfhack.job.removeJob(s) then smooth[k]=nil cleared=cleared+1 else held=true end end
     if block and block.designation[x%16][y%16].smooth~=0 then block.designation[x%16][y%16].smooth=0 cleared=cleared+1 end
    end end
    if cleared>0 and not held then j.flags.suspend=false out.unpolished=out.unpolished+1 end
   end
  end
 end
end
out.suspended=0
for _,j in utils.listpairs(df.global.world.jobs.list) do
 if j.job_type==df.job_type.ConstructBuilding and j.flags.suspend then out.suspended=out.suspended+1 end
end
if out.suspended>0 then pcall(dfhack.run_command_silent,'unsuspend') end
-- A building whose job stays suspended a day later (the site was not clear:
-- the carpenter's workshop sat so for two months) is taken up again directly;
-- the builders then clear the site themselves.
_G.claude_suspended=_G.claude_suspended or {}
local now=df.global.cur_year*403200+df.global.cur_year_tick
out.resumed=0
for _,j in utils.listpairs(df.global.world.jobs.list) do
 if j.job_type==df.job_type.ConstructBuilding and j.flags.suspend and #j.items>0 then
  local since=_G.claude_suspended[j.id]
  if not since then _G.claude_suspended[j.id]=now
  elseif now-since>=1200 then j.flags.suspend=false;_G.claude_suspended[j.id]=nil;out.resumed=out.resumed+1 end
 end
end
-- Furniture placed in plan and waiting for "a matching item" (0.100.2; the owner:
-- "suspended beds, don't wait for a matching bed, place the beds that are available").
-- 30 beds stood suspended by DFHack's buildingplan while 25 beds lay loose in the fort.
-- A planned bed, table, chair, door, cabinet, chest or coffin with no item yet is placed
-- again with a free one of its kind that can be carried to it (any material, any quality).
out.placed=0
pcall(function()
 local KIND={Bed='BED',Table='TABLE',Chair='CHAIR',Door='DOOR',Cabinet='CABINET',Box='BOX',Coffin='COFFIN',Statue='STATUE'}
 local loose={}
 local function free_item(i)
  local f=i.flags
  return not (f.in_building or f.in_job or f.forbid or f.trader or f.dump or f.garbage_collect or f.removed or f.in_inventory or f.hostile or f.construction)
 end
 local todo={}
 for _,b in ipairs(df.global.world.buildings.all) do
  local t=df.building_type[b:getType()]
  if KIND[t] and b:getBuildStage()<b:getMaxBuildStage() then
   local j=b.jobs[0]
   if j and j.job_type==df.job_type.ConstructBuilding and #j.items==0 and not dfhack.job.getWorker(j) then table.insert(todo,{b=b,t=t}) end
  end
 end
 for _,w in ipairs(todo) do
  if out.placed>=40 then break end
  local kind=KIND[w.t]
  if not loose[kind] then
   loose[kind]={}
   for _,i in ipairs(df.global.world.items.other[kind]) do if free_item(i) then table.insert(loose[kind],i) end end
  end
  local b=w.b
  local pos={x=b.x1,y=b.y1,z=b.z}
  local pick
  for n,i in ipairs(loose[kind]) do
   local x,y,z=dfhack.items.getPosition(i)
   if x and dfhack.maps.canWalkBetween(xyz2pos(x,y,z),pos) then pick=n break end
  end
  if pick then
   local item=table.remove(loose[kind],pick)
   local ok=pcall(dfhack.buildings.deconstruct,b)
   if ok and not dfhack.buildings.findAtTile(pos.x,pos.y,pos.z) then
    local done,nb=pcall(dfhack.buildings.constructBuilding,{type=df.building_type[w.t],pos=pos,items={item}})
    if done and nb then out.placed=out.placed+1 end
   end
  end
 end
end)
-- Dig jobs that nobody works and no miner can reach (a level sealed) are
-- dropped: they only crowd the job list. Not every unworked job whose tile
-- shows no mark (0.95.2): the game clears the mark when it posts the job, so
-- that rule dropped every waiting dig job in the fort, and the tile's mark was
-- lost with it; the rooms marked it again, and it was dropped again.
out.dropped=0
local stale={}
for _,j in utils.listpairs(df.global.world.jobs.list) do
 if DIG[df.job_type[j.job_type]] and not dfhack.job.getWorker(j) then
  local f=dfhack.maps.getTileFlags(j.pos)
  if f and f.dig==df.tile_dig_designation.No and not reachable({x=j.pos.x,y=j.pos.y,z=j.pos.z}) then stale[#stale+1]=j end
 end
end
for _,j in ipairs(stale) do if pcall(dfhack.job.removeJob,j) then out.dropped=out.dropped+1 end end
out.copies=0
for _,j in ipairs(copies) do if pcall(dfhack.job.removeJob,j) then out.copies=out.copies+1 end end
out.tick=df.global.cur_year_tick;out.year=df.global.cur_year;out.paused=df.global.pause_state
print('DIG_WATCH:'..require('json').encode(out))
