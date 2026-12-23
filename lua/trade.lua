-- Trade: a depot on the surface, a broker ready, and goods carried to the depot
-- when a caravan comes. `p`: save, site, designate, avoid (tiles to keep clear,
-- e.g. the core stair), mark (carry trade goods to the depot now).
--
-- The depot goes on dry, open, revealed surface ground near the wagon, 5x5,
-- clear of the core stair. The game decides whether wagons can reach it
-- (depot.accessible); that is reported, and a refused site is avoided next time.
-- Fair play: only revealed tiles are judged.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local function emit(t) print('TRADE_RESULT:'..json.encode(t)) end
local function xyz(q) return {x=q.x,y=q.y,z=q.z} end
local function attrs(q) local t=dfhack.maps.getTileType(xyz(q)); return t and df.tiletype.attrs[t] end
local out={caravans={}}

-- Caravans: who is here, and how long they stay.
local active,caravan=false,nil
local common=reqscript('internal/caravan/common')
for _,c in ipairs(df.global.plotinfo.caravans) do
 local state=df.caravan_state.T_trade_state[c.trade_state]
 local ent=df.historical_entity.find(c.entity)
 local race=ent and df.creature_raw.find(ent.race)
 table.insert(out.caravans,{state=state,time=c.time_remaining,race=race and race.creature_id or '?',
  wood_ethics=common.is_tree_lover_caravan(c),animal_ethics=common.is_animal_lover_caravan(c)})
 if state=='Approaching' or state=='AtDepot' then active=true;caravan=caravan or c end
end
-- Goods the merchants will not refuse: elves take nothing made of wood.
local function acceptable(item)
 if not caravan then return true end
 if common.is_tree_lover_caravan(caravan) and common.has_wood(item) then return false end
 if common.is_animal_lover_caravan(caravan) and item:isAnimalProduct() then return false end
 return true
end
out.active=active

