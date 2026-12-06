-- A winter-proof underground well, by one of two approaches.
-- `p` comes from Python: save, site, mode ('survey' | 'advance'), plan.
--
-- tunnel:  stairs down beside the fort and a corridor sideways until it stands
--          over the top of an aquifer; channelling that last tile opens the
--          aquifer below, and the well goes over the hole.
-- cistern: stairs one level down to a small underground room: a walkway and a
--          two-by-three pit. A pond zone makes dwarves carry river water into
--          the pit with buckets; the well goes over the pit. Underground water
--          does not freeze.
--
-- survey:  report both possible plans (or why not) and any existing well.
-- advance: designate the next stage of a plan, place the pond zone or the
--          well when ready, and report its status.
-- Scans are bounded: a long Lua call freezes the game for everyone.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local started=os.clock()
local function emit(t) t.seconds=os.clock()-started;print('WELL_RESULT:'..json.encode(t)) end
local citizens=dfhack.units.getCitizens(true,true)
if #citizens==0 and not p.anchor then emit({status='no_citizens'}) return end
local anchor=p.anchor or citizens[1].pos
local mx,my,mz=dfhack.maps.getTileSize()
local function inside(q) return q.x>=1 and q.y>=1 and q.z>=1 and q.x<mx-1 and q.y<my-1 and q.z<mz-1 end
local function attrs(q) local t=dfhack.maps.getTileType(q); return t and df.tiletype.attrs[t] end
local function shape(q) local a=attrs(q); return a and df.tiletype_shape[a.shape] end
local function material(q) local a=attrs(q); return a and df.tiletype_material[a.material] end
local function flags(q) return dfhack.maps.getTileFlags(q) end
local function at(q,dx,dy,dz) return {x=q.x+(dx or 0),y=q.y+(dy or 0),z=q.z+(dz or 0)} end
local DIGGABLE={STONE=true,SOIL=true,MINERAL=true,LAVA_STONE=true}
local OPEN={FLOOR=true,STAIR_UP=true,STAIR_DOWN=true,STAIR_UPDOWN=true,RAMP=true}
-- A tile we can dig through without letting water in.
local function dry(q)
 local f=flags(q)
 return f and not f.water_table and f.flow_size==0
end
local function no_wet_neighbours(q)
 for dx=-1,1 do for dy=-1,1 do
  local n=at(q,dx,dy,0);local f=flags(n)
  if f and (f.water_table or f.flow_size>0) and not (dx==0 and dy==0) then return false end
 end end
 return true
end
local function solid(q)
 return inside(q) and dry(q) and shape(q)=='WALL' and DIGGABLE[material(q)] and no_wet_neighbours(q)
end
local function passable(q)  -- already dug and dry, or diggable and dry
 if not inside(q) then return false end
 local s=shape(q)
 if OPEN[s] and dry(q) and no_wet_neighbours(q) then return true end
 return solid(q)
end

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

-- Water reachable down an open column from q.
local function column(q)
 for dz=1,6 do
  local b=at(q,0,0,-dz);local f=flags(b)
  if not f then return {depth=dz,state='edge'} end
  if f.flow_size>0 then return {depth=dz,state='water',flow=f.flow_size} end
  local s=shape(b)
  if s~='EMPTY' and s~='RAMP_TOP' then return {depth=dz,state='dry'} end
 end
 return {depth=6,state='deep'}
end

