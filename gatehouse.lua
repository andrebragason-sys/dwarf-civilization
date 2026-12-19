-- The surface gatehouse (0.100.180; defence plan step 3, approved by the owner 2026-12-16 22:25, built overnight
-- 2026-12-17). `p`: save, site, act, rect {x1,y1,x2,y2,z}, wagon {x,y1,y2} (west wall), foot {x,y} (south wall, near).
-- A wall of built walls round the courtyard (depot, stairs, farms), with:
--   a 3-wide drawbridge in the west wall for wagons, lowered (open) by default: a bridge with no lever stays down;
--   a door in the south wall for those on foot (the killbox lane, step 4, will begin there).
-- Each tile of the line, by what is on it:
--   floor, pebbles   : a wall (planned, any building stone, as the game finds it);
--   natural wall      : already shut;
--   open space        : the ground falls away: a wall on the level below and one on top of it;
--   shrub, sapling, boulder: a wall planned over it, as the game allows;
--   tree trunk        : marked for felling;
--   a building or zone: left alone, reported.
-- Run once a game day; each run finishes what the last could not.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
-- The courtyard, the first time: round the depot, the farm plots and every way down on the gate's level, two tiles
-- clear; the wagon gate in the wall nearest the depot, level with its middle; the foot gate in the opposite wall.
if not p.rect then
 local z=p.gate.z local x1,y1,x2,y2=p.gate.x,p.gate.y,p.gate.x,p.gate.y local depot
 local function take(a,b,c,d) x1=math.min(x1,a);y1=math.min(y1,b);x2=math.max(x2,c);y2=math.max(y2,d) end
 for _,b in ipairs(df.global.world.buildings.all) do
  if b.z==z then local t=b:getType()
   if t==df.building_type.TradeDepot then depot=b;take(b.x1,b.y1,b.x2,b.y2)
   elseif t==df.building_type.FarmPlot or t==df.building_type.Hatch then take(b.x1,b.y1,b.x2,b.y2) end
  end
 end
 x1,y1,x2,y2=x1-2,y1-2,x2+2,y2+2
 p.rect={x1=x1,y1=y1,x2=x2,y2=y2,z=z}
 local cx,cy=depot and depot.centerx or p.gate.x,depot and depot.centery or p.gate.y
 local d={w=cx-x1,e=x2-cx,n=cy-y1,s=y2-cy} local side='w' for k,v in pairs(d) do if v<d[side] then side=k end end
 if side=='w' or side=='e' then p.wagon={x=side=='w' and x1 or x2,y1=cy-1,y2=cy+1};p.foot={x=math.floor((x1+x2)/2),y=y2}
 else p.wagon={y=side=='n' and y1 or y2,x1=cx-1,x2=cx+1,horizontal=true};p.foot={x=side=='n' and x2 or x1,y=math.floor((y1+y2)/2),side=true} end
end
local R=p.rect
local out={walls=0,planned=0,waiting=0,shrubs=0,saplings=0,trees=0,blocked={},bridge=nil,door=nil}
local function shape(x,y,z) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype_shape[df.tiletype.attrs[tt].shape] end
local function mat(x,y,z) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype_material[df.tiletype.attrs[tt].material] end
local function plan(kind,x,y,z,extra)
 local spec={type=kind,pos=xyz2pos(x,y,z)}
 for k,v in pairs(extra or {}) do spec[k]=v end
 local ok,b=pcall(dfhack.buildings.constructBuilding,spec)
 if ok and b then pcall(function() require('plugins.buildingplan').addPlannedBuilding(b) end) return b end
