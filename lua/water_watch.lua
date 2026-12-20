-- The water watch (0.100.99): runs inside the game every 100 ticks (DFHack "repeat").
-- Safetytrumpets drowned in year 252: a corridor of level -1 was dug diagonally beneath a
-- brook, the brook drained into the fort, every room of the level flooded seven deep and
-- the seven founders died of thirst. Whatever marks the ground (rooms, core, well, farms,
-- prospecting, the player), no dig is left that would open the fort beneath or beside
-- natural surface water:
--   * any tile within two tiles (across) of brook, river or pool ground one level up;
--   * any tile next to such water on its own level, unless it is a channel (the way the
--     fort makes a ramp down to a shore on purpose, water_access.lua).
-- Brook and pool ground counts dry or frozen: a dry brook fills again.
-- What it takes back is kept in _G.claude_water_watch for the overseer to read and tell.
local w=rawget(_G,'claude_water_watch')
local site=df.global.plotinfo.site_id
if not w or w.site~=site then w={cleared=0,log={},site=site};rawset(_G,'claude_water_watch',w) end  -- A new fort starts afresh.
local WATER={[df.tiletype_material.BROOK]=true,[df.tiletype_material.RIVER]=true,
 [df.tiletype_material.POOL]=true,[df.tiletype_material.FROZEN_LIQUID]=true}
local No,Channel=df.tile_dig_designation.No,df.tile_dig_designation.Channel
local function natural(x,y,z)
 local tt=dfhack.maps.getTileType(x,y,z)
 if not tt then return false end
 local a=df.tiletype.attrs[tt]
 if not WATER[a.material] then return false end
 local f=dfhack.maps.getTileFlags(x,y,z)
 return f and not f.hidden
end
local function near_water(x,y,z,dig)
 for dx=-2,2 do for dy=-2,2 do
  if natural(x+dx,y+dy,z+1) then return 'beneath surface water' end
 end end
 if dig~=Channel then
  for dx=-1,1 do for dy=-1,1 do
   if (dx~=0 or dy~=0) and natural(x+dx,y+dy,z) then return 'beside surface water' end
  end end
 end
end
for _,b in ipairs(df.global.world.map.map_blocks) do
 if b.flags.designated then
  local bx,by,z=b.map_pos.x,b.map_pos.y,b.map_pos.z
  for i=0,15 do for j=0,15 do
   local d=b.designation[i][j]
   if d.dig~=No then
    local why=near_water(bx+i,by+j,z,d.dig)
    if why then
     d.dig=No
     w.cleared=w.cleared+1
     if #w.log<200 then table.insert(w.log,{x=bx+i,y=by+j,z=z,why=why,tick=df.global.cur_year_tick,year=df.global.cur_year}) end
    end
   end
  end end
 end
end
-- Dig jobs already taken (0.100.101): taking back the mark does not stop a miner who has the job. Brassvessels'
-- corridors broke into two murky pools that way while the watch cleared 67 marks. Such jobs are cancelled.
local DIGJOB={[df.job_type.Dig]=true,[df.job_type.DigChannel]=true,[df.job_type.CarveRamp]=true,
 [df.job_type.CarveUpwardStaircase]=true,[df.job_type.CarveDownwardStaircase]=true,[df.job_type.CarveUpDownStaircase]=true}
local doomed={}
local link=df.global.world.jobs.list.next
while link do
 local job=link.item
 if job and DIGJOB[job.job_type] then
  local why=near_water(job.pos.x,job.pos.y,job.pos.z,job.job_type==df.job_type.DigChannel and Channel or No)
  if why then table.insert(doomed,{job=job,why=why}) end
 end
 link=link.next
end
for _,d in ipairs(doomed) do
 local x,y,z=d.job.pos.x,d.job.pos.y,d.job.pos.z
 if pcall(dfhack.job.removeJob,d.job) then
  w.cancelled=(w.cancelled or 0)+1
  w.cleared=w.cleared+1
  if #w.log<200 then table.insert(w.log,{x=x,y=y,z=z,why=d.why..' (job cancelled)',tick=df.global.cur_year_tick,year=df.global.cur_year}) end
 end
end
