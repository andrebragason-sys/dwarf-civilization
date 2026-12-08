-- Justice (0.100.2; the owner, 2026-12-08: "make sure the dungeon is always on its own
-- floor ... build your plan to fix the justice system ... appoint a hammerer when we hit
-- a metric that makes sense, and that job becomes available").
-- `p`: save, site, mode:
--   'survey'  p.cx, p.cy, p.zs (levels to try, in order), p.r: the first level with no
--             open ground within r of the stair (a floor for the jail alone) whose level
--             below has the stair at its centre.
--   'state'   the record: open cases by kind, sentences waiting, prisoners held, the
--             restraints and dungeon zones, the officers and whether they can serve, and
--             whether the hammerer's office exists and is free. With p.retire_z: dungeon
--             zones on any other level (the old jail) and their chains are taken down, so
--             the jail stands on its own floor alone (only while nobody is held there).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={mode=p.mode}
local function shape(x,y,z)
 local tt=dfhack.maps.getTileType(x,y,z)
 return tt and df.tiletype_shape[df.tiletype.attrs[tt].shape]
end

if p.mode=='survey' then
 out.levels={}
 for _,z in ipairs(p.zs or {}) do
  local open=0
  for x=p.cx-p.r,p.cx+p.r do for y=p.cy-p.r,p.cy+p.r do
   local f=dfhack.maps.getTileFlags(x,y,z)
   local sh=shape(x,y,z)
   if f and not f.hidden and sh and sh~='WALL' then open=open+1 end
   if f and f.outside then open=open+1 end
  end end
  local below=shape(p.cx,p.cy,z-1) or '?'
  local row={z=z,open=open,below=below}
  table.insert(out.levels,row)
  if open==0 and below:find('STAIR') and not out.z then out.z=z end
 end
 print('JUSTICE_RESULT:'..json.encode(out))
 return
end

local site=df.global.plotinfo.site_id
-- The way up to the jail's floor (0.100.4): a constructed up-stair on open floor below it.
if p.stair and p.act then
 local q=p.stair
 local sh=shape(q.x,q.y,q.z)
 local b=dfhack.buildings.findAtTile(q.x,q.y,q.z)
 if sh and sh:find('STAIR') then out.stair='built'
 elseif b then out.stair='waiting'
 elseif sh=='FLOOR' then
  local ok,nb=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Construction,
   subtype=df.construction_type.UpStair,pos={x=q.x,y=q.y,z=q.z}})
  if ok and nb then
   pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end)
   out.stair='planned'
  else out.stair='refused' end
 else out.stair='not floor: '..tostring(sh) end
end
-- The first plan's stair mark at the jail's level, above the central stair, is withdrawn.
if p.clear and p.act then
 local f=dfhack.maps.getTileFlags(p.clear.x,p.clear.y,p.clear.z)
 if f and f.dig~=df.tile_dig_designation.No then f.dig=df.tile_dig_designation.No;out.cleared=true end
end
-- The record of crimes.
out.cases={};out.open=0;out.sentenced=0;out.murders=0
for _,c in ipairs(df.global.world.crimes.all) do
 if c.site==site then
  local kind=(df.crime_type and df.crime_type[c.mode]) or ('crime'..c.mode)
  if c.flags.sentenced then out.sentenced=out.sentenced+1
  elseif c.flags.needs_trial then
   out.open=out.open+1
   out.cases[kind]=(out.cases[kind] or 0)+1
   if kind=='Murder' and c.flags.discovered then out.murders=out.murders+1 end
  end
 end
end
-- Sentences waiting and being served.
out.punishments=0;out.waiting=0;out.in_prison=0
for _,pu in ipairs(df.global.plotinfo.punishments) do
 out.punishments=out.punishments+1
 if pu.prison_counter>0 and pu.chain<0 then out.waiting=out.waiting+1 end
 if pu.chain>=0 then out.in_prison=out.in_prison+1 end
end
-- Restraints and dungeons.
out.chains=0;out.cages=0;out.dungeons={}
for _,b in ipairs(df.global.world.buildings.all) do
 local t=df.building_type[b:getType()]
 if t=='Chain' then out.chains=out.chains+1 elseif t=='Cage' then out.cages=out.cages+1 end
end
local function held_in(z)
 for _,u in ipairs(df.global.world.units.active) do
  if u.flags1.chained and u.pos.z==z.z and u.pos.x>=z.x1 and u.pos.x<=z.x2 and u.pos.y>=z.y1 and u.pos.y<=z.y2 then return true end
 end
 return false
end
out.retired=0
for i=#df.global.world.buildings.other.ACTIVITY_ZONE-1,0,-1 do
 local z=df.global.world.buildings.other.ACTIVITY_ZONE[i]
 if df.civzone_type[z.type]=='Dungeon' then
  if p.retire_z and z.z~=p.retire_z and not held_in(z) and p.act then
   -- The old jail: its chains taken down (the chain goes back to the stores) and its zone removed.
   for j=#z.contained_buildings-1,0,-1 do
    local b=z.contained_buildings[j]
    if df.building_type[b:getType()]=='Chain' then pcall(dfhack.buildings.deconstruct,b) end
   end
   if pcall(dfhack.buildings.deconstruct,z) then out.retired=out.retired+1 end
  else
   table.insert(out.dungeons,{z=z.z,x=z.x1,y=z.y1,restraints=#z.contained_buildings})
  end
 end
end
-- The officers of justice.
local function fit(u)
 local care=false
 pcall(function() for k,v in pairs(u.health.flags) do if v and tostring(k):find('^rq_') then care=true end end end)
 local j=u.job.current_job
 return not care and not (j and j.job_type==df.job_type.Rest)
end
out.officers={}
for _,role in ipairs({'SHERIFF','CAPTAIN_OF_THE_GUARD','HAMMERER'}) do
 for _,u in ipairs(dfhack.units.getUnitsByNobleRole(role) or {}) do
  table.insert(out.officers,{role=role,name=dfhack.df2utf(dfhack.units.getReadableName(u)),fit=fit(u),wounds=#u.body.wounds})
 end
end
-- Whether the hammerer's office exists in the fort's government and stands empty.
out.hammerer_office=false;out.hammerer_free=false
pcall(function()
 local fe=df.global.plotinfo.main.fortress_entity
 local id
 for _,pos in ipairs(fe.positions.own) do if pos.code=='HAMMERER' then id=pos.id;out.hammerer_office=true end end
 for _,a in ipairs(fe.positions.assignments) do if a.position_id==id and a.histfig<0 then out.hammerer_free=true end end
end)
print('JUSTICE_RESULT:'..json.encode(out))
