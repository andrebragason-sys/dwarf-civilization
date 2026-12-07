-- v50 items have no isBag(): a box of cloth or leather is a bag.
local function claude_is_bag(x) local ok,r=pcall(function() return x:isBag() end) if ok then return r end local mi=dfhack.matinfo.decode(x) local m=mi and mi.material return not (m and (m.flags.WOOD or m.flags.IS_STONE or m.flags.IS_METAL or m.flags.IS_GLASS)) end
-- Fixed furniture/zone/stockpile executor; model selects task IDs, never Lua.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end
local json=require('json')
local function emit(v) print('FACILITY_RESULT:'..json.encode(v)) end
local kinds={bed={df.building_type.Bed,'BED'},chair={df.building_type.Chair,'CHAIR'},
 table={df.building_type.Table,'TABLE'},chest={df.building_type.Box,'BOX'},cabinet={df.building_type.Cabinet,'CABINET'},
 door={df.building_type.Door,'DOOR'}}
local zonekeys={dormitory='D',dining='h',bedroom='b',office='o',meeting='m',barracks='B'}
local zonetypes={dormitory=df.civzone_type.Dormitory,dining=df.civzone_type.DiningHall,
 bedroom=df.civzone_type.Bedroom,office=df.civzone_type.Office,meeting=df.civzone_type.MeetingHall,barracks=df.civzone_type.Barracks}
local stockkeys={food='f',furniture='u',wood='w',stone='s'}

local function inspect_task(t)
 local expected
 if t.action=='place_furniture' and kinds[t.kind] then expected=kinds[t.kind][1]
 elseif t.action=='create_zone' and zonekeys[t.kind] then expected=df.building_type.Civzone
 elseif t.action=='create_stockpile' and stockkeys[t.kind] then expected=df.building_type.Stockpile
 else error('Unsupported facility action') end
 for _,b in ipairs(df.global.world.buildings.all) do
  if b.z==t.z and b.x1==t.x and b.y1==t.y and b.x2==t.x+t.width-1 and b.y2==t.y+t.height-1
   and b:getType()==expected and (t.action~='create_zone' or b:getSubtype()==zonetypes[t.kind]) then
   if t.action=='create_stockpile' and not b.settings.flags[t.kind] then
    return {status='blocked',reason='Existing stockpile does not accept '..t.kind}
   end
   return {status=b:getBuildStage()==b:getMaxBuildStage() and 'complete' or 'pending',building_id=b.id}
  end
 end
 local origin={x=t.x,y=t.y,z=t.z}
 for x=t.x,t.x+t.width-1 do for y=t.y,t.y+t.height-1 do
  local q={x=x,y=y,z=t.z}; local f,o=dfhack.maps.getTileFlags(q)
  if not f or f.hidden or f.flow_size>0 or f.water_table or df.tiletype.attrs[dfhack.maps.getTileType(q)].shape~=df.tiletype_shape.FLOOR then
   return {status='blocked',reason='Footprint must be revealed, dry floor'}
  end
  if t.action~='create_zone' and dfhack.buildings.findAtTile(q) then
   return {status='blocked',reason='Footprint occupied by another building'}
  end
  if t.kind=='barracks' then
   local block=dfhack.maps.getTileBlock(q)
   if dfhack.buildings.findAtTile(q) or #(dfhack.buildings.findCivzonesAt(q) or {})>0
    or not block or block.temperature_1[x%16][y%16]>=10100 then
    return {status='blocked',reason='Barracks footprint changed or became unsafe'}
   end
  end
 end end
 local accessible=false
 for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
  if dfhack.maps.canWalkBetween(u.pos,origin) then accessible=true; break end
 end
 if not accessible then return {status='blocked',reason='No citizen route to footprint'} end
 local item
 if t.action=='place_furniture' then
  for _,i in ipairs(df.global.world.items.all) do
   if df.item_type[i:getType()]==kinds[t.kind][2] then
    local f=i.flags
    if not (f.in_job or f.in_building or f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.owned or f.hostile or f.on_fire or f.artifact)
     and (t.kind~='chest' or not claude_is_bag(i)) then
     local x,y,z=dfhack.items.getPosition(i)
     if x and x>=0 and dfhack.maps.canWalkBetween(origin,{x=x,y=y,z=z}) then item=i; break end
    end
   end
  end
  if not item then return {status='blocked',reason='No eligible reachable '..t.kind} end
 end
 return {status='ready'},expected,item,origin
end

if p.mode=='inspect_batch' then
 if type(p.tasks)~='table' or #p.tasks<1 or #p.tasks>32 then error('Batch must contain 1 to 32 tasks') end
 local seen={};local results={}
 for _,t in ipairs(p.tasks) do
  if type(t.id)~='string' or t.id=='' or seen[t.id] then error('Missing or duplicate task ID') end
  seen[t.id]=true
  local result=inspect_task(t)
  table.insert(results,{id=t.id,result=result})
 end
 emit({status='observed',results=results});return
end

local t=p.task
if p.mode=='inspect' then emit(inspect_task(t));return end
if p.mode~='execute' then error('Unknown facility mode') end
-- Every execution repeats the full inspection against the current game state.
local checked,expected,item,origin=inspect_task(t)
if checked.status~='ready' then emit(checked);return end
if t.action=='place_furniture' then
 local b,err=dfhack.buildings.constructBuilding{type=expected,pos=origin,items={item}}
 if not b then error(err or 'Placement failed') end
 emit({status='pending',building_id=b.id}); return
end
local quickfort=reqscript('quickfort')
local mode=t.action=='create_zone' and 'zone' or 'place'
local token=t.action=='create_zone' and zonekeys[t.kind] or stockkeys[t.kind]
local data=token..'('..t.width..'x'..t.height..')'
local stats=quickfort.apply_blueprint{mode=mode,data=data,pos=origin,dry_run=true}
for _,name in ipairs({'invalid_keys','out_of_bounds','zone_occupied','place_occupied'}) do
 if stats[name] and stats[name].value>0 then emit({status='blocked',reason='Blueprint validation: '..name}); return end
end
quickfort.apply_blueprint{mode=mode,data=data,pos=origin}
for _,b in ipairs(df.global.world.buildings.all) do
 if b.z==t.z and b.x1==t.x and b.y1==t.y and b.x2==t.x+t.width-1 and b.y2==t.y+t.height-1
  and b:getType()==expected and (t.action~='create_zone' or b:getSubtype()==zonetypes[t.kind]) then
  emit({status='complete',building_id=b.id}); return
 end
end
emit({status='uncertain',reason='No matching facility after blueprint application'})
