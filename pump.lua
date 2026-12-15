-- A screw pump for a drowned stair foot (0.100.145; owner 2026-12-15 19:20: "use a screw pump, and read up on how to
-- use it properly"). `p`: save, site, x, y (the stair), top (its top level), act.
-- How a screw pump works (DF wiki, Screw pump / Pump): it is 1x2; the intake end is walkable and draws water from the
-- tile directly below it, so it stands over open space above the water; the output end is solid and pours the water
-- onto the next tile beyond it, on the pump's own level, never higher. Water cannot flow back through the pump. It
-- needs a block, an enormous corkscrew and a pipe section, and 10 power, or a dwarf working it by hand.
-- The plan, from the stair's foot F (the deepest stair tile, under water) and one dry side d, on the level above (U):
--   U+d     the intake: a sealing wall taken down and the floor channelled, which also digs the tile below on F's
--           level, beside the foot, into a ramp the water flows into (the sump);
--   U+2d    the output end, on dry floor;
--   U+3d..  the cistern the water is poured into, dug from dry rock, closed on every other side.
-- Fair play: only tiles the miners have uncovered are judged; hidden ground is dug blind.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local quickfort
local CISTERN=3
local out={status='none'}
local function flags(x,y,z) local f=dfhack.maps.getTileFlags(x,y,z) return f end
local function shape(x,y,z) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype_shape[df.tiletype.attrs[tt].shape] end
local function built(x,y,z) return dfhack.constructions.findAtTile(xyz2pos(x,y,z))~=nil end
local function water(x,y,z) local f=flags(x,y,z) if not f or f.hidden or f.liquid_type then return 0 end return f.flow_size end
local function known_wet(x,y,z) local f=flags(x,y,z) return f and not f.hidden and f.flow_size>0 end
local function stair(s) return s and s:find('STAIR')~=nil end
-- The foot: down the stair while it is a stair.
local foot
for z=p.top,p.top-40,-1 do
 local s=shape(p.x,p.y,z)
 if not stair(s) then break end
 foot=z
end
if not foot then out.status='no_stair';print('PUMP_RESULT:'..json.encode(out));return end
local U=foot+1
out.foot=foot;out.water=water(p.x,p.y,foot)
-- Pieces in the fort.
local pipes,screws=0,0
for _,it in ipairs(df.global.world.items.other.PIPE_SECTION) do if not (it.flags.forbid or it.flags.trader) then pipes=pipes+1 end end
for _,it in ipairs(df.global.world.items.other.TRAPCOMP) do
 local d=dfhack.items.getSubtypeDef(it:getType(),it:getSubtype())
 if d and d.id=='ITEM_TRAPCOMP_ENORMOUSCORKSCREW' and not (it.flags.forbid or it.flags.trader) then screws=screws+1 end
end
out.pipes=pipes;out.corkscrews=screws
-- A pump of ours already standing beside the stair.
local DIRS={{0,-1,'Msm',df.screw_pump_direction.FromSouth},{1,0,'Msh',df.screw_pump_direction.FromWest},
            {0,1,'Msu',df.screw_pump_direction.FromNorth},{-1,0,'Msk',df.screw_pump_direction.FromEast}}
local pump
for _,b in ipairs(df.global.world.buildings.other.SCREW_PUMP) do
 if b.z==U and math.abs(b.centerx-p.x)<=2 and math.abs(b.centery-p.y)<=2 then pump=b end
end
-- Drained: the foot and the sump hold no more than the last seventh a pump cannot lift.
local sump_water=0
for _,d in ipairs(DIRS) do sump_water=math.max(sump_water,water(p.x+d[1],p.y+d[2],foot)) end
if out.water<=1 and sump_water<=1 then
 out.status='dry'
 if pump and p.act and pump.pump_manually then pump.pump_manually=false;out.stopped=true end
 print('PUMP_RESULT:'..json.encode(out));return
end
-- Choose the dry side: on U, the intake, the output and the cistern, and every tile round them but the stair's,
-- with no water seen; on the foot's level, the sump's neighbours dry but for the foot.
local function side_ok(d)
 local dx,dy=d[1],d[2]
 local near={}
 for k=1,2+CISTERN do near[#near+1]={p.x+dx*k,p.y+dy*k,U} end
 for _,t in ipairs(near) do
  if known_wet(t[1],t[2],t[3]) and not (t[1]==p.x+dx and t[2]==p.y+dy) then return false end
  for ox=-1,1 do for oy=-1,1 do
   local x,y=t[1]+ox,t[2]+oy
   if not (x==p.x and y==p.y) and known_wet(x,y,U) then
    local own=false
    for _,s in ipairs(near) do if s[1]==x and s[2]==y then own=true end end
    if not own then return false end
   end
  end end
 end
 local sx,sy=p.x+dx,p.y+dy
 for ox=-1,1 do for oy=-1,1 do
  local x,y=sx+ox,sy+oy
  if not (x==p.x and y==p.y) and not (x==sx and y==sy) and known_wet(x,y,foot) then return false end
 end end
 return true
end
local side
if pump then
 for _,d in ipairs(DIRS) do if d[4]==pump.direction then side=d end end
elseif p.side then
 -- 0.100.147: the side chosen when the work began is kept. Brassvessels' new cistern seeped from the aquifer above it
 -- and the wet tiles made the next pass give up the side just as the corkscrew and pipe were ready.
 for _,d in ipairs(DIRS) do if d[1]==p.side.dx and d[2]==p.side.dy then side=d end end
else
 for _,d in ipairs(DIRS) do if side_ok(d) then side=d;break end end
 -- 0.100.147: work already begun shows itself: the intake channelled beside the stair.
 if not side then
  for _,d in ipairs(DIRS) do
   local s=shape(p.x+d[1],p.y+d[2],U)
   if (s=='RAMP_TOP' or s=='EMPTY') and not built(p.x+d[1],p.y+d[2],U) then side=d;break end
  end
 end
end
if not side then out.status='no_dry_side';print('PUMP_RESULT:'..json.encode(out));return end
local dx,dy=side[1],side[2]
local ix,iy=p.x+dx,p.y+dy
local ox_,oy_=p.x+2*dx,p.y+2*dy
out.side={dx=dx,dy=dy};out.intake={x=ix,y=iy,z=U}
-- A job already at a tile (0.100.146: the wall beside Brassvessels' stair was asked down twice, two jobs for one wall).
local utils=require('utils')
local function job_at(x,y,z,kind)
 for _,j in utils.listpairs(df.global.world.jobs.list) do
  if j.pos.x==x and j.pos.y==y and j.pos.z==z and (not kind or df.job_type[j.job_type]==kind) then return true end
 end
 return false
end
local function take_down(x,y,z)
 if p.act and not job_at(x,y,z,'RemoveConstruction') then pcall(dfhack.constructions.designateRemove,xyz2pos(x,y,z)) end
end
local function designate(x,y,z,kind)
 local f=flags(x,y,z)
 if not f or f.dig~=df.tile_dig_designation.No or job_at(x,y,z) then return false end
 if p.act then
  f.dig=df.tile_dig_designation[kind];dfhack.maps.getTileBlock(x,y,z).flags.designated=true
  pcall(function() require('plugins.dig').addTileDampDig(xyz2pos(x,y,z)) end)
 end
 return true
end
local todo={}
-- 1. The intake: a constructed wall taken down; natural rock dug; then the floor channelled.
local s_in=shape(ix,iy,U)
if s_in=='WALL' then
 if built(ix,iy,U) then
  take_down(ix,iy,U)
  todo[#todo+1]='intake_wall'
 else designate(ix,iy,U,'Default');todo[#todo+1]='intake_dig' end
elseif s_in=='FLOOR' and not pump then
 designate(ix,iy,U,'Channel');todo[#todo+1]='intake_channel'
end
-- 2. The output end, on dry floor.
local s_out=shape(ox_,oy_,U)
if s_out=='WALL' then
 if built(ox_,oy_,U) then take_down(ox_,oy_,U)
 else designate(ox_,oy_,U,'Default') end
 todo[#todo+1]='output'
end
-- 3. The cistern beyond it; then (0.100.147) its floor channelled and a chamber dug under it on the foot's level, three
-- tiles wide, which is no aquifer level: room for the water pumped and for what seeps in from the aquifer over the
-- cistern (a light aquifer's rough rock above a dug tile drips into it), so the pump never stops on a full cistern.
for k=3,2+CISTERN do
 local x,y=p.x+dx*k,p.y+dy*k
 local s=shape(x,y,U)
 if s=='WALL' and not built(x,y,U) then designate(x,y,U,'Default');todo[#todo+1]='cistern'
 elseif s=='FLOOR' then designate(x,y,U,'Channel');todo[#todo+1]='cistern_channel'
 else
  for w=-1,1 do
   local cx,cy=x+(dx==0 and w or 0),y+(dy==0 and w or 0)
   if shape(cx,cy,foot)=='WALL' and not built(cx,cy,foot) then designate(cx,cy,foot,'Default');todo[#todo+1]='chamber' end
  end
 end
end
out.todo=todo
-- 4. The pump, once its two tiles are ready: placed by quickfort, the parts brought by buildingplan.
local ready=(shape(ix,iy,U)=='EMPTY' or shape(ix,iy,U)=='RAMP_TOP') and shape(ox_,oy_,U)=='FLOOR'
if not pump and ready then
 if p.act then
  quickfort=quickfort or reqscript('quickfort')
  local w,h=1,2
  if dx~=0 then w,h=2,1 end
  local x0,y0=math.min(ix,ox_),math.min(iy,oy_)
  out.placed=pcall(quickfort.apply_blueprint,{mode='build',data=side[3]..'('..w..'x'..h..')',pos=xyz2pos(x0,y0,U)})
 end
 out.status='placing'
elseif pump then
 local done=pump:getBuildStage()>=pump:getMaxBuildStage()
 out.built=done
 if done then
  if p.act and not pump.pump_manually then pump.pump_manually=true;out.started=true end
  out.status='pumping'
 else out.status='building' end
else
 out.status='preparing'
end
print('PUMP_RESULT:'..json.encode(out))
