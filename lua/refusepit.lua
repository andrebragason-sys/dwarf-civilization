-- The refuse pit (0.100.325; owner 2026-12-21 10:07: "we probably need some kind of pit to throw these things into (look
-- up what players might do and implement a solution, that keeps the fort tidy)"). As players build it: a garbage chute
-- with an atom smasher at its foot. A hole in a corridor wall beside the dump (the mouth, a garbage dump zone over it)
-- drops what the dwarves throw in one level down into a sealed cell; a one-tile raising drawbridge on the cell's floor,
-- kept raised, is lowered by a lever when the refuse lies under it: lowering crushes it out of the world. The cell is
-- reached only by a short tunnel with a locked door, the lever outside it.
-- 0.100.419: it had never swallowed a thing. Two faults: a raised bridge of one tile fills its own tile like a wall, so nothing can
-- fall there; and the game wants the dump zone on the floor beside the hole, where the dwarf stands and throws, not over the hole
-- (dwarffortresswiki.org/index.php/Dump). The bridge is now two tiles long, its raised wall standing in a second tile behind the
-- cell (the hinge), and the zone lies on the thrower's tile.
-- Tiles the dwarves cannot see are dug blind and never looked into: a site needs every tile it digs to be natural wall
-- (revealed) or hidden, and the floor under the cell to be the same.
-- `p`: save, site, act, step ('site' | 'dig' | 'chute' | 'build' | 'link' | 'raise' | 'zone' | 'lock' | 'crush' |
--      'status'), pit (the site record from 'site'), raise (for 'crush': true raises, false lowers).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={step=p.step}
local X,Y=df.global.world.map.x_count,df.global.world.map.y_count
local function attrs(x,y,z) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype.attrs[tt] end
local function shape(x,y,z) local a=attrs(x,y,z) return a and df.tiletype_shape[a.shape] or '?' end
local home
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
 if f and not f.outside then home=u.pos;break end
end
local group=home and dfhack.maps.getWalkableGroup(home) or 0
local function walk(x,y,z) return x>0 and y>0 and x<X-1 and y<Y-1 and dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==group and group~=0 end
local function solid(x,y,z)
 if x<2 or y<2 or x>=X-2 or y>=Y-2 then return false end
 local f=dfhack.maps.getTileFlags(x,y,z)
 if not f then return false end
 if f.hidden then return true end
 if f.water_table or f.flow_size>0 or f.outside then return false end
 local a=attrs(x,y,z)
 if not a or a.shape~=df.tiletype_shape.WALL or a.material==df.tiletype_material.CONSTRUCTION then return false end
 return not dfhack.buildings.findAtTile(x,y,z)
end
local DIRS={{1,0},{-1,0},{0,1},{0,-1}}

if p.step=='site' then
 -- Round every indoor garbage dump: a wall tile on its level beside a floor the dwarves walk (the mouth); beneath it
 -- a solid cell with solid ground under it and solid rock all round but for a straight tunnel (2 to 10 tiles) to
 -- walkable floor on the cell's level. The shortest tunnel wins.
 local best
 for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
  if b.type==df.civzone_type.Dump then
   local cx,cy,z0=math.floor((b.x1+b.x2)/2),math.floor((b.y1+b.y2)/2),b.z
   local f0=dfhack.maps.getTileFlags(cx,cy,z0)
   if f0 and not f0.outside then
    local z1=z0-1
    for dx=-12,12 do for dy=-12,12 do
     local x,y=cx+dx,cy+dy
     if solid(x,y,z0) and not dfhack.maps.getTileFlags(x,y,z0).hidden then
      local thrower
      for _,d in ipairs(DIRS) do if shape(x+d[1],y+d[2],z0)=='FLOOR' and walk(x+d[1],y+d[2],z0) then thrower={x+d[1],y+d[2]} break end end
      if thrower and solid(x,y,z1) and solid(x,y,z1-1) then
       for _,d in ipairs(DIRS) do
        -- the cell's other neighbours must be solid; the tunnel runs out along d
        local ok=true
        for u=-1,1 do for v=-1,1 do
         if (u~=0 or v~=0) and not (u==d[1] and v==d[2]) and not solid(x+u,y+v,z1) then ok=false end
        end end
        for v=-1,1 do if not solid(x-2*d[1]+v*d[2],y-2*d[2]+v*d[1],z1) then ok=false end end   -- behind the hinge
        if ok then
         local len
         for n=1,10 do
          local tx,ty=x+d[1]*n,y+d[2]*n
          if walk(tx,ty,z1) and shape(tx,ty,z1)=='FLOOR' then if n>=3 then len=n-1 end break end
          if not solid(tx,ty,z1) then break end
          -- the tunnel's sides stay closed for its first tile (the door)
          if n==1 and not (solid(tx+d[2],ty+d[1],z1) and solid(tx-d[2],ty-d[1],z1)) then break end
         end
         if len and (not best or len<best.len) then
          best={x=x,y=y,z0=z0,z1=z1,dx=d[1],dy=d[2],len=len,thrower=thrower,dump=b.id}
         end
        end
       end
      end
     end
    end end
   end
  end
 end
 out.pit=best
