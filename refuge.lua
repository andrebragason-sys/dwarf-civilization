-- The refuge and the surface hatches (0.100.177; defence plan steps 1 and 2, approved by the owner 2026-12-16 22:25).
-- `p`: save, site, act, tiles (the refuge's tiles {x,y,z}), citizens, gate.
-- 1. A burrow "Refuge" over the grand city's floors. The civilian alert sent everyone to "Inside", which lies all on
--    z150, the level under the gate, 153 of its tiles open to the sky. While the city holds food and drink for two days
--    and beds for a third of the fort, the alert sends the citizens to the Refuge alone; until then to both.
-- 2. A hatch on every way down from the surface (a down-stair on the gate's level, over another stair, with nothing
--    built on it): such stairs bypassed the gate's hatch, so locking it never shut the fort. Each is kept in
--    _G.claude_surface_hatches for the defence pass and the watcher's reflex, which lock them with the gate.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={refuge=nil,tiles=0,added=0,hatches={},placed=0,alert=nil}
local function burrow_named(name)
 for _,b in ipairs(df.global.plotinfo.burrows.list) do if b.name==name then return b end end
end
-- 1. The burrow.
local refuge=burrow_named('Refuge')
if not refuge and p.act and #(p.tiles or {})>0 then
 local t=p.tiles[1]
 local qf=reqscript('quickfort')
 pcall(qf.apply_blueprint,{mode='burrow',data='a{name="Refuge" create=true}(1x1)',pos=xyz2pos(t.x,t.y,t.z)})
 refuge=burrow_named('Refuge')
 out.created=refuge~=nil
end
if refuge then
 out.refuge=refuge.id
 for _,t in ipairs(p.tiles or {}) do
  local pos=xyz2pos(t.x,t.y,t.z)
  if not dfhack.burrows.isAssignedTile(refuge,pos) then
   if p.act then dfhack.burrows.setAssignedTile(refuge,pos,true) end
   out.added=out.added+1
  end
  out.tiles=out.tiles+1
 end
 local food,drink,beds=0,0,0
 local function inside(i) local x,y,z=dfhack.items.getPosition(i) return x and x>=0 and dfhack.burrows.isAssignedTile(refuge,xyz2pos(x,y,z)) end
 for _,i in ipairs(df.global.world.items.other.ANY_GOOD_FOOD) do if not i.flags.rotten and inside(i) then food=food+i.stack_size end end
 for _,i in ipairs(df.global.world.items.other.DRINK) do if inside(i) then drink=drink+i.stack_size end end
 for _,b in ipairs(df.global.world.buildings.other.BED) do if dfhack.burrows.isAssignedTile(refuge,xyz2pos(b.centerx,b.centery,b.z)) then beds=beds+1 end end
 out.food,out.drink,out.beds=food,drink,beds
 local n=math.max(1,tonumber(p.citizens) or 1)
 out.ready=food>=2*n and drink>=2*n and beds*3>=n
 local al=df.global.plotinfo.alerts
 local civ=al.list[1]
 if civ then
  local want={refuge.id}
  if not out.ready then local inside_b=burrow_named('Inside') if inside_b then table.insert(want,inside_b.id) end end
  table.sort(want)
  local same=#civ.burrows==#want
  if same then for i,id in ipairs(want) do if civ.burrows[i-1]~=id then same=false end end end
  if not same and p.act then
   civ.burrows:resize(0)
   for _,id in ipairs(want) do civ.burrows:insert('#',id) end
   out.alert_changed=true
  end
  out.alert=want
 end
end
-- 2. Hatches over every way down from the gate's level.
local gz=p.gate and p.gate.z
local hatches={}
if gz then
 for x=0,df.global.world.map.x_count-1 do
  for y=0,df.global.world.map.y_count-1 do
   local tt=dfhack.maps.getTileType(x,y,gz)
   local sh=tt and df.tiletype_shape[df.tiletype.attrs[tt].shape]
   if sh=='STAIR_DOWN' or sh=='STAIR_UPDOWN' then
    local f=dfhack.maps.getTileFlags(x,y,gz)
    local below=dfhack.maps.getTileType(x,y,gz-1)
    local bsh=below and df.tiletype_shape[df.tiletype.attrs[below].shape]
    if f and not f.hidden and bsh and bsh:find('STAIR') and not (x==p.gate.x and y==p.gate.y) then
     local b=dfhack.buildings.findAtTile(x,y,gz)
     if b and b:getType()==df.building_type.Hatch then
      hatches[#hatches+1]={x=x,y=y,z=gz}
     elseif not b and p.act then
      local item
      for _,i in ipairs(df.global.world.items.other.HATCH_COVER) do
       local fl=i.flags
       if not item and not (fl.in_job or fl.forbid or fl.trader or fl.in_building or fl.construction or fl.dump or fl.owned or fl.removed) then item=i end
      end
      local ok,nb=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Hatch,pos=xyz2pos(x,y,gz),items=item and {item} or nil})
      if ok and nb then
       if not item then pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end) end
       hatches[#hatches+1]={x=x,y=y,z=gz};out.placed=out.placed+1
      end
     elseif not b then hatches[#hatches+1]={x=x,y=y,z=gz,open=true}
     end
    end
   end
  end
 end
 rawset(_G,'claude_surface_hatches',hatches)
end
out.hatches=hatches
print('REFUGE_RESULT:'..json.encode(out))
