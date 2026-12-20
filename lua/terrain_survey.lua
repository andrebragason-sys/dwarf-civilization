-- Fixed read-only survey of already revealed terrain around the embark wagon.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=bound.save or df.global.plotinfo.site_id~=bound.site then
 error('Fortress changed; survey refused') end
local anchor
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==df.building_type.Wagon then anchor={x=b.centerx,y=b.centery,z=b.z}; break end
end
if not anchor then
 local u=dfhack.units.getCitizens(true,true)[1]
 if u then anchor={x=u.pos.x,y=u.pos.y,z=u.pos.z} end
end
if not anchor then error('No survey anchor') end
local result={anchor=anchor,radius=15,levels={},workshop_candidates={},tree_candidates={},
 caveat='Revealed terrain only. Not proof of structural safety, threat clearance, aquifer containment, or a safe deeper route.'}
local floors={}
for z=anchor.z-2,anchor.z do
 local layer={z=z,visible=0,hidden_or_unloaded=0,wet=0,aquifer=0,shapes={},materials={}}
 for x=anchor.x-15,anchor.x+15 do for y=anchor.y-15,anchor.y+15 do
  local p={x=x,y=y,z=z}; local f,o=dfhack.maps.getTileFlags(p)
  if not f or f.hidden then layer.hidden_or_unloaded=layer.hidden_or_unloaded+1
  else
   layer.visible=layer.visible+1
   local a=df.tiletype.attrs[dfhack.maps.getTileType(p)]
   local shape=df.tiletype_shape[a.shape]; local mat=df.tiletype_material[a.material]
   layer.shapes[shape]=(layer.shapes[shape] or 0)+1
   layer.materials[mat]=(layer.materials[mat] or 0)+1
   if f.flow_size>0 then layer.wet=layer.wet+1 end
   if f.water_table then layer.aquifer=layer.aquifer+1 end
   if z==anchor.z and a.material==df.tiletype_material.TREE and f.flow_size==0 then
    local plant=dfhack.maps.getPlantAtTile(p)
    local distance=math.abs(x-anchor.x)+math.abs(y-anchor.y)
    if plant and plant.pos.x==x and plant.pos.y==y and plant.pos.z==z
     and distance>=8 and distance<=15 and dfhack.designations.canMarkPlant(plant)
     and not dfhack.designations.isPlantMarked(plant) then
     local reachable=false
     for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
      if dfhack.maps.canWalkBetween(anchor,{x=x+d[1],y=y+d[2],z=z}) then reachable=true end
     end
     local clear=true
     for _,b in ipairs(df.global.world.buildings.all) do
      if b.z>=z and math.abs(b.centerx-x)<=6 and math.abs(b.centery-y)<=6 then clear=false end
     end
     if reachable and clear then table.insert(result.tree_candidates,p) end
    end
   end
   if z==anchor.z and a.shape==df.tiletype_shape.FLOOR and f.flow_size==0
    and not f.water_table and o.building==0 and f.dig==df.tile_dig_designation.No
    and dfhack.maps.canWalkBetween(anchor,p) then
    floors[x..','..y]=true
   end
  end
 end end
 table.insert(result.levels,layer)
end
for x=anchor.x-12,anchor.x+10 do for y=anchor.y-12,anchor.y+10 do
 local clear=true
 for dx=0,2 do for dy=0,2 do if not floors[(x+dx)..','..(y+dy)] then clear=false end end end
 if clear then table.insert(result.workshop_candidates,{x=x,y=y,z=anchor.z,
  distance=math.abs(x+1-anchor.x)+math.abs(y+1-anchor.y)}) end
end end
table.sort(result.workshop_candidates,function(a,b) return a.distance<b.distance end)
while #result.workshop_candidates>8 do table.remove(result.workshop_candidates) end
print(require('json').encode(result))
