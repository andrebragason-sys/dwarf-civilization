-- A caravan that should have left long ago (0.100.479). `p`: save, site, mode ('look' | 'down' | 'up'), at {x,y,z} (the depot's middle).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={overdue=0,here=0,merchants=0,goods=0}
for _,c in ipairs(df.global.plotinfo.caravans) do
 local state=df.caravan_state.T_trade_state[c.trade_state]
 if state=='Approaching' or state=='AtDepot' then out.here=out.here+1 elseif state=='Leaving' and c.time_remaining<=0 then out.overdue=out.overdue+1 end end
for _,u in ipairs(df.global.world.units.active) do
 if u.flags1.merchant and dfhack.units.isActive(u) and not dfhack.units.isDead(u) then out.merchants=out.merchants+1 end end
local list=df.global.world.buildings.other.TRADE_DEPOT
local depot=#list>0 and list[0] or nil
if depot then
 out.depot={id=depot.id,x=depot.centerx,y=depot.centery,z=depot.z}
 for _,c in ipairs(depot.contained_items) do if c.item.flags.trader then out.goods=out.goods+1 end end
end
if p.mode=='down' and depot and out.here==0 and out.overdue>0 then
 -- What a player does with merchants who will not go: the depot is taken down, and they set out.
 out.done=dfhack.buildings.deconstruct(depot) and 'at once' or 'marked'
elseif p.mode=='up' and not depot and p.at then
 local b,err=dfhack.buildings.constructBuilding{type=df.building_type.TradeDepot,pos={x=p.at.x-2,y=p.at.y-2,z=p.at.z},width=5,height=5}   -- `pos` is the corner (0.100.480)
 out.placed=b and true or false out.error=not b and tostring(err) or nil
end
print('CARAVAN_RESULT:'..json.encode(out))
