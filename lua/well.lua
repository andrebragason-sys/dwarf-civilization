-- A winter-proof underground well, by one of two approaches.
-- `p` comes from Python: save, site, mode ('survey' | 'advance'), plan, designate.
--
-- Fair play: only what the dwarves have uncovered counts. Hidden tiles are
-- unknown ground: they may be dug into, but whether they hold water, rock or
-- open space is learned only when digging reveals them.
--
-- tunnel:  explore for an aquifer by digging. A stair shaft goes down one level
--          at a time; each dug level reveals its neighbours. Past ten levels, or
--          when the shaft is blocked, a corridor goes sideways from the shaft
--          bottom with a one-level probe stair every four tiles. When a revealed
--          neighbour of a dug tile is aquifer, the tile above that aquifer is dug
--          from the level above and channelled, and the well goes over the hole.
-- cistern: stairs one level down to a small room: a walkway row and a 2x3 pit.
--          A pond zone has dwarves carry river water into the pit with buckets;
--          the well goes over the pit. Underground water does not freeze.
-- Scans are small and bounded: a long Lua call freezes the game.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local started=os.clock()
local function emit(t) t.seconds=os.clock()-started;print('WELL_RESULT:'..json.encode(t)) end
local citizens=dfhack.units.getCitizens(true,true)
if #citizens==0 and not p.anchor then emit({status='no_citizens'}) return end
local anchor=p.anchor
if not anchor then
 for _,b in ipairs(df.global.world.buildings.all) do
  if b:getType()==df.building_type.Wagon then anchor={x=b.centerx,y=b.centery,z=b.z};break end
 end
end
anchor=anchor or citizens[1].pos
local mx,my,mz=dfhack.maps.getTileSize()
local function inside(q) return q.x>=1 and q.y>=1 and q.z>=1 and q.x<mx-1 and q.y<my-1 and q.z<mz-1 end
-- Plain coordinates: plan tiles carry extra fields DFHack will not accept.
local function xyz(q) return {x=q.x,y=q.y,z=q.z} end
local function attrs(q) local t=dfhack.maps.getTileType(xyz(q)); return t and df.tiletype.attrs[t] end
local function shape(q) local a=attrs(q); return a and df.tiletype_shape[a.shape] end
local function material(q) local a=attrs(q); return a and df.tiletype_material[a.material] end
local function flags(q) return dfhack.maps.getTileFlags(xyz(q)) end
local function at(q,dx,dy,dz) return {x=q.x+(dx or 0),y=q.y+(dy or 0),z=q.z+(dz or 0)} end
local DIGGABLE={STONE=true,SOIL=true,MINERAL=true,LAVA_STONE=true}
local OPEN={FLOOR=true,STAIR_UP=true,STAIR_DOWN=true,STAIR_UPDOWN=true,RAMP=true}
local function revealed(q) local f=flags(q); return f and not f.hidden end
-- Water the dwarves can see: an uncovered aquifer tile or standing water.
local function wet(q)
 local f=flags(q)
 return f and not f.hidden and (f.water_table or f.flow_size>0)
end
-- Ground we know we must not dig: seen water, seen open space, seen odd material.
local function known_bad(q)
 if not inside(q) then return true end
 if not revealed(q) then return false end
 if wet(q) then return true end
 local s=shape(q)
 if s=='WALL' then return not DIGGABLE[material(q)] end
 return not OPEN[s]
end
local function seen_wet_neighbour(q)
 for dx=-1,1 do for dy=-1,1 do if not (dx==0 and dy==0) and wet(at(q,dx,dy,0)) then return true end end end
 return false
end
-- Safe to dig: not known bad, and no water the dwarves have seen beside it, above or below.
local function safe(q)
 return not known_bad(q) and not seen_wet_neighbour(q) and not wet(at(q,0,0,1)) and not wet(at(q,0,0,-1))
end
-- Tiles to keep clear: the core's hall and office, and starts tried before.
local avoid={}
for _,a in ipairs(p.avoid or {}) do avoid[a.x..','..a.y..','..a.z]=true end
local function avoided(q) return avoid[q.x..','..q.y..','..q.z] end

