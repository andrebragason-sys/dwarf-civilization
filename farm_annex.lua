-- One bounded soil annex beside the verified shallow shelter. Never channels.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end
local function emit(v) print('FARM_ANNEX_RESULT:'..require('json').encode(v)) end
local a=p.plan
local wagon
for _,b in ipairs(df.global.world.buildings.all) do if b:getType()==df.building_type.Wagon then wagon=b;break end end
if not wagon or a.z~=wagon.z or math.abs(a.x-wagon.centerx)>20 or math.abs(a.y-wagon.centery)>20 then error('Outside shallow starter area') end
local z=a.z-1
local x=p.side=='south' and a.x or p.side=='east' and a.x+5 or a.x-5
local y=p.side=='south' and a.y+13 or a.y+8
local doorx=p.side=='south' and a.x+1 or p.side=='east' and a.x+4 or a.x-2
local doory=p.side=='south' and a.y+12 or y+1
local inside={x=p.side=='south' and a.x+1 or p.side=='east' and a.x+3 or a.x-1,
 y=p.side=='south' and a.y+11 or y+1,z=z}
local tiles={};local own={}
local function key(q) return q.x..','..q.y..','..q.z end
local function add(tx,ty) local q={x=tx,y=ty,z=z};table.insert(tiles,q);own[key(q)]=true end
for dx=0,2 do for dy=0,2 do add(x+dx,y+dy) end end
add(doorx,doory)
local function tile(q)
 local b=dfhack.maps.getTileBlock(q);if not b then return end
 local f,o=dfhack.maps.getTileFlags(q);local t=df.tiletype.attrs[dfhack.maps.getTileType(q)]
 return {f=f,o=o,shape=f.hidden and 'WALL' or df.tiletype_shape[t.shape],mat=df.tiletype_material[t.material],hot=b.temperature_1[q.x%16][q.y%16]>=10100}
end
local inlet=tile(inside)
if not inlet or inlet.f.hidden or inlet.shape~='FLOOR' then emit({status='blocked',reason='Starter room not accessible'});return end
local reachable=false
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do if dfhack.maps.canWalkBetween(u.pos,inside) then reachable=true;break end end
if not reachable then emit({status='blocked',reason='No citizen route to annex entrance'});return end
local farm;local others=0
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==df.building_type.FarmPlot then
  if b.x1==x and b.x2==x+2 and b.y1==y and b.y2==y+2 and b.z==z then farm=b else others=others+1 end
 end
end
local complete,designated=0,0
for _,q in ipairs(tiles) do
 local t=tile(q)
 if not t or (t.f.flow_size>0 and not t.f.hidden) or (t.f.water_table and not t.f.hidden) or (t.hot and not t.f.hidden) or t.mat~='SOIL'
  or (t.shape~='WALL' and t.shape~='FLOOR') then emit({status='blocked',reason='Annex requires dry, cool soil'});return end
 local building=dfhack.buildings.findAtTile(q)
 if building and (not farm or building.id~=farm.id) then emit({status='blocked',reason='Annex footprint occupied'});return end
 if t.f.dig~=df.tile_dig_designation.No and t.f.dig~=df.tile_dig_designation.Default then emit({status='blocked',reason='Conflicting dig designation'});return end
 if t.shape=='FLOOR' and not t.f.hidden then complete=complete+1 end
 if t.f.dig==df.tile_dig_designation.Default then designated=designated+1 end
 -- Safety-only hidden metadata inspection, matching the starter excavation policy.
 for dx=-1,1 do for dy=-1,1 do for dz=-1,1 do
  local n={x=q.x+dx,y=q.y+dy,z=q.z+dz};local nt=tile(n)
  if not nt or (nt.f.flow_size>0 and not nt.f.hidden) or (nt.f.water_table and not nt.f.hidden) or (nt.hot and not nt.f.hidden) then emit({status='blocked',reason='Water, aquifer or heat near annex'});return end
  if dz==0 and not own[key(n)] then
   local inroom=n.x>=a.x-1 and n.x<=a.x+3 and n.y>=a.y+7 and n.y<=a.y+11
   if not inroom and (nt.shape~='WALL' or nt.mat~='SOIL' or nt.f.dig~=df.tile_dig_designation.No) then
    emit({status='blocked',reason='Unexpected side opening, roots or nearby digging'});return end
  elseif dz==-1 and (nt.shape~='WALL' or (nt.mat~='SOIL' and nt.mat~='STONE')) then
   emit({status='blocked',reason='Unsafe floor foundation'});return
  elseif dz==1 then
   local roofshape={FLOOR=true,SHRUB=true,SAPLING=true,BOULDER=true,PEBBLES=true}
   if not roofshape[nt.shape] or nt.mat=='TREE' or nt.mat=='ROOT' or nt.o.building~=0 then emit({status='blocked',reason='Roof opening, tree or building'});return end
  end
 end end end