if p.mode=='survey' then
 local existing=wells()
 -- Starting points: reachable floor near the fort, on its level or just above/below.
 local starts={}
 for z=anchor.z-2,anchor.z+1 do for x=anchor.x-20,anchor.x+20 do for y=anchor.y-20,anchor.y+20 do
  local q={x=x,y=y,z=z}
  if inside(q) then
   local f,o=flags(q)
   if f and o.building==0 and shape(q)=='FLOOR' and f.flow_size==0 and f.dig==df.tile_dig_designation.No
    and dfhack.maps.canWalkBetween(anchor,q) then table.insert(starts,q) end
  end
 end end end
 local function stairs(s,zt,list)
  -- Stairs from s down to level zt (s itself is floor). False if blocked.
  if s.z==zt then return true end
  table.insert(list,{x=s.x,y=s.y,z=s.z,dig='DownStair'})
  for z=s.z-1,zt,-1 do
   local q={x=s.x,y=s.y,z=z}
   if not solid(q) then return false end
   table.insert(list,{x=q.x,y=q.y,z=z,dig=(z==zt) and 'UpStair' or 'UpDownStair'})
  end
  return true
 end

 -- Tunnel: the tops of aquifers within reach (aquifer blocks only, so this is cheap).
 local tops={}
 for _,b in ipairs(df.global.world.map.map_blocks) do
  local bp=b.map_pos
  if b.flags.has_aquifer and bp.z<anchor.z and bp.z>=anchor.z-20
   and math.abs(bp.x+8-anchor.x)<=56 and math.abs(bp.y+8-anchor.y)<=56 then
   for i=0,15 do for j=0,15 do
    if b.designation[i][j].water_table then
     local above={x=bp.x+i,y=bp.y+j,z=bp.z+1}
     local fa=flags(above)
     if fa and not fa.water_table and solid(above) then
      table.insert(tops,{x=above.x,y=above.y,z=above.z,
       cost=math.abs(above.x-anchor.x)+math.abs(above.y-anchor.y)+2*(anchor.z-above.z)})
     end
    end
   end end
  end
  if os.clock()-started>2 then break end
 end
 table.sort(tops,function(a,b) return a.cost<b.cost end)
 local tunnel,tunnel_reason=nil,(#tops==0) and 'no aquifer within 20 levels below and 56 tiles of the fort' or nil
 for n=1,math.min(#tops,25) do
  local t=tops[n]
  -- The nearest few starting points above this aquifer top.
  local near={}
  for _,s in ipairs(starts) do
   if s.z>=t.z and not (s.x==t.x and s.y==t.y) then
    table.insert(near,{s=s,d=math.abs(s.x-t.x)+math.abs(s.y-t.y)})
   end
  end
  table.sort(near,function(a,b) return a.d<b.d end)
  for k=1,math.min(#near,4) do
   local s=near[k].s
   local list={}
   if stairs(s,t.z,list) then
    -- Corridor at the aquifer-top level: along x, then along y, to the target.
    local ok=true;local q={x=s.x,y=s.y,z=t.z};local prev=q;local corridor={}
    while ok and (q.x~=t.x or q.y~=t.y) do
     prev=q
     if q.x~=t.x then q=at(q,(t.x>q.x) and 1 or -1,0,0) else q=at(q,0,(t.y>q.y) and 1 or -1,0) end
     -- Only this level's neighbours count: the aquifer is the level below.
     ok=passable(q)
     if ok and not OPEN[shape(q)] then table.insert(corridor,{x=q.x,y=q.y,z=q.z,dig='Default'}) end
     if #corridor>60 then ok=false end
    end
    if ok then
     for _,c in ipairs(corridor) do table.insert(list,c) end
     tunnel={kind='tunnel',start=s,well={x=t.x,y=t.y,z=t.z},work={x=prev.x,y=prev.y,z=prev.z},
      stages={list,{{x=t.x,y=t.y,z=t.z,dig='Channel'}}},
      levels_down=s.z-t.z,corridor_tiles=#corridor}
     break
    end
   end
  end
  if tunnel then break end
  if os.clock()-started>4 then tunnel_reason='search ran out of time';break end
 end
 if not tunnel and not tunnel_reason then tunnel_reason='every route to the aquifer crosses water, open space or unsuitable rock' end

 -- Cistern: one level below a start, a 3-wide room: walkway row, then a 2-deep pit.
 local cistern,cistern_reason=nil,nil
 local dirs={{1,0},{-1,0},{0,1},{0,-1}}
 table.sort(starts,function(a,b)
  return math.abs(a.x-anchor.x)+math.abs(a.y-anchor.y)<math.abs(b.x-anchor.x)+math.abs(b.y-anchor.y) end)
 for n=1,math.min(#starts,300) do
  local s=starts[n];local zr=s.z-1
  local down={x=s.x,y=s.y,z=zr}
  if solid(down) and not flags(down).outside then
   for _,d in ipairs(dirs) do
    -- Forward axis (fx,fy) and side axis (sx,sy).
    local fx,fy=d[1],d[2];local sx,sy=fy,fx
    local walk,pit,ok={}, {},true
    for row=1,3 do for side=-1,1 do
     local q={x=s.x+fx*row+sx*side,y=s.y+fy*row+sy*side,z=zr}
     if not solid(q) or flags(q).outside then ok=false end
     if row==1 then table.insert(walk,q) else
      table.insert(pit,q)
      if not solid(at(q,0,0,-1)) then ok=false end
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
  if os.clock()-started>6 then cistern_reason='search ran out of time';break end
 end
 if not cistern and not cistern_reason then cistern_reason='no dry, solid ground one level below the fort for a room and pit' end
 emit({status='surveyed',wells=existing,tunnel=tunnel,tunnel_reason=tunnel_reason,
  cistern=cistern,cistern_reason=cistern_reason,starts=#starts,aquifer_tops=#tops})
 return
end

-- advance --------------------------------------------------------------------
local plan=p.plan
local DIG={Default=df.tile_dig_designation.Default,DownStair=df.tile_dig_designation.DownStair,
 UpStair=df.tile_dig_designation.UpStair,UpDownStair=df.tile_dig_designation.UpDownStair,
 Channel=df.tile_dig_designation.Channel}
local DONE={Default=OPEN,DownStair={STAIR_DOWN=true,STAIR_UPDOWN=true},UpStair={STAIR_UP=true,STAIR_UPDOWN=true},
 UpDownStair={STAIR_UPDOWN=true},Channel={EMPTY=true,RAMP_TOP=true}}
local function done(t)
 local s=shape(t)
 return DONE[t.dig][s] or (t.dig~='Channel' and s=='EMPTY')
end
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
if stage then
 state.stage=stage;state.remaining=#remaining
 local designated,blocked=0,0
 for _,t in ipairs(remaining) do
  local f=flags(t)
  if f.dig==DIG[t.dig] then designated=designated+1
  elseif p.designate then
   if f.flow_size>0 or (t.dig~='Channel' and f.water_table) then blocked=blocked+1
   else f.dig=DIG[t.dig];dfhack.maps.getTileBlock(t).flags.designated=true;designated=designated+1 end
  end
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
 local job=b and b.jobs[0]
 if job then
  state.needs={}
  for _,ji in ipairs(job.job_items) do table.insert(state.needs,{item=df.item_type[ji.item_type],quantity=ji.quantity}) end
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