-- A well stands over open space: a dwarf draws from a tile beside it (0.100.105; Brassvessels' working well over its
-- channelled stair was counted unreachable because its own tile cannot be walked on).
local function well_reachable(b)
 local c={x=b.centerx,y=b.centery,z=b.z}
 if dfhack.maps.canWalkBetween(anchor,c) then return true end
 for dx=-1,1 do for dy=-1,1 do
  if (dx~=0 or dy~=0) and dfhack.maps.canWalkBetween(anchor,{x=c.x+dx,y=c.y+dy,z=c.z}) then return true end
 end end
 return false
end
local function wells()
 local found={}
 for _,b in ipairs(df.global.world.buildings.all) do
  if b:getType()==df.building_type.Well then
   table.insert(found,{id=b.id,x=b.centerx,y=b.centery,z=b.z,complete=b:getBuildStage()==b:getMaxBuildStage(),
    reachable=well_reachable(b)})
  end
 end
 return found
end
-- Water reachable down an open column from q (only open, therefore seen, tiles).
local function column(q)
 for dz=1,40 do   -- 0.100.427: as far as a shaft over a cavern lake goes; a bucket's rope has no length
  local b=at(q,0,0,-dz);local f=flags(b)
  if not f then return {depth=dz,state='edge'} end
  if f.flow_size>0 then return {depth=dz,state='water',flow=f.flow_size} end
  local s=shape(b)
  if s~='EMPTY' and s~='RAMP_TOP' then return {depth=dz,state='dry'} end
 end
 return {depth=40,state='deep'}
end