end
local af=require('plugins.autofarm');local data=af.autofarm_getData()
local crops={}
if farm then for season=0,3 do crops[tostring(season)]=farm.plant_id[season] end end
local state={status=complete==10 and 'excavated' or 'excavating',complete=complete,total=10,
 designated=designated,plot={x=x,y=y,z=z,width=3,height=3},other_farms=others,
 farm_id=farm and farm.id or nil,farm_complete=farm and farm:getBuildStage()==farm:getMaxBuildStage() or false,
 autofarm_enabled=af.isEnabled(),autofarm=data,crops=crops}
local picks=0
for _,i in ipairs(df.global.world.items.other.WEAPON) do
 local raw=df.global.world.raws.itemdefs.weapons[i:getSubtype()]
 if raw and raw.id=='ITEM_WEAPON_PICK' and not (i.flags.forbid or i.flags.trader or i.flags.removed) then picks=picks+1 end
end
local seeds=0;local cropidx
for idx,raw in ipairs(df.global.world.raws.plants.all) do if raw.id=='MUSHROOM_HELMET_PLUMP' then cropidx=idx;break end end
if cropidx then for _,i in ipairs(df.global.world.items.other.SEEDS) do
 local f=i.flags;local ix,iy,iz=dfhack.items.getPosition(i)
 if i.mat_index==cropidx and ix and ix>=0 and not (f.forbid or f.trader or f.removed or f.in_job or f.in_building or f.rotten or f.dump)
  and dfhack.maps.canWalkBetween(inside,{x=ix,y=iy,z=iz}) then seeds=seeds+i:getStackSize() end
end end
state.seed_count=seeds;state.crop_index=cropidx;state.choices={}
state.autofarm={default_threshold=data.default_threshold,
 crop_threshold=cropidx and data.thresholds[cropidx] or nil,
 crop_stock=cropidx and data.last_counts[cropidx] or nil}
state.planted_seeds=0;state.mature_planted_seeds=0
if farm then
 for _,seed in ipairs(df.global.world.items.other.SEEDS) do
  for _,ref in ipairs(seed.general_refs) do
   if ref:getType()==df.general_ref_type.BUILDING_HOLDER then
    local holder=ref:getBuilding()
    if holder and holder.id==farm.id then
     state.planted_seeds=state.planted_seeds+1
     local raw=df.global.world.raws.plants.all[seed.mat_index]
     if raw and seed.grow_counter>=raw.growdur then state.mature_planted_seeds=state.mature_planted_seeds+1 end
     break
    end
   end
  end
 end
end
if complete<10 and designated==0 and picks>0 and seeds>0 then table.insert(state.choices,'dig_annex') end
if complete==10 and not farm and seeds>0 then table.insert(state.choices,'build_plot') end
local assigned=farm and cropidx and farm.plant_id[df.global.cur_season]==cropidx
if farm and state.farm_complete and seeds>0 and others==0 and (not af.isEnabled() or not assigned) then table.insert(state.choices,'manage_crops') end
if p.mode=='inspect' then emit(state);return end
local allowed=false;for _,c in ipairs(state.choices) do if c==p.action then allowed=true end end
if p.mode~='execute' or not allowed then emit({status='blocked',reason='Action prerequisites changed'});return end
if p.action=='dig_annex' then
 for _,q in ipairs(tiles) do local t=tile(q);if t.shape=='WALL' then t.f.dig=df.tile_dig_designation.Default;dfhack.maps.getTileBlock(q).flags.designated=true end end
 emit({status='designated',total=10});return
elseif p.action=='build_plot' then
 reqscript('quickfort').apply_blueprint{mode='build',data='p(3x3)',pos={x=x,y=y,z=z}}
 for _,b in ipairs(df.global.world.buildings.all) do
  if b:getType()==df.building_type.FarmPlot and b.x1==x and b.x2==x+2 and b.y1==y and b.y2==y+2 and b.z==z then
   emit({status='queued',farm_id=b.id});return end
 end
 emit({status='uncertain',reason='No exact farm footprint after placement'});return
elseif p.action=='manage_crops' then
 -- Only configure when this is the fortress's sole plot; never silently change another farm's policy.
 dfhack.run_command('autofarm','default','0')
 dfhack.run_command('autofarm','threshold','90','MUSHROOM_HELMET_PLUMP')
 dfhack.run_command('enable','autofarm')
 dfhack.run_command('autofarm','runonce')
 emit({status=af.isEnabled() and 'configured' or 'uncertain',farm_id=farm.id,
  current_crop=farm.plant_id[df.global.cur_season],expected_crop=cropidx});return
end