-- The depot.
local depots=df.global.world.buildings.other.TRADE_DEPOT
local depot=(#depots>0) and depots[0] or nil
if not depot and (p.designate or p.dry) then
 local anchor
 for _,b in ipairs(df.global.world.buildings.all) do
  if b:getType()==df.building_type.Wagon then anchor={x=b.centerx,y=b.centery,z=b.z};break end
 end
 local citizens=dfhack.units.getCitizens(true,true)
 anchor=p.anchor or anchor or (citizens[1] and xyz(citizens[1].pos))
 if not anchor then out.status='no_anchor' emit(out) return end
 local R=22
 local good={}
 local function ok(x,y,z)
  local q={x=x,y=y,z=z}
  local f,o=dfhack.maps.getTileFlags(q)
  if not f or f.hidden or not f.outside or f.flow_size>0 or f.dig~=df.tile_dig_designation.No or o.building~=0 then return false end
  local a=attrs(q)
  return a and df.tiletype_shape[a.shape]=='FLOOR'
 end
 for x=anchor.x-R,anchor.x+R do for y=anchor.y-R,anchor.y+R do
  if ok(x,y,anchor.z) then good[x..','..y]=true end
 end end
 local function clear_of(cx,cy,list,d)
  for _,q in ipairs(list or {}) do
   if q.z==nil or math.abs(q.z-anchor.z)<=1 then
    if math.abs(q.x-cx)<=d and math.abs(q.y-cy)<=d then return false end
   end
  end
  return true
 end
 local best,bestd
 for cx=anchor.x-R+2,anchor.x+R-2 do for cy=anchor.y-R+2,anchor.y+R-2 do
  local fits=true
  for dx=-2,2 do for dy=-2,2 do if not good[(cx+dx)..','..(cy+dy)] then fits=false break end end if not fits then break end end
  if fits and clear_of(cx,cy,p.avoid,4) and clear_of(cx,cy,p.refused,6)
    and dfhack.maps.canWalkBetween(anchor,{x=cx,y=cy,z=anchor.z}) then
   local d=math.abs(cx-anchor.x)+math.abs(cy-anchor.y)
   if d>=5 and (not best or d<bestd) then best,bestd={x=cx,y=cy,z=anchor.z},d end
  end
 end end
 if not best then out.status='no_site' emit(out) return end
 if p.dry then out.status='would_place';out.site=best;out.anchor=anchor emit(out) return end
 local b,err=dfhack.buildings.constructBuilding{type=df.building_type.TradeDepot,pos=best,width=5,height=5}
 if not b then out.status='place_failed';out.error=tostring(err) emit(out) return end
 depot=b
 out.placed=best
end
if not depot then out.status='no_depot' emit(out) return end
local built=depot:getBuildStage()>=depot:getMaxBuildStage()
-- Can wagons reach it? DFHack's own check (the one gui/pathable shows); the
-- depot's `accessible` field proved stale.
local wagons=depot.accessible
pcall(function() wagons=require('plugins.pathable').getDepotAccessibleByWagons(false) end)
out.depot={id=depot.id,x=depot.centerx,y=depot.centery,z=depot.z,built=built,accessible=wagons and true or false}
if not built then
 -- A depot whose building job the game suspended (the siege left bodies and
 -- gear on the ground) is taken up again: the builders clear the site.
 for _,j in ipairs(depot.jobs) do
  if j.flags.suspend then j.flags.suspend=false;out.resumed=true end
 end
 out.status='building' emit(out) return
end

-- A caravan is here or coming: call the broker and carry goods over.
local TRADE_TYPES={FIGURINE=true,AMULET=true,SCEPTER=true,CROWN=true,RING=true,EARRING=true,BRACELET=true,
 TOTEM=true,TOY=true,INSTRUMENT=true,GOBLET=true,CRAFTS=true,SMALLGEM=true,GEM=true}
local candidates,gems={},0   -- 0.100.369: cut gems are sold too, and the lightest, dearest goods are carried first
local goods,marked,at_depot=0,0,0
-- 0.100.415: a cup for every dwarf stays at home. Thirty of 57 lay at the depot while half the fort drank from its hands.
local cups,people=0,#dfhack.units.getCitizens(true,true)
for _,i in ipairs(df.global.world.items.other.GOBLET) do local f=i.flags
 local ref=dfhack.items.getGeneralRef(i,df.general_ref_type.BUILDING_HOLDER) local box=dfhack.items.getContainer(i)
 local bref=box and dfhack.items.getGeneralRef(box,df.general_ref_type.BUILDING_HOLDER)
 if not (f.forbid or f.trader or f.removed or f.garbage_collect) and not (ref and ref.building_id==depot.id) and not (bref and bref.building_id==depot.id) then cups=cups+1 end
end
out.cups={kept=cups,wanted=people}
local function cup(i) return df.item_type[i:getType()]=='GOBLET' end
for _,i in ipairs(df.global.world.items.other.IN_PLAY) do
 local name=df.item_type[i:getType()]
 if TRADE_TYPES[name] then
  local f=i.flags
  if not (f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.owned or f.construction or f.in_building or f.artifact or f.artifact_mood) then
   if name=='SMALLGEM' or name=='GEM' then gems=gems+1 end
   goods=goods+1
   local ref=dfhack.items.getGeneralRef(i,df.general_ref_type.BUILDING_HOLDER)
   if ref and ref.building_id==depot.id then at_depot=at_depot+1
   elseif f.in_job then marked=marked+1
   elseif active and p.mark and acceptable(i) then
    candidates[#candidates+1]={i=i,gem=name=='SMALLGEM' or name=='GEM',d=TN.density(dfhack.items.getValue(i),TN.weight(i))}
   end
  end
 end
end
table.sort(candidates,function(a,b) return a.d>b.d end)
local spare=gems-(p.keep_gems or 200)
for _,c in ipairs(candidates) do
 if marked>=p.mark then break end
 local i=c.i
 if not i.flags.in_job and (not c.gem or spare>0) and not (cup(i) and cups<=people) then
    -- Whole bins go together: bring the bin, if everything in it is acceptable. A bin of gems goes only while the gems left
    -- behind are enough for the jewellers and for moods; otherwise the gem goes by itself.
    local box=dfhack.items.getContainer(i)
    local bring=i
    if box and df.item_type[box:getType()]=='BIN' then
     bring=box
     local inside=dfhack.items.getContainedItems(box)
     for _,x in ipairs(inside) do if not acceptable(x) or (cup(x) and cups<=people+#inside) then bring=nil break end end
     if bring and c.gem and #inside>spare then bring=i end
    end
    -- (dfhack.items.canTrade is false for goods not yet at a depot, so it is not asked.)
    if bring and not bring.flags.in_job and dfhack.items.markForTrade(bring,depot) then
     marked=marked+1 if cup(i) then cups=cups-1 end
     if c.gem then spare=spare-(bring==i and 1 or #dfhack.items.getContainedItems(bring)) end
    end
 end
end
-- 0.100.434: furniture nobody will ever use goes too (`p.spare`: how many of each kind): Hallcages kept 309 beds for 78 dwarves
-- who all had one, and they filled the storerooms. Up to `p.spare_most` at a caravan, beside the light goods.
out.spare_furniture=0
if active and p.mark and p.mark>0 then
 local waiting=0
 for _,ci in ipairs(depot.contained_items) do if ci.use_mode==0 and p.spare and p.spare[df.item_type[ci.item:getType()]] then waiting=waiting+1 end end
 for kind,n in pairs(p.spare or {}) do
  for _,i in ipairs(df.global.world.items.other[kind] or {}) do
   if n<=0 or waiting>=(p.spare_most or 40) then break end
   local f=i.flags
   if not (f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.owned or f.construction or f.in_building or f.in_job or f.artifact or f.artifact_mood)
     and #dfhack.items.getContainedItems(i)==0 and acceptable(i) and dfhack.items.markForTrade(i,depot) then
    n=n-1 waiting=waiting+1 out.spare_furniture=out.spare_furniture+1
   end
  end
 end
end
out.goods={owned=goods,on_the_way=marked,at_depot=at_depot}
-- Anything of ours already at the depot (not only crafts) counts as on offer.
local offered=0
for _,ci in ipairs(depot.contained_items) do
 if ci.use_mode==0 and not ci.item.flags.trader then offered=offered+1 end
end
out.goods.depot_items=offered
if active then
 pcall(function() depot.trade_flags.trader_requested=true end)
 -- The flag alone did not bring the broker in v50: also let anyone trade, and
 -- put the trading job on the depot ourselves if the game has not.
 pcall(function() depot.trade_flags.anyone_can_trade=true end)
 local has=false
 for _,j in ipairs(depot.jobs) do if j.job_type==df.job_type.TradeAtDepot then has=true end end
 if not has then
  local job=df.job:new()
  job.job_type=df.job_type.TradeAtDepot;job.mat_type=-1;job.mat_index=-1
  job.pos:assign({x=depot.centerx,y=depot.centery,z=depot.z})
  local ref=df.general_ref_building_holderst:new();ref.building_id=depot.id
  job.general_refs:insert('#',ref)
  dfhack.job.linkIntoWorld(job,true)
  depot.jobs:insert('#',job)
  out.trade_job_added=true
 end
 local broker=dfhack.units.getUnitByNobleRole('broker')
 out.broker=broker and dfhack.units.getReadableName(broker) or nil
 local trading=false
 for _,j in ipairs(depot.jobs) do if j.job_type==df.job_type.TradeAtDepot then
  trading=true;out.broker_working=dfhack.job.getWorker(j)~=nil end end
 out.trader_called=trading
 out.screen_open=df.global.game.main_interface.trade.open
 out.status='caravan'
else
 out.status='ready'
end
emit(out)