if p.mode=='survey' then
 local existing=wells()
 -- Starting points: reachable floor near the fort.
 local starts={}
 for z=anchor.z-2,anchor.z+1 do for x=anchor.x-20,anchor.x+20 do for y=anchor.y-20,anchor.y+20 do
  local q={x=x,y=y,z=z}
  if inside(q) then
   local f,o=flags(q)
   if f and o.building==0 and shape(q)=='FLOOR' and f.flow_size==0 and f.dig==df.tile_dig_designation.No
    and not avoided(q) and dfhack.maps.canWalkBetween(anchor,q) then table.insert(starts,q) end
  end
 end end end
 table.sort(starts,function(a,b)
  return math.abs(a.x-anchor.x)+math.abs(a.y-anchor.y)+3*math.abs(a.z-anchor.z)
   <math.abs(b.x-anchor.x)+math.abs(b.y-anchor.y)+3*math.abs(b.z-anchor.z) end)
 -- Tunnel: any start whose ground below is not known to be bad.
 local tunnel,tunnel_reason
 for n=1,math.min(#starts,200) do
  local s=starts[n]
  -- 0.100.388: never over ground already dug: a stair cannot be cut into a hall's open floor, and Hallcages' tunnel
  -- waited over its own workshop hall for ever.
  local solid=true
  for dz=1,10 do local b=at(s,0,0,-dz) if inside(b) and revealed(b) and shape(b)~='WALL' then solid=false break end end
  if solid and safe(at(s,0,0,-1)) and not seen_wet_neighbour(s) then
   tunnel={kind='tunnel',start=s,explore={phase='down',bottom=s.z,levels=0,watch={},pending={},tried_dirs=0}}
   break
  end
 end
 if not tunnel then tunnel_reason='no reachable floor with diggable ground below it' end
 -- Cistern: one level below a start, a 3-wide room: walkway row, then a 2-deep pit.
 local cistern,cistern_reason
 local dirs={{1,0},{-1,0},{0,1},{0,-1}}
 for n=1,math.min(#starts,300) do
  local s=starts[n];local zr=s.z-1
  local down={x=s.x,y=s.y,z=zr}
  if safe(down) and not flags(down).outside then
   for _,d in ipairs(dirs) do
    local fx,fy=d[1],d[2];local sx,sy=fy,fx
    local walk,pit,ok={}, {},true
    for row=1,3 do for side=-1,1 do
     local q={x=s.x+fx*row+sx*side,y=s.y+fy*row+sy*side,z=zr}
     if not safe(q) or flags(q).outside or avoided(q) then ok=false end
     if row==1 then table.insert(walk,q) else
      table.insert(pit,q)
      if not safe(at(q,0,0,-1)) then ok=false end
     end
    end end
    if ok then
     local dig={{x=s.x,y=s.y,z=s.z,dig='DownStair'},{x=s.x,y=s.y,z=zr,dig='UpStair'}}
     for _,q in ipairs(walk) do table.insert(dig,{x=q.x,y=q.y,z=zr,dig='Default'}) end
     for _,q in ipairs(pit) do table.insert(dig,{x=q.x,y=q.y,z=zr,dig='Default'}) end
     local channels={}
     for _,q in ipairs(pit) do table.insert(channels,{x=q.x,y=q.y,z=zr,dig='Channel'}) end
     local xs,ys={},{}
     for _,q in ipairs(pit) do table.insert(xs,q.x);table.insert(ys,q.y) end
     local x0,y0=math.min(table.unpack(xs)),math.min(table.unpack(ys))
     local x1,y1=math.max(table.unpack(xs)),math.max(table.unpack(ys))
     cistern={kind='cistern',start=s,well={x=s.x+fx*2,y=s.y+fy*2,z=zr},work={x=s.x+fx,y=s.y+fy,z=zr},
      stages={dig,channels},pond={x=x0,y=y0,z=zr,width=x1-x0+1,height=y1-y0+1},levels_down=1,pit_tiles=#pit}
     break
    end
   end
  end
  if cistern then break end
 end
 if not cistern then cistern_reason='no ground one level below the fort that is not known to be wet or open' end
 -- Over water (0.100.99): a reachable floor with fresh standing water three or more deep straight below it (a
 -- flooded level, a filled pit, a river under an overhang). One channel opens the floor and the well stands over
 -- it at once. Safetytrumpets' level -1 stood seven deep in brook water while its dwarves died of thirst: they
 -- would not drink from water that deep, and no well was ever put over it.
 local over,over_reason
 -- 0.100.104: as a player would, any tile a dwarf can stand on counts, a stair too (Brassvessels' old quarry stair stood
 -- over seven feet of aquifer water beside the core, and was passed by because it was not plain floor).
 -- A brook's top counts too (the wiki's well guide: "channel out a brook's surface tile" and build over it); the
 -- channel opens it and the well checks the water beneath before it is built. Underground places come first: a well
 -- outside freezes in winter.
 local STAND={FLOOR=true,STAIR_UP=true,STAIR_DOWN=true,STAIR_UPDOWN=true,BROOK_TOP=true}
 local best_over
 for z=anchor.z-3,anchor.z+1 do for x=anchor.x-40,anchor.x+40 do for y=anchor.y-40,anchor.y+40 do
  local s={x=x,y=y,z=z}
  if inside(s) and STAND[shape(s) or ''] then
   local b=at(s,0,0,-1);local fb=flags(b);local fs,os=flags(s)
   local brook=shape(s)=='BROOK_TOP'
   local below_ok=fb and not fb.hidden and (fb.liquid_type==false or fb.liquid_type==0) and not fb.water_salt and shape(b)~='WALL'
    and (fb.flow_size>=3 or (brook and fb.flow_size>=1))
   if below_ok and fs and fs.flow_size==0 and os.building==0 then
    -- A dwarf must reach a tile beside it to dig the channel and build.
    local reach=false
    for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
     local n=at(s,d[1],d[2],0)
     if inside(n) and OPEN[shape(n) or ''] and dfhack.maps.canWalkBetween(anchor,n) then reach=true end
    end
    if reach then
     local dist=math.abs(x-anchor.x)+math.abs(y-anchor.y)+3*math.abs(z-anchor.z)+(fs.outside and 60 or 0)
     if not best_over or dist<best_over.dist then best_over={dist=dist,s=s} end
    end
   end
  end
 end end end
 if best_over then
  local s=best_over.s
  over={kind='over_water',start=s,well={x=s.x,y=s.y,z=s.z},stages={{{x=s.x,y=s.y,z=s.z,dig='Channel'}}}}
 end
 if not over then over_reason='no reachable floor with standing fresh water just below it' end
 emit({status='surveyed',wells=existing,tunnel=tunnel,tunnel_reason=tunnel_reason,
  cistern=cistern,cistern_reason=cistern_reason,over_water=over,over_water_reason=over_reason,starts=#starts})
 return
end

-- advance --------------------------------------------------------------------
local plan=p.plan
-- 0.100.104: any finished well the dwarves can reach ends the goal, whoever built it (Brassvessels' well over its
-- flooded quarry stair stood working while this plan went on tunnelling).
for _,w in ipairs(wells()) do
 if w.complete and w.reachable then emit({status='working',kind=plan and plan.kind,well={x=w.x,y=w.y,z=w.z},other_well=true}) return end
end
local DIG={Default=df.tile_dig_designation.Default,DownStair=df.tile_dig_designation.DownStair,
 UpStair=df.tile_dig_designation.UpStair,UpDownStair=df.tile_dig_designation.UpDownStair,
 Channel=df.tile_dig_designation.Channel}
local DONE={Default=OPEN,DownStair={STAIR_DOWN=true,STAIR_UPDOWN=true},UpStair={STAIR_UP=true,STAIR_UPDOWN=true},
 UpDownStair={STAIR_UPDOWN=true,STAIR_DOWN=true},Channel={EMPTY=true,RAMP_TOP=true}}
local function done(t)
 local s=shape(t)
 return DONE[t.dig][s] or (t.dig~='Channel' and s=='EMPTY')
end
-- What the game will dig on this tile (0.100.102): an up/down stair cannot be carved into a floor that is already
-- open (Brassvessels' tunnel waited on one under its first stair: the core hall had dug that tile), so the floor gets
-- a down stair, the way on down; an up stair wanted on an open floor is already as good as dug.
local function dig_for(t)
 local s=shape(t)
 if s=='FLOOR' and (t.dig=='UpDownStair' or t.dig=='UpStair') then return t.dig=='UpDownStair' and 'DownStair' or nil end
 if s=='STAIR_UP' and t.dig=='UpDownStair' then return 'DownStair' end
 return t.dig
end
-- Damp dig (0.100.106; owner 2026-12-14: "When purposefully digging through an aquifer of course we should be using the
-- dig through damp method"): DFHack's dig marker keeps the game from cancelling the job on damp stone.
local function damp(pos) pcall(function() require('plugins.dig').addTileDampDig(pos) end) end
local function designate(t)
 local f=flags(t)
 local want=dig_for(t)
 if want and f.dig~=DIG[want] then f.dig=DIG[want];dfhack.maps.getTileBlock(xyz(t)).flags.designated=true end
 if want then damp(xyz(t)) end
end

-- Tunnel exploration, until an aquifer has been uncovered.
if plan.kind=='tunnel' and plan.explore.phase~='found' then
 local e=plan.explore
 local s=plan.start
 local state={kind='tunnel',phase=e.phase,levels=e.levels}
 -- 1. Look around every dug tile we watch: an uncovered aquifer beside it, or below it?
 for _,w in ipairs(e.watch) do
  if done(w) and not e.found then
   for dx=-1,1 do for dy=-1,1 do
    local a=at(w,dx,dy,0)
    local fa=flags(a)
    if not (dx==0 and dy==0) and fa and not fa.hidden and fa.water_table then
     local well={x=a.x,y=a.y,z=a.z+1};local work={x=w.x,y=w.y,z=w.z+1}
     if not wet(well) and not known_bad(well) and not e.found then
      e.found={well=well,work=work,aquifer=a}
     end
    end
   end end
   local below=at(w,0,0,-1);local fb=flags(below)
   if not e.found and fb and not fb.hidden and fb.water_table then
    -- Aquifer right under the stair: dig the tile beside it and open that one down.
    for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
     local n=at(w,d[1],d[2],0)
     if not e.found and not known_bad(n) and not wet(n) then
      e.found={well=n,work={x=w.x,y=w.y,z=w.z},aquifer=below}
     end
    end
   end
  end
 end
 -- 2. Wait for the last designations. One the game cancelled next to water it has
 -- shown the dwarves means the way is blocked; never designate it again.
 local waiting,blocked=0,false
 if not e.found then
  for _,t in ipairs(e.pending) do
   if not done(t) then
    if flags(t).dig==df.tile_dig_designation.No then
     if known_bad(t) or wet(t) or seen_wet_neighbour(t) or wet(at(t,0,0,-1)) then blocked=true
     elseif p.designate then designate(t);waiting=waiting+1 end
    else waiting=waiting+1 end
   end
  end
 end
 if e.found then
  plan.well=e.found.well;plan.work=e.found.work
  plan.stages={{{x=plan.well.x,y=plan.well.y,z=plan.well.z,dig='Default'}},
   {{x=plan.well.x,y=plan.well.y,z=plan.well.z,dig='Channel'}}}
  e.phase='found'
  state.status='aquifer_found';state.found=e.found;state.plan=plan
  emit(state)
  return
 end
 if waiting>0 and not blocked then state.status='exploring_'..e.phase;state.waiting=waiting;emit(state) return end
 if not p.designate then state.status='exploring_'..e.phase;emit(state) return end
 e.pending={}
 -- 3. Dig further.
 if e.phase=='down' then
  local q={x=s.x,y=s.y,z=e.bottom-1}
  if blocked or e.levels>=10 or not safe(q) or seen_wet_neighbour(at(q,0,0,1)) then
   e.phase='sideways'
  else
   if e.levels==0 then local top={x=s.x,y=s.y,z=s.z,dig='DownStair'};designate(top);table.insert(e.pending,top) end
   local t={x=q.x,y=q.y,z=q.z,dig='UpDownStair'}
   designate(t);table.insert(e.pending,t);table.insert(e.watch,t)
   e.bottom=q.z;e.levels=e.levels+1
  end
 end
 if e.phase=='sideways' and #e.pending==0 then
  -- Corridor on the deepest dry shaft level, away from the nearest map edge first.
  local DIRS={{1,0},{-1,0},{0,1},{0,-1}}
  table.sort(DIRS,function(a,b)
   local function room(d) return (d[1]>0 and mx-s.x) or (d[1]<0 and s.x) or (d[2]>0 and my-s.y) or s.y end
   return room(a)>room(b) end)
  e.corridor=e.corridor or {dir=1,length=0}
  local c=e.corridor
  if blocked and c.length>0 then c.dir=c.dir+1;c.length=0 end
  while c.dir<=2 do
   local d=DIRS[c.dir]
   local q={x=s.x+d[1]*(c.length+1),y=s.y+d[2]*(c.length+1),z=e.bottom}
   if c.length>=40 or not safe(q) then c.dir=c.dir+1;c.length=0
   else
    c.length=c.length+1
    if c.length%4==0 and safe(at(q,0,0,-1)) then
     -- A probe: one stair down, to uncover the level below.
     local top={x=q.x,y=q.y,z=q.z,dig='DownStair'};local probe={x=q.x,y=q.y,z=q.z-1,dig='UpStair'}
     designate(top);designate(probe)
     table.insert(e.pending,top);table.insert(e.pending,probe);table.insert(e.watch,probe)
    else
     local t={x=q.x,y=q.y,z=q.z,dig='Default'};designate(t);table.insert(e.pending,t)
    end
    break
   end
  end
  if c.dir>2 then e.phase='exhausted' end
 end
 state.phase=e.phase;state.levels=e.levels;state.corridor=e.corridor
 state.status=(e.phase=='exhausted') and 'exhausted' or ('exploring_'..e.phase)
 state.plan=plan
 emit(state)
 return
end

-- Stages: dig, channel, then pond and well.
local state={kind=plan.kind,well=plan.well}
local w=plan.well
local building
for _,b in ipairs(wells()) do if b.x==w.x and b.y==w.y and b.z==w.z then building=b end end
local stage,remaining
for i,list in ipairs(plan.stages) do
 local left={}
 for _,t in ipairs(list) do if not done(t) then table.insert(left,t) end end
 if #left>0 then stage,remaining=i,left;break end
end
local col=column(w)
state.column=col
-- 0.100.427: over a cavern lake the miners' stair gets a hatch before the last channel opens the cavern, and it is locked as soon
-- as the shaft is through and nobody is on the stair. No well is built before that.
if plan.hatch and (not stage or stage==#plan.stages) then
 local h=plan.hatch
 local b=dfhack.buildings.findAtTile(h.x,h.y,h.z)
 local up=b and b:getType()==df.building_type.Hatch and b:getBuildStage()==b:getMaxBuildStage()
 if not up then
  if not b and p.designate then
   local nb,err=dfhack.buildings.constructBuilding{type=df.building_type.Hatch,pos=xyz(h)}
   if nb then require('plugins.buildingplan').addPlannedBuilding(nb) else state.reason=tostring(err) end
  end
  state.status='sealing' emit(state) return
 end
 if not stage then
  local below=0
  for _,u in ipairs(df.global.world.units.active) do if dfhack.units.isAlive(u) and u.pos.x==h.x and u.pos.y==h.y and u.pos.z<=h.z and u.pos.z>h.z-40 then below=below+1 end end
  if not b.door_flags.forbidden and p.designate and below==0 then b.door_flags.forbidden=true end
  state.locked=b.door_flags.forbidden
  if not state.locked then state.status='sealing' emit(state) return end
 end
end
if stage then
 state.stage=stage;state.remaining=#remaining
 local designated,blocked=0,0
 for _,t in ipairs(remaining) do
  local f=flags(t)
  if dig_for(t) and f.dig==DIG[dig_for(t)] then designated=designated+1
  elseif p.designate then
   -- Only water the dwarves have uncovered stops the digging. The tunnel's final
   -- channel is meant to open the aquifer, so only it may sit beside water.
   local breach=((plan.kind=='tunnel' or plan.kind=='lake') and t.dig=='Channel')
   -- What seeps into a shaft over a lake runs off below once the shaft is through (0.100.429).
   if (f.flow_size>0 and not (plan.kind=='lake' and breach and f.flow_size<5)) or (not breach and (wet(t) or seen_wet_neighbour(t))) then blocked=blocked+1
   else designate(t);designated=designated+1 end
  end
 end
 if blocked>0 and p.designate then
  -- Abandoning this plan: take back every designation it still has, so no miner
  -- keeps digging towards the water.
  for _,list in ipairs(plan.stages) do for _,t in ipairs(list) do
   if not done(t) then flags(t).dig=df.tile_dig_designation.No end
  end end
 end
 state.blocked=blocked
 state.status=(blocked>0) and 'flooded' or ((designated==#remaining) and (stage==1 and 'digging_access' or 'digging_pit') or 'needs_designation')
 emit(state)
 return
end
-- All digging done.
if plan.kind=='cistern' then
 local pond
 for _,b in ipairs(df.global.world.buildings.all) do
  if b:getType()==df.building_type.Civzone and b:getSubtype()==df.civzone_type.Pond and b.z==plan.pond.z
   and b.x1<=plan.pond.x and b.x2>=plan.pond.x and b.y1<=plan.pond.y and b.y2>=plan.pond.y then pond=b end
 end
 if not pond and p.designate then
  local fields={assigned_unit_id=-1,room={x=plan.pond.x,y=plan.pond.y,width=plan.pond.width,height=plan.pond.height}}
  local bld,err=dfhack.buildings.constructBuilding{type=df.building_type.Civzone,subtype=df.civzone_type.Pond,
   abstract=true,pos={x=plan.pond.x,y=plan.pond.y,z=plan.pond.z},width=plan.pond.width,height=plan.pond.height,fields=fields}
  if bld then
   bld.zone_settings.pond.flag.keep_filled=true
   bld.spec_sub_flag.active=true
   pond=bld;state.pond_created=true
  else state.pond_error=tostring(err) end
 end
 state.pond=pond and pond.id or nil
end
if building and building.complete then
 state.status=(col.state=='water') and 'working' or 'built_dry'
elseif building then
 state.status='planned'
 local b=df.building.find(building.id)
 local job=b and #b.jobs>0 and b.jobs[0]
 if job then
  state.needs={}
  -- v50 keeps the list in job_items.elements; a quantity of 0 means already brought.
  local list=job.job_items.elements or job.job_items
  for _,ji in ipairs(list) do
   if ji.quantity>0 then table.insert(state.needs,{item=df.item_type[ji.item_type],quantity=ji.quantity}) end
  end
 end
elseif col.state=='water' then
 if p.designate then
  local bld,err=dfhack.buildings.constructBuilding{type=df.building_type.Well,pos=w}
  if not bld then state.status='build_failed';state.reason=tostring(err)
  else require('plugins.buildingplan').addPlannedBuilding(bld);state.status='planned' end
 else state.status='ready_to_build' end
else
 state.status=(plan.kind=='cistern') and 'filling' or 'waiting_for_water'
end
emit(state)