end
local gate={}
local W=p.wagon
local wtiles={}
if W.horizontal then for x=W.x1,W.x2 do wtiles[#wtiles+1]={x,W.y} end else for y=W.y1,W.y2 do wtiles[#wtiles+1]={W.x,y} end end
for _,t in ipairs(wtiles) do gate[t[1]..','..t[2]]='bridge' end
-- The door: the floor tile of the south wall nearest the asked place.
local door
for x=R.x1,R.x2 do for _,y in ipairs({R.y1,R.y2}) do local b=dfhack.buildings.findAtTile(x,y,R.z)
 if b and b:getType()==df.building_type.Door then door={x=x,y=y} end end end
for y=R.y1,R.y2 do for _,x in ipairs({R.x1,R.x2}) do local b=dfhack.buildings.findAtTile(x,y,R.z)
 if not door and b and b:getType()==df.building_type.Door then door={x=x,y=y} end end end
for d=0,8 do
 if p.foot.side then for _,y in ipairs({p.foot.y-d,p.foot.y+d}) do
  if not door and y>R.y1 and y<R.y2 and shape(p.foot.x,y,R.z)=='FLOOR' then door={x=p.foot.x,y=y} end end
 else for _,x in ipairs({p.foot.x-d,p.foot.x+d}) do
  if not door and x>R.x1 and x<R.x2 and shape(x,p.foot.y,R.z)=='FLOOR' then door={x=x,y=p.foot.y} end end end
end
if door then gate[door.x..','..door.y]='door' end
local line={}
for x=R.x1,R.x2 do line[#line+1]={x,R.y1};line[#line+1]={x,R.y2} end
for y=R.y1+1,R.y2-1 do line[#line+1]={R.x1,y};line[#line+1]={R.x2,y} end
-- 0.100.260 (owner, 2026-12-19 20:50: "when building walls on the surface, make sure to cut down trees in their path,
-- before placing down the walls"): any part of a tree on a wall's tile (trunk, branch, twig, root) marks that tree for
-- felling; the wall waits until the tile is clear.
local TREE_SHAPES={TREE=true,TRUNK_BRANCH=true,BRANCH=true,TWIG=true}
-- 0.100.261 (owner, 21:11): no felling while enemies are in sight above ground, so no woodcutter is caught outside.
local enemies_out=false
for _,u in ipairs(df.global.world.units.active) do
 if not enemies_out and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not u.flags1.caged
   and not dfhack.units.isHidden(u) and (dfhack.units.isInvader(u) or dfhack.units.isGreatDanger(u) or dfhack.units.isDanger(u)) then
  local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
  if f and f.outside then enemies_out=true end
 end
end
out.felling_held=enemies_out or nil
local function tree_in_way(x,y,z)
 local tt=dfhack.maps.getTileType(x,y,z)
 if not tt then return false end
 local sh=df.tiletype_shape[df.tiletype.attrs[tt].shape]
 local mat=df.tiletype_material[df.tiletype.attrs[tt].material]
 if not (TREE_SHAPES[sh] or mat=='TREE' or mat=='ROOT') then return false end
 if p.act and not enemies_out then
  local pl=dfhack.maps.getPlantAtTile(xyz2pos(x,y,z))
  if pl and not dfhack.designations.isPlantMarked(pl) then pcall(dfhack.designations.markPlant,pl) end
 end
 return true
end
local function wall_at(x,y,z)
 local sh=shape(x,y,z)
 local b=dfhack.buildings.findAtTile(x,y,z)
 if sh=='WALL' then out.walls=out.walls+1 return end
 if not b and tree_in_way(x,y,z) then out.trees=out.trees+1 return end
 if b then
  if b:getType()==df.building_type.Construction then out.waiting=out.waiting+1
  else table.insert(out.blocked,{x=x,y=y,z=z,what=df.building_type[b:getType()]}) end
  return
 end
 -- Shrubs, saplings and boulders: the game lets a construction be planned over them (checked in play 2026-12-17;
 -- the builder clears the plant or stone as the wall goes up).
 if sh=='FLOOR' or sh=='PEBBLES' or sh=='SHRUB' or sh=='SAPLING' or sh=='BOULDER' then
  if sh=='SHRUB' then out.shrubs=out.shrubs+1 elseif sh=='SAPLING' then out.saplings=out.saplings+1 end
  if p.act and plan(df.building_type.Construction,x,y,z,{subtype=df.construction_type.Wall}) then out.planned=out.planned+1 end
 elseif sh=='TREE' or sh=='TRUNK_BRANCH' then
  out.trees=out.trees+1
  local f=dfhack.maps.getTileFlags(x,y,z)
  if p.act and f.dig==df.tile_dig_designation.No then f.dig=df.tile_dig_designation.Default;dfhack.maps.getTileBlock(x,y,z).flags.designated=true end
 else table.insert(out.blocked,{x=x,y=y,z=z,what=sh}) end
end
for _,t in ipairs(line) do
 local x,y=t[1],t[2]
 local g=gate[x..','..y]
 if g=='bridge' or g=='door' then
  -- the gates are placed below
 elseif shape(x,y,R.z)=='EMPTY' then
  -- The ground falls away here: a wall below, then one on top of it.
  -- Down to the ground (at most three levels), then a wall on every level up to the courtyard's.
  local g=R.z-1
  while g>R.z-3 and shape(x,y,g)=='EMPTY' do g=g-1 end
  if shape(x,y,g)=='EMPTY' then out.cliffs=(out.cliffs or 0)+1   -- a drop of more than three levels shuts itself
  else for z=g,R.z do if shape(x,y,z)~='WALL' then wall_at(x,y,z) break end end end
 else wall_at(x,y,R.z) end
end
-- The wagon gate: one 1x3 drawbridge, raising to the west (outwards), with no lever it stays lowered.
local bx,by=wtiles[1][1],wtiles[1][2]
local b=dfhack.buildings.findAtTile(bx,by,R.z)
if b and b:getType()==df.building_type.Bridge then out.bridge=(b:getBuildStage()==b:getMaxBuildStage()) and 'built' or 'planned'
elseif not b and p.act then
 local D=df.building_bridgest.T_direction
 local dir=W.horizontal and (W.y==R.y1 and D.Up or D.Down) or (W.x==R.x1 and D.Left or D.Right)   -- it rises outwards
 local nb=plan(df.building_type.Bridge,bx,by,R.z,{width=W.horizontal and #wtiles or 1,height=W.horizontal and 1 or #wtiles,fields={direction=dir}})
 out.bridge=nb and 'placed' or 'refused'
end
if door then
 local d=dfhack.buildings.findAtTile(door.x,door.y,R.z)
 if d and d:getType()==df.building_type.Door then out.door='there'
 elseif not d and p.act then out.door=plan(df.building_type.Door,door.x,door.y,R.z) and 'placed' or 'refused' end
 out.door_at=door
end
-- The lever (0.100.181): in the fort just under the gate, beside the main stair, linked to the drawbridge. A dwarf
-- pulls it as a job (never switched by hand): p.raise=true raises the bridge (shut), false lowers it (open).
local function free_mech(near)
 for _,i in ipairs(df.global.world.items.other.TRAPPARTS) do
  local f=i.flags
  if not (f.in_job or f.in_building or f.forbid or f.trader or f.dump or f.owned or f.removed or f.construction) then return i end
 end
end
local bridge=dfhack.buildings.findAtTile(bx,by,R.z)
if bridge and bridge:getType()~=df.building_type.Bridge then bridge=nil end
if p.lever then
 local L=p.lever
 local lever=dfhack.buildings.findAtTile(L.x,L.y,L.z)
 if lever and not (lever:getType()==df.building_type.Trap and lever:getSubtype()==df.trap_type.Lever) then
  out.lever='tile taken';lever=nil
 elseif not lever and p.act then
  local m=free_mech()
  local ok,nb=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Trap,subtype=df.trap_type.Lever,pos=xyz2pos(L.x,L.y,L.z),items=m and {m} or nil})
  if ok and nb and not m then pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end) end
  out.lever=(ok and nb) and 'placed' or 'refused'
 end
 if lever then
  local built=lever:getBuildStage()==lever:getMaxBuildStage()
  local linked=#lever.linked_mechanisms>0
  local linking,pulling=false,false
  for _,j in ipairs(lever.jobs) do
   if j.job_type==df.job_type.LinkBuildingToTrigger then linking=true end
   if j.job_type==df.job_type.PullLever then pulling=true end
  end
  out.lever=not built and 'building' or (linked and 'linked' or (linking and 'linking' or 'unlinked'))
  local bridge_built=bridge and bridge:getBuildStage()==bridge:getMaxBuildStage()
  if built and bridge_built and not linked and not linking and p.act then
   local m1,m2
   for _,i in ipairs(df.global.world.items.other.TRAPPARTS) do
    local f=i.flags
    if not (f.in_job or f.in_building or f.forbid or f.trader or f.dump or f.owned or f.removed or f.construction) then
     if not m1 then m1=i elseif not m2 then m2=i end end
   end
   if m1 and m2 then
    local job=df.job:new()
    job.job_type=df.job_type.LinkBuildingToTrigger
    job.pos:assign(xyz2pos(L.x,L.y,L.z))
    local tr=df.general_ref_building_triggertargetst:new();tr.building_id=bridge.id;job.general_refs:insert('#',tr)
    local h=df.general_ref_building_holderst:new();h.building_id=lever.id;job.general_refs:insert('#',h)
    lever.jobs:insert('#',job)
    dfhack.job.linkIntoWorld(job,true)
    dfhack.job.attachJobItem(job,m1,df.job_role_type.LinkToTarget,-1,-1)
    dfhack.job.attachJobItem(job,m2,df.job_role_type.LinkToTrigger,-1,-1)
    out.link_job=true
   else out.lever_short='mechanisms' end
  end
  if linked and bridge_built then
   out.raised=bridge.gate_flags.raised
   -- Never raised under a citizen or a tame animal on it (a rising bridge flings what stands on it).
   local onit=false
   for _,u in ipairs(df.global.world.units.active) do
    if u.pos.z==R.z and u.pos.x>=bridge.x1 and u.pos.x<=bridge.x2 and u.pos.y>=bridge.y1 and u.pos.y<=bridge.y2
      and dfhack.units.isAlive(u) and (dfhack.units.isCitizen(u) or dfhack.units.isTame(u) or dfhack.units.isMerchant(u)) then onit=true end
   end
   out.someone_on_bridge=onit or nil
   if p.raise~=nil and p.raise~=bridge.gate_flags.raised and not pulling and p.act and not (p.raise and onit) then
    local job=df.job:new()
    job.job_type=df.job_type.PullLever
    job.pos:assign(xyz2pos(L.x,L.y,L.z))
    local h=df.general_ref_building_holderst:new();h.building_id=lever.id;job.general_refs:insert('#',h)
    lever.jobs:insert('#',job)
    dfhack.job.linkIntoWorld(job,true)
    out.pull=p.raise and 'raise' or 'lower'
   end
  end
 end
 rawset(_G,'claude_bridge_lever',{x=L.x,y=L.y,z=L.z,bx=bx,by=by,bz=R.z})
end
out.rect,out.wagon,out.foot,out.lever_at=p.rect,p.wagon,p.foot,p.lever
print('GATEHOUSE_RESULT:'..json.encode(out))
