-- A traction bench in every hospital (0.100.215; owner 2026-12-17 "make those fixes", after an alert read
-- "Tekkud Ekuriden, Doctor cancels Place in traction: No available traction bench."). Brassvessels had two
-- hospitals, 24 beds and no traction bench, so every broken spine or limb that wanted traction waited for ever.
-- `p`: save, site, act. For each hospital whose zones hold no traction bench, one is planned (buildingplan waits
-- for the bench, made at the mechanic's from a table, a mechanism and a chain or rope: fortress_stocks) on a free
-- floor tile against a wall, away from doors and stairs, so the way through the ward stays open.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local out={hospitals=0,built=0,waiting=0,placed=0,items_free=0,no_room={}}
local function shape(x,y,z) local tt=dfhack.maps.getTileType(x,y,z) return tt and df.tiletype_shape[df.tiletype.attrs[tt].shape] end
local function zone_only(b) return not b or df.building_civzonest:is_instance(b) end
local function good(z,x,y)
 if not dfhack.buildings.containsTile(z,x,y) or shape(x,y,z.z)~='FLOOR' then return false end
 local f=dfhack.maps.getTileFlags(x,y,z.z)
 if not f or f.hidden or f.flow_size>0 or not zone_only(dfhack.buildings.findAtTile(x,y,z.z)) then return false end
 local walls=0
 for dx=-1,1 do for dy=-1,1 do if dx~=0 or dy~=0 then
  local s=shape(x+dx,y+dy,z.z)
  local b=dfhack.buildings.findAtTile(x+dx,y+dy,z.z)
  if b and not zone_only(b) and (b:getType()==df.building_type.Door or b:getType()==df.building_type.Hatch) then return false end
  if s and s:find('STAIR') then return false end
  if s=='WALL' and (dx==0 or dy==0) then walls=walls+1 end
 end end end
 return walls==1   -- Along a wall, not in a corner pocket or a 1-wide gap.
end
for _,i in ipairs(df.global.world.items.other.TRACTION_BENCH) do
 local fl=i.flags
 if not (fl.in_job or fl.forbid or fl.in_building or fl.trader or fl.removed or fl.garbage_collect) then out.items_free=out.items_free+1 end
end
for _,h in ipairs(df.global.plotinfo.main.fortress_site.buildings) do
 if df.abstract_building_type[h:getType()]=='HOSPITAL' then
  out.hospitals=out.hospitals+1
  local zones,has={},false
  for _,zid in ipairs(h.contents.building_ids) do
   local z=df.building.find(zid)
   if z and df.building_civzonest:is_instance(z) then
    table.insert(zones,z)
    for _,cb in ipairs(z.contained_buildings) do
     if cb:getType()==df.building_type.TractionBench then
      has=true
      if cb:getBuildStage()<cb:getMaxBuildStage() then out.waiting=out.waiting+1 else out.built=out.built+1 end
     end
    end
   end
  end
  if not has and p.act then
   local done=false
   for _,z in ipairs(zones) do
    for y=z.y1,z.y2 do for x=z.x1,z.x2 do
     if not done and good(z,x,y) then
      local ok,nb=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.TractionBench,pos=xyz2pos(x,y,z.z)})
      if ok and nb then
       pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end)
       done=true;out.placed=out.placed+1;out.waiting=out.waiting+1
      end
     end
    end end
   end
   if not done then table.insert(out.no_room,dfhack.df2utf(dfhack.translation.translateName(h.name,true))) end
  end
 end
end
print('TRACTION_RESULT:'..require('json').encode(out))
