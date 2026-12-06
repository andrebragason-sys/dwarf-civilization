-- An underground well over a shaft into the aquifer (or any water) below the fort.
-- `p` comes from Python: save, site, mode ('inspect' | 'dig' | 'build'), plan.
-- inspect: report the plan's state, or find a site when there is no plan.
-- dig: designate the channels for the next shaft level. build: place a planned
-- well over the shaft; buildingplan fetches a block or stone, bucket and chain/rope.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local function emit(t) print('WELL_RESULT:'..json.encode(t)) end
local citizens=dfhack.units.getCitizens(true,true)
if #citizens==0 then emit({status='no_citizens'}) return end
local anchor=citizens[1].pos
local function shape(q) local t=dfhack.maps.getTileType(q); return t and df.tiletype_shape[df.tiletype.attrs[t].shape] end
local function material(q) local t=dfhack.maps.getTileType(q); return t and df.tiletype_material[df.tiletype.attrs[t].material] end
local function flags(q) return dfhack.maps.getTileFlags(q) end
local function at(q,dz) return {x=q.x,y=q.y,z=q.z+(dz or 0)} end
local function wells()
 local found={}
 for _,b in ipairs(df.global.world.buildings.all) do
  if b:getType()==df.building_type.Well then
   table.insert(found,{id=b.id,x=b.centerx,y=b.centery,z=b.z,complete=b:getBuildStage()==b:getMaxBuildStage(),
    reachable=dfhack.maps.canWalkBetween(anchor,{x=b.centerx,y=b.centery,z=b.z})})
  end
 end
 return found
end
-- Water reachable down an open column from q: the first non-open tile below.
local function column(q)
 for dz=1,12 do
  local b=at(q,-dz);local f=flags(b)
  if not f then return {depth=dz,state='edge'} end
  if f.flow_size>0 then return {depth=dz,state='water',flow=f.flow_size,z=b.z} end
  local s=shape(b)
  if s~='EMPTY' and s~='RAMP_TOP' then return {depth=dz,state=s=='RAMP' and 'dry_ramp' or 'solid',z=b.z,aquifer=f.water_table} end
 end
 return {depth=12,state='deep'}
end

if p.mode=='inspect' and not p.plan then
 local existing=wells()
 -- Choose a reachable underground floor tile with a neighbour for the working
 -- channel, solid ground beneath both, and an aquifer or water a few levels down.
 local best
 -- The first citizen may be outdoors: look a few levels around them.
 for z=anchor.z-4,anchor.z+1 do for x=anchor.x-40,anchor.x+40 do for y=anchor.y-60,anchor.y+40 do
  local q={x=x,y=y,z=z}
  local f,o=flags(q)
  if f and f.subterranean and not f.hidden and o.building==0 and shape(q)=='FLOOR' and f.dig==df.tile_dig_designation.No
   and dfhack.maps.canWalkBetween(anchor,q) then
   for _,d in ipairs({{1,0},{0,1},{-1,0},{0,-1}}) do
    local n={x=x+d[1],y=y+d[2],z=q.z}
    local nf,no=flags(n)
    if nf and nf.subterranean and no.building==0 and shape(n)=='FLOOR' and nf.dig==df.tile_dig_designation.No then
     local depth
     for dz=1,6 do
      local b=at(q,-dz);local bf=flags(b)
      if not bf or bf.flow_size>0 then break end
      local m=material(b)
      if shape(b)~='WALL' or m=='MAGMA' or m=='FROZEN_LIQUID' then break end
      if bf.water_table then depth=dz;break end
     end
     if depth then
      local dist=math.abs(x-anchor.x)+math.abs(y-anchor.y)+4*math.abs(z-anchor.z)
      if not best or depth<best.depth or (depth==best.depth and dist<best.dist) then
       best={depth=depth,dist=dist,well={x=x,y=y,z=q.z},work={x=n.x,y=n.y,z=q.z}}
      end
     end
     break
    end
   end
  end
 end end end
 if not best then emit({status='no_site',wells=existing}) return end
 emit({status='site',plan={well=best.well,work=best.work,aquifer_depth=best.depth},wells=existing})
 return
end

local plan=p.plan
local w,k=plan.well,plan.work
-- The shaft: channels at the well tile and the work tile on each level down to
-- the level above the aquifer, and finally the well tile alone, which opens it.
local function next_channels()
 local list={}
 for dz=0,plan.aquifer_depth-1 do
  local level=w.z-dz
  local wq={x=w.x,y=w.y,z=level};local kq={x=k.x,y=k.y,z=level}
  local open=shape(at(wq,-1))=='RAMP' or flags(at(wq,-1)).flow_size>0 or shape(wq)=='EMPTY' or shape(wq)=='RAMP_TOP'
  local tiles={wq}
  if dz<plan.aquifer_depth-1 then table.insert(tiles,kq) end
  local todo={}
  for _,t in ipairs(tiles) do
   local s=shape(t)
   if s~='EMPTY' and s~='RAMP_TOP' then table.insert(todo,t) end
  end
  if #todo>0 then return todo,level end
 end
 return {},nil
end
local todo,level=next_channels()
local col=column(w)
local building
for _,b in ipairs(wells()) do if b.x==w.x and b.y==w.y and b.z==w.z then building=b end end
local state={well=w,work=k,level=level,remaining=#todo,column=col,building=building}
if building and building.complete then
 state.status=(col.state=='water') and 'working' or 'built_dry'
elseif building then
 state.status='planned'
 -- What the construction still waits for, as the game lists it.
 local b=df.building.find(building.id)
 local job=b and b.jobs[0]
 if job then
  state.needs={}
  for _,ji in ipairs(job.job_items) do
   table.insert(state.needs,{item=df.item_type[ji.item_type],quantity=ji.quantity})
  end
 end
elseif #todo==0 and col.state=='water' then
 state.status='ready_to_build'
elseif #todo==0 then
 state.status='waiting_for_water'
else
 local designated=0
 for _,t in ipairs(todo) do if flags(t).dig==df.tile_dig_designation.Channel then designated=designated+1 end end
 state.status=designated==#todo and 'digging' or 'needs_designation'
end
if p.mode=='dig' and state.status=='needs_designation' then
 for _,t in ipairs(todo) do
  local f=flags(t)
  if f.dig==df.tile_dig_designation.No then f.dig=df.tile_dig_designation.Channel;dfhack.maps.getTileBlock(t).flags.designated=true end
 end
 state.status='digging';state.designated=#todo
elseif p.mode=='build' and state.status=='ready_to_build' then
 local bld,err=dfhack.buildings.constructBuilding{type=df.building_type.Well,pos=w}
 if not bld then emit({status='build_failed',reason=tostring(err),well=w}) return end
 require('plugins.buildingplan').addPlannedBuilding(bld)
 state.status='planned';state.building={id=bld.id,complete=false}
end
emit(state)
