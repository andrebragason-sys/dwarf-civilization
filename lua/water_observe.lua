-- Read-only, bounded water diagnostics. Never reveals, thaws or creates water.
local function observe_water(anchor)
 local out={radius=30,levels=3,liquid_tiles=0,frozen_tiles=0,reachable_empty_buckets=0,
  shore_candidates={},wells={},safe_water_verified=false,
  caveat='Nearby revealed tiles only. A reachable shore or completed well does not prove drinkability, contamination safety, winter reliability or a functioning supply.'}
 for _,i in ipairs(df.global.world.items.other.BUCKET) do
  local f=i.flags;local x,y,z=dfhack.items.getPosition(i)
  if x and x>=0 and not (f.in_job or f.in_building or f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.owned or f.on_fire)
   and #dfhack.items.getContainedItems(i)==0 and dfhack.maps.canWalkBetween(anchor,{x=x,y=y,z=z}) then
   out.reachable_empty_buckets=out.reachable_empty_buckets+1
  end
 end
 for _,b in ipairs(df.global.world.buildings.all) do
  if b:getType()==df.building_type.Well then
   -- A well stands over open space; a dwarf draws from beside it (0.100.105).
   local reach=false
   for dx=-1,1 do for dy=-1,1 do
    if dfhack.maps.canWalkBetween(anchor,{x=b.centerx+dx,y=b.centery+dy,z=b.z}) then reach=true end
   end end
   table.insert(out.wells,{id=b.id,complete=b:getBuildStage()==b:getMaxBuildStage(),reachable=reach})
  end
 end
 for z=anchor.z-1,anchor.z+1 do for x=anchor.x-30,anchor.x+30 do for y=anchor.y-30,anchor.y+30 do
  local q={x=x,y=y,z=z};local f=dfhack.maps.getTileFlags(q)
  if f and not f.hidden then
   local attr=df.tiletype.attrs[dfhack.maps.getTileType(q)]
   if attr.material==df.tiletype_material.FROZEN_LIQUID then out.frozen_tiles=out.frozen_tiles+1 end
   if f.flow_size>0 and not (f.liquid_type==true or f.liquid_type==df.tile_liquid.Magma) then
    out.liquid_tiles=out.liquid_tiles+1
    if #out.shore_candidates<8 then
     local found=false
     for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
      local shore={x=x+d[1],y=y+d[2],z=z};local sf=dfhack.maps.getTileFlags(shore)
      if sf and not sf.hidden and sf.flow_size==0 and dfhack.maps.canWalkBetween(anchor,shore) then
       table.insert(out.shore_candidates,{water=q,shore=shore,depth=f.flow_size});found=true;break
      end
     end
    end
   end
  end
 end end end
 return out
end
