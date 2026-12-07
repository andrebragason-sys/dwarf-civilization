-- Let the dwarves clear refuse and the dead (owner's request, 2026-12-07 19:31:
-- "a lot of refuse and bones around the fort that the dwarves are disallowed
-- from touching"). `p`: save, site, act, threat (bool).
--   1. Standing orders: invaders' dropped gear and used ammunition are no longer
--      forbidden as they fall; refuse outside is gathered, except while a threat
--      is in sight (then dwarves stay in).
--   2. Forbidden items the dwarves can reach are unforbidden: bodies, bones,
--      refuse, the gear of the dead. Never items on hidden ground, held by
--      traders, inside buildings, or outside while a threat is in sight; never
--      one no citizen can walk to (a sealed cavern stays sealed).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local g=df.global
local out={orders={},unforbidden=0,kept={hidden=0,outside=0,unreachable=0,other=0},kinds={}}
if p.act then
 if g.standing_orders_forbid_other_dead_items~=0 then g.standing_orders_forbid_other_dead_items=0;out.orders.other_dead_items='allowed' end
 if g.standing_orders_forbid_used_ammo~=0 then g.standing_orders_forbid_used_ammo=0;out.orders.used_ammo='allowed' end
 local outside=p.threat and 0 or 1
 if g.standing_orders_gather_refuse~=1 then g.standing_orders_gather_refuse=1;out.orders.gather_refuse='on' end
 if g.standing_orders_gather_refuse_outside~=outside then
  g.standing_orders_gather_refuse_outside=outside;out.orders.gather_refuse_outside=(outside==1) and 'on' or 'off (threat)'
 end
end
-- Where the dwarves are: an adult citizen inside, to test reachability against.
local home
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
 if f and not f.outside then home=u.pos;break end
end
for _,i in ipairs(g.world.items.other.IN_PLAY) do
 local f=i.flags
 if f.forbid then
  local x,y,z=dfhack.items.getPosition(i)
  local t=x and dfhack.maps.getTileFlags(x,y,z)
  if not t or t.hidden then out.kept.hidden=out.kept.hidden+1
  elseif f.trader or f.in_building or f.removed or f.garbage_collect or f.hostile or f.in_inventory then
   out.kept.other=out.kept.other+1
  elseif t.outside and p.threat then out.kept.outside=out.kept.outside+1
  elseif home and not dfhack.maps.canWalkBetween(home,{x=x,y=y,z=z}) then out.kept.unreachable=out.kept.unreachable+1
  else
   local k=df.item_type[i:getType()]
   out.kinds[k]=(out.kinds[k] or 0)+1
   if p.act then f.forbid=false end
   out.unforbidden=out.unforbidden+1
  end
 end
end
print('REFUSE_RESULT:'..json.encode(out))
