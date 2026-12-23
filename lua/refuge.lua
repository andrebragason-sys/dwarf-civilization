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
 -- 1b. The cellar and the larder inside the Refuge (0.100.298; owner 2026-12-20 17:10: "ensure now that the drink stock
 --     is replenished"). In Malachite 279 the Refuge held 2 drinks, every drink lay outside it and the Inside burrow,
 --     and 176 dwarves died of thirst while the alarm kept them there. Every stockpile under the roof of the hold
 --     that holds drink or food, every workshop with drink waiting in it (the stills) and the tile of any other drink
 --     or food lying under the roof, and every well under the roof (with the tiles around it, where a dwarf stands
 --     to draw), is taken into the Refuge, so an alarm can never cut the dwarves off from drink.
 local function roofed(x,y,z) local f=dfhack.maps.getTileFlags(x,y,z) return f and not f.outside end
 local function take(x,y,z)
  local pos=xyz2pos(x,y,z)
  if dfhack.maps.isValidTilePos(pos) and roofed(x,y,z) and not dfhack.burrows.isAssignedTile(refuge,pos) then
   if p.act then dfhack.burrows.setAssignedTile(refuge,pos,true) end
   out.cellar_tiles=(out.cellar_tiles or 0)+1
  end
 end
 local piles={}
 local function pile_of(i)
  local x,y,z=dfhack.items.getPosition(i)
  if not x or x<0 or not roofed(x,y,z) then return end
  local b=dfhack.buildings.findAtTile(xyz2pos(x,y,z))
  if b and b:getType()==df.building_type.Stockpile then piles[b.id]=b
  elseif b and b:getType()==df.building_type.Workshop then   -- drink waiting at the still (2,749 at Brassvessels)
   if not piles['w'..b.id] then
    piles['w'..b.id]=true
    for wx=b.x1,b.x2 do for wy=b.y1,b.y2 do take(wx,wy,b.z) end end
    out.cellar_workshops=(out.cellar_workshops or 0)+1
   end
  else take(x,y,z) end
 end
 for _,i in ipairs(df.global.world.items.other.DRINK) do if not i.flags.forbid then pile_of(i) end end
 for _,i in ipairs(df.global.world.items.other.ANY_GOOD_FOOD) do if not i.flags.forbid and not i.flags.rotten then pile_of(i) end end
 local np=0
 for k,b in pairs(piles) do if b~=true then
  np=np+1
  for x=b.x1,b.x2 do for y=b.y1,b.y2 do if dfhack.buildings.containsTile(b,x,y) then take(x,y,b.z) end end end
 end end
 out.cellar_piles=np
 for _,w in ipairs(df.global.world.buildings.other.WELL) do
  if roofed(w.centerx,w.centery,w.z) then
   out.wells=(out.wells or 0)+1
   for dx=-1,1 do for dy=-1,1 do take(w.centerx+dx,w.centery+dy,w.z) end end
  end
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
     -- 0.100.460: only over a way that leads into the fort; ten dead-end trial shafts at Hallcages had each been given one.
     local leads=CHOKE.worth(x,y,gz)~=nil
     if b and b:getType()==df.building_type.Hatch then
      hatches[#hatches+1]={x=x,y=y,z=gz}
     elseif not b and leads and p.act then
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
     elseif not b and leads then hatches[#hatches+1]={x=x,y=y,z=gz,open=true}
     end
    end
   end
  end
 end
-- 0.100.460 (the owner, 2026-12-23: "let's only build them at strategic choke points"): a hatch anywhere in the fort that joins it
 -- neither to the surface nor to the cavern is taken down again. The gate, the seal over the depths and a well's hatch always stay.
 local keep={[p.gate.x..','..p.gate.y..','..p.gate.z]=true} for _,k in ipairs(p.keep or {}) do keep[k.x..','..k.y..','..k.z]=true end
 out.removed={}
 local gone={}
 for _,b in ipairs(df.global.world.buildings.other.HATCH) do
  local k=b.x1..','..b.y1..','..b.z
  if not keep[k] and b:getBuildStage()==b:getMaxBuildStage() then
   local leaving=false for _,j in ipairs(b.jobs) do if j.job_type==df.job_type.DestroyBuilding then leaving=true end end
   if leaving then gone[k]=true
   else
    local worth,under,why=CHOKE.worth(b.x1,b.y1,b.z)
    if not worth and p.act then b.door_flags.forbidden=false dfhack.buildings.deconstruct(b) gone[k]=true table.insert(out.removed,{x=b.x1,y=b.y1,z=b.z,why=why}) end
   end
  end
 end
 for i=#hatches,1,-1 do local h=hatches[i] if gone[h.x..','..h.y..','..h.z] then table.remove(hatches,i) end end
 rawset(_G,'claude_surface_hatches',hatches)
end
out.hatches=hatches
print('REFUGE_RESULT:'..json.encode(out))