elseif p.pit then
 local P=p.pit
 local x,y,z0,z1=P.x,P.y,P.z0,P.z1
 local function tun(n) return x+P.dx*n,y+P.dy*n end
 local function dig(tx,ty,tz,kind)
  local f=dfhack.maps.getTileFlags(tx,ty,tz)
  if f and f.dig==df.tile_dig_designation.No and (kind or shape(tx,ty,tz)=='WALL') then
   f.dig=kind or df.tile_dig_designation.Default
   dfhack.maps.getTileBlock(tx,ty,tz).flags.designated=true
   return 1
  end
  return 0
 end
 local hx,hy=x-P.dx,y-P.dy   -- the hinge
 local cell_dug=shape(x,y,z1)=='FLOOR' and shape(hx,hy,z1)=='FLOOR'
 local tunnel_dug=true
 for n=1,P.len do local tx,ty=tun(n) if shape(tx,ty,z1)~='FLOOR' then tunnel_dug=false end end
 local mouth_open=shape(x,y,z0)=='EMPTY' or shape(x,y,z0)=='RAMP_TOP'
 out.cell_dug,out.tunnel_dug,out.mouth_open=cell_dug,tunnel_dug,mouth_open
 local bridge=dfhack.buildings.findAtTile(x,y,z1)
 if bridge and bridge:getType()~=df.building_type.Bridge then bridge=nil end
 local D=df.building_bridgest.T_direction
 -- it rises away from the tunnel, against the rock
 local dir=P.dx==1 and D.Left or P.dx==-1 and D.Right or P.dy==1 and D.Up or D.Down
 -- 0.100.421: one that rises along its side stands as a wall in both its tiles (the direction had been asked for in the wrong
 -- place and the game took 'Left'): 204 boulders lay in the air over the hole.
 if bridge and ((bridge.x1==bridge.x2 and bridge.y1==bridge.y2) or bridge.direction~=dir) then   -- taken down first
  out.old_bridge=true
  if p.act and p.step=='dig' and #bridge.jobs==0 then dfhack.buildings.deconstruct(bridge) end
  bridge=nil
 end
 local dx1,dy1=tun(1)
 local door=dfhack.buildings.findAtTile(dx1,dy1,z1)
 if door and door:getType()~=df.building_type.Door then door=nil end
 local lx,ly=tun(2)
 local lever=dfhack.buildings.findAtTile(lx,ly,z1)
 if lever and not (lever:getType()==df.building_type.Trap and lever:getSubtype()==df.trap_type.Lever) then lever=nil end
 local function built(b) return b and b:getBuildStage()==b:getMaxBuildStage() end
 out.bridge=bridge and (built(bridge) and 'built' or 'planned') or nil
 out.door=door and (built(door) and 'built' or 'planned') or nil
 out.lever=lever and (built(lever) and 'built' or 'planned') or nil
 out.linked=false
 if lever and bridge then for _,m in ipairs(lever.linked_mechanisms) do
  local r=dfhack.items.getGeneralRef(m,df.general_ref_type.BUILDING_HOLDER) if r and r.building_id==bridge.id then out.linked=true end end end
 -- 0.100.425: `x and false or nil` is nil: a bridge lowered on the refuse was never seen to be down, and never raised again.
 if bridge and built(bridge) then out.raised=bridge.gate_flags.raised end
 out.locked=door and door.door_flags.forbidden or false
 local zone
 for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
  if b.type==df.civzone_type.Dump and b.z==z0 and b.x1==b.x2 and b.y1==b.y2 then
   if b.x1==P.thrower[1] and b.y1==P.thrower[2] then zone=b
   elseif b.x1==x and b.y1==y and p.act and (p.step=='dig' or p.step=='zone') then dfhack.buildings.deconstruct(b) out.old_zone=true end
  end
 end
 out.zone=zone and zone.id or nil
 if zone and p.act then zone.spec_sub_flag.active=(p.turn~='stone' and built(bridge) and (p.step=='zone' or p.step=='lock' or p.step=='status' or p.step=='crush')) and true or false end
 -- What lies in the cell (it lands on the floor beneath the raised bridge), and who is in there.
 local items,units=0,0
 -- Only the cell's own map block is read (the whole item list took 19 s at Brassvessels).
 local blk=dfhack.maps.getTileBlock(x,y,z1)
 for _,id in ipairs(blk and blk.items or {}) do
  local i=df.item.find(id)
  if i and i.pos.x==x and i.pos.y==y and i.pos.z==z1 and i.flags.on_ground then items=items+1
   -- Stone, wood and bars are no refuse (the owner, 2026-12-22 22:29): let go, and fetched out while the door stands open.
   local t=i:getType()
   if t==df.item_type.BOULDER or t==df.item_type.WOOD or t==df.item_type.BAR or t==df.item_type.BLOCKS then
    out.useful=(out.useful or 0)+1 if p.save~=false and not i.flags.in_job then i.flags.forbid=false end end
  end
 end
 for _,u in ipairs(df.global.world.units.active) do
  if dfhack.units.isAlive(u) and u.pos.z==z1 and math.abs(u.pos.x-x)+math.abs(u.pos.y-y)<=1 then units=units+1 end
 end
 out.items,out.units=items,units
 if out.useful and door then door.door_flags.forbidden=false out.locked=false end
 local function plan(t,bx,by,bz,extra)
  local spec={type=t,pos=xyz2pos(bx,by,bz)}
  for k,v in pairs(extra or {}) do spec[k]=v end
  local ok,nb=pcall(dfhack.buildings.constructBuilding,spec)
  if ok and nb then pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end) return nb end
 end
 if p.step=='dig' and p.act then
  if door then door.door_flags.forbidden=false end
  out.designated=dig(x,y,z1)+((shape(hx,hy,z1)=='WALL' and not out.old_bridge) and dig(hx,hy,z1) or 0)
  for n=1,P.len do local tx,ty=tun(n) out.designated=out.designated+dig(tx,ty,z1) end
 elseif p.step=='chute' and p.act and cell_dug and tunnel_dug and not mouth_open then
  -- A wall cannot be channelled ('Inappropriate dig square', 0.100.329): it is dug out first, then the floor channelled.
  if shape(x,y,z0)=='WALL' then out.designated=dig(x,y,z0)
  elseif shape(x,y,z0)=='FLOOR' then out.designated=dig(x,y,z0,df.tile_dig_designation.Channel) end
 elseif p.step=='build' and p.act and cell_dug and tunnel_dug and mouth_open then
  if not bridge then out.bridge=plan(df.building_type.Bridge,math.min(x,hx),math.min(y,hy),z1,{width=1+math.abs(P.dx),height=1+math.abs(P.dy),direction=dir}) and 'placed' or 'refused' end
  if not door then out.door=plan(df.building_type.Door,dx1,dy1,z1) and 'placed' or 'refused' end
  if not lever then out.lever=plan(df.building_type.Trap,lx,ly,z1,{subtype=df.trap_type.Lever}) and 'placed' or 'refused' end
 elseif (p.step=='link' or p.step=='raise' or p.step=='crush') and p.act and built(bridge) and built(lever) then
  local busy=false
  for _,j in ipairs(lever.jobs) do if j.job_type==df.job_type.LinkBuildingToTrigger or j.job_type==df.job_type.PullLever then busy=true end end
  if p.step=='link' and not out.linked and not busy then
   local m1,m2
   for _,i in ipairs(df.global.world.items.other.TRAPPARTS) do
    local f=i.flags
    if not (f.in_job or f.in_building or f.forbid or f.trader or f.dump or f.owned or f.removed or f.construction) then
     if not m1 then m1=i elseif not m2 then m2=i end end
   end
   if m1 and m2 then
    local job=df.job:new()
    job.job_type=df.job_type.LinkBuildingToTrigger
    job.pos:assign(xyz2pos(lx,ly,z1))
    local tr=df.general_ref_building_triggertargetst:new();tr.building_id=bridge.id;job.general_refs:insert('#',tr)
    local h=df.general_ref_building_holderst:new();h.building_id=lever.id;job.general_refs:insert('#',h)
    lever.jobs:insert('#',job)
    dfhack.job.linkIntoWorld(job,true)
    dfhack.job.attachJobItem(job,m1,df.job_role_type.LinkToTarget,-1,-1)
    dfhack.job.attachJobItem(job,m2,df.job_role_type.LinkToTrigger,-1,-1)
    out.link_job=true
   else out.short='mechanisms' end
  elseif out.linked and not busy then
   local want=(p.step=='raise') or (p.step=='crush' and p.raise)
   -- Never lowered on anyone: nobody may stand in the cell or its doorway.
   if want~=bridge.gate_flags.raised and (want or units==0) then
    local job=df.job:new()
    job.job_type=df.job_type.PullLever
    job.pos:assign(xyz2pos(lx,ly,z1))
    local h=df.general_ref_building_holderst:new();h.building_id=lever.id;job.general_refs:insert('#',h)
    lever.jobs:insert('#',job)
    dfhack.job.linkIntoWorld(job,true)
    out.pull=want and 'raise' or 'lower'
   end
  end
 elseif p.step=='zone' and p.act and not zone and mouth_open then
  local ok=pcall(reqscript('quickfort').apply_blueprint,{mode='zone',data='d(1x1)',pos=xyz2pos(P.thrower[1],P.thrower[2],z0)})
  out.zone_made=ok
 elseif p.step=='lock' and p.act and built(door) and not out.useful then
  door.door_flags.forbidden=true
  out.locked=true
 end
end
print('REFUSEPIT_RESULT:'..json.encode(out))
