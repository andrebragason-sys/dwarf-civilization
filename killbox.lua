-- The killbox lane (0.100.188; defence plan step 4, approved by the owner 2026-12-16 22:25: "both" kinds of trap).
-- `p`: save, site, act, lane {x, y1, y2, z} (the lane runs south from the courtyard's foot door at (x, y1-1)),
-- tower {x1,y1,x2,y2} (inside), shut {x,y} (a second door in the courtyard wall that opens onto nothing: walled).
-- Built walls both sides of a 1-wide lane; cage traps down it (they take prisoners alive for the Moot); weapon traps
-- after them once trap parts are to hand (iron); a tower beside the lane, entered from the courtyard, its lane wall of
-- fortifications for marksdwarves. Each run finishes what it can; a wall waits for its builder.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local L=p.lane local z=L.z
local out={walls=0,planned=0,cages=0,weapon_traps=0,forts=0,tower_door=nil,shut=nil}
local function shape(x,y) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype_shape[df.tiletype.attrs[tt].shape] end
local function plan(spec)
 local ok,b=pcall(dfhack.buildings.constructBuilding,spec)
 if ok and b then pcall(function() require('plugins.buildingplan').addPlannedBuilding(b) end) return b end
end
local OPEN={FLOOR=true,PEBBLES=true,SHRUB=true,SAPLING=true,BOULDER=true}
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
local function wall(x,y,kind)
 local sh=shape(x,y) local b=dfhack.buildings.findAtTile(x,y,z)
 if sh=='FORTIFICATION' then out.forts=out.forts+1 return end
 if sh=='WALL' and kind==df.construction_type.Fortification and p.act and dfhack.constructions.findAtTile(xyz2pos(x,y,z)) then
  dfhack.constructions.designateRemove(xyz2pos(x,y,z));out.walls_to_forts=(out.walls_to_forts or 0)+1 return end  -- 0.100.189
 if sh=='WALL' then out.walls=out.walls+1 return end
 if b then return end
 if tree_in_way(x,y,z) then out.trees=(out.trees or 0)+1 return end
 if OPEN[sh] and p.act and plan({type=df.building_type.Construction,subtype=kind or df.construction_type.Wall,pos=xyz2pos(x,y,z)}) then
  out.planned=out.planned+1 end
end
-- The lane's walls, and the far end left open (the way in); the tower's ring.
local T=p.tower
local fort={}
if T then for y=T.y1+1,T.y2-1 do fort[(T.x2+1)..','..y]=true end end   -- the tower's wall on the lane: fortifications
for y=L.y1,L.y2 do
 for _,x in ipairs({L.x-1,L.x+1}) do
  if fort[x..','..y] then wall(x,y,df.construction_type.Fortification) else wall(x,y) end
 end
end
if T then
 for x=T.x1-1,T.x2+1 do for _,y in ipairs({T.y1-1,T.y2+1}) do if not (x==T.x2+1) then wall(x,y) end end end
 for y=T.y1,T.y2 do wall(T.x1-1,y) end
 -- its door: in the courtyard wall above the tower's first row
 local dx,dy=T.x1+1,T.y1-1
 local b=dfhack.buildings.findAtTile(dx,dy,z)
 if b and b:getType()==df.building_type.Door then out.tower_door='there'
 elseif p.act then
  if b and b:getType()==df.building_type.Construction then dfhack.buildings.deconstruct(b) end
  if shape(dx,dy)=='WALL' then
   local c=dfhack.constructions.findAtTile(xyz2pos(dx,dy,z))
   if c then dfhack.constructions.designateRemove(xyz2pos(dx,dy,z));out.tower_door='wall being taken down' end
  elseif not dfhack.buildings.findAtTile(dx,dy,z) then out.tower_door=plan({type=df.building_type.Door,pos=xyz2pos(dx,dy,z)}) and 'placed' or 'refused' end
 end
end
-- Traps down the lane: cages first from the courtyard end, weapon traps after them.
local n=0
for y=L.y1+1,L.y2-1 do
 n=n+1
 local b=dfhack.buildings.findAtTile(L.x,y,z)
 local cage=n<=(p.cages or 8)
 if b and b:getType()==df.building_type.Trap then if cage then out.cages=out.cages+1 else out.weapon_traps=out.weapon_traps+1 end
 elseif not b and OPEN[shape(L.x,y)] and p.act then
  if cage then
   if plan({type=df.building_type.Trap,subtype=df.trap_type.CageTrap,pos=xyz2pos(L.x,y,z)}) then out.cages=out.cages+1 end
  elseif p.weapons or #df.global.world.items.other.TRAPCOMP>0 then
   if plan({type=df.building_type.Trap,subtype=df.trap_type.WeaponTrap,pos=xyz2pos(L.x,y,z)}) then out.weapon_traps=out.weapon_traps+1 end
  end
 end
end
-- A second door that opens onto a drop: walled.
if p.shut then
 local b=dfhack.buildings.findAtTile(p.shut.x,p.shut.y,z)
 if b and b:getType()==df.building_type.Door and p.act then dfhack.buildings.deconstruct(b);out.shut='door taken up'
 elseif not b then wall(p.shut.x,p.shut.y);out.shut='walled' end
end
print('KILLBOX_RESULT:'..json.encode(out))
