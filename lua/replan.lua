-- Stale building plans laid again (0.100.341). A planned wall, floor or other construction whose job holds an item that can
-- never be fetched (a block already built into another construction, or one sealed in rock where no dwarf can stand) is
-- never taken by anyone: twelve walls between the bedroom rows at Elevation -2 had waited so since spring 282, and the
-- enclose walls behind them waited on them. As a player would, the plan is removed and laid again on the same tile, so
-- buildingplan picks blocks or stone that can be carried there. At most p.most a pass; nothing built is touched.
-- `p`: save, site, act, most. Result: looked, stale, replanned, examples.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={looked=0,stale=0,replanned=0,examples={}}
local most=p.most or 30
local function walkable(x,y,z) return dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))~=0 end
local function stale(it)
 if not it then return false end
 if it.flags.construction or it.flags.garbage_collect or it.flags.removed then return true end
 if it.flags.in_building or dfhack.items.getContainer(it) or dfhack.items.getHolderUnit(it)
    or dfhack.items.getHolderBuilding(it) then return false end
 local x,y,z=dfhack.items.getPosition(it)
 if not x then return true end
 return not walkable(x,y,z)
end
local todo={}
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==df.building_type.Construction and b:getBuildStage()==0 and #b.jobs>0 then
  out.looked=out.looked+1
  local j=b.jobs[0]
  local bad=false
  for _,ji in ipairs(j.items) do if stale(ji.item) then bad=true end end
  if bad then
   out.stale=out.stale+1
   if #todo<most then table.insert(todo,{b=b,x=b.x1,y=b.y1,z=b.z,sub=b:getSubtype()}) end
  end
 end
end
for _,t in ipairs(todo) do
 if #out.examples<6 then table.insert(out.examples,{x=t.x,y=t.y,z=t.z,sub=df.construction_type[t.sub]}) end
 if p.act then
  -- The broken job lets its item go (the item stays where it is, built into its own construction).
  local ok=pcall(dfhack.buildings.deconstruct,t.b)
  if ok and not dfhack.buildings.findAtTile(t.x,t.y,t.z) then
   local ok2,nb=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Construction,subtype=t.sub,pos=xyz2pos(t.x,t.y,t.z)})
   if ok2 and nb then
    pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end)
    out.replanned=out.replanned+1
   end
  end
 end
end
print('REPLAN_RESULT:'..json.encode(out))
