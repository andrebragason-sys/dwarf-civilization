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
-- 3. A garbage dump (0.100.0; the owner: "a lot of bones strewn around the fortress, and
--    the storage rooms for them are full"). The refuse piles were full (539 bones, 654
--    bodies). As the DF wiki advises, refuse marked for dumping is carried to a garbage
--    dump zone and left there forbidden; the dump is outside, in daylight, where nothing
--    rotting fouls the air of the halls. The remains of beasts and of the fort's enemies
--    are marked, a batch at a time; never a dwarf or one of the fort's own people.
local dumps={}
-- 0.100.420: the stone stores' own dumps (`p.stores`, their boxes) are no garbage dumps: a boulder thrown there lies ready for the
-- masons. They were switched off with the rest when the pit was finished, so the marked stone had nowhere to go but the garbage
-- dump, where whatever lies is gone: a thousand boulders of Hallcages went that way in one evening.
local store_dumps={}
local function in_store(z)
 for _,h in ipairs(p.stores or {}) do if z.z==h.z and z.x1>=h.x and z.x1<h.x+h.w and z.y1>=h.y and z.y1<h.y+h.h then return true end end
 return false
end
local function find_dumps()
 dumps={} store_dumps={}
 for _,z in ipairs(g.world.buildings.other.ACTIVITY_ZONE) do
  local t=df.civzone_type[z.type]
  if t=='Dump' or t=='GarbageDump' then
   if in_store(z) then table.insert(store_dumps,z) if p.act and not p.turn and not z.spec_sub_flag.active then z.spec_sub_flag.active=true end
   else table.insert(dumps,z) end
  end
 end
end
find_dumps()
local function on_dump(x,y,z)
 for _,d in ipairs(dumps) do if z==d.z and x>=d.x1 and x<=d.x2 and y>=d.y1 and y<=d.y2 then return true end end
 return false
end
out.dump={zones=#dumps,marked=0,waiting=0}
if p.act and p.make_dump and #dumps==0 and p.gate and not p.threat then
 -- A 3x3 of open ground outside, a few steps from the gate, that the dwarves can reach.
 local gate=xyz2pos(p.gate.x,p.gate.y,p.gate.z)
 local function good(x,y,z)
  local f=dfhack.maps.getTileFlags(x,y,z)
  local tt=dfhack.maps.getTileType(x,y,z)
  if not f or not tt or f.hidden or not f.outside or f.flow_size>0 or f.water_table then return false end
  local sh=df.tiletype_shape[df.tiletype.attrs[tt].shape]
  if sh~='FLOOR' and sh~='SHRUB' and sh~='SAPLING' then return false end
  if dfhack.buildings.findAtTile(x,y,z) then return false end
  return dfhack.maps.canWalkBetween(gate,xyz2pos(x,y,z))
 end
 local spot
 for r=6,14 do
  for dx=-r,r do for dy=-r,r do
   if not spot and (math.abs(dx)==r or math.abs(dy)==r) then
    local x,y,z=p.gate.x+dx,p.gate.y+dy,p.gate.z
    local ok=true
    for ax=0,2 do for ay=0,2 do if ok and not good(x+ax,y+ay,z) then ok=false end end end
    if ok then spot={x=x,y=y,z=z} end
   end
  end end
  if spot then break end
 end
 if spot then
  local qf=reqscript('quickfort')
  local done=pcall(qf.apply_blueprint,{mode='zone',data='d(3x3)',pos=spot})
  find_dumps()
  if #dumps>0 then out.dump.made={x=spot.x,y=spot.y,z=spot.z} else out.dump.error='quickfort: '..tostring(done) end
 else out.dump.error='no open ground near the gate' end
end
-- Kept for the tombs (0.100.3): any dwarf, and anyone of the fort's own civilization.
-- The bodies of invaders and strangers, and of beasts and vermin, go to the dump (most of
-- the 1,342 remains in the fort were the fallen of the goblin, elf and human attacks).
-- 0.100.310 (owner 2026-12-21 10:07: "an obscene amount of corpses/skeletons and trash strewn about the inside of the
-- fortress"): a person is one of our race, or a thinking creature of our civilization; never a pet. Before, every dog
-- and cat of the fort counted as one of our people (their historical figures belong to the civilization), so 88 dogs,
-- 41 cats and the rest of the kennel lay where they died.
local function person(i)
 local ok,r=pcall(function()
  if i.race==df.global.plotinfo.race_id then return true end
  if i.hist_figure_id and i.hist_figure_id>=0 then
   local hf=df.historical_figure.find(i.hist_figure_id)
   local cr=df.creature_raw.find(i.race)
   local thinking=cr and cr.caste[0] and cr.caste[0].flags.CAN_LEARN
   if hf and hf.civ_id==df.global.plotinfo.civ_id and thinking then return true end
  end
  return false
 end)
 return not ok or r
end
local function body(i) local t=df.item_type[i:getType()] return t=='CORPSE' or t=='CORPSEPIECE' end
if p.act and #dumps>0 and not p.threat and p.turn~='stone' then   -- 0.100.426: the stones' day (lua/stonestore.lua)
 local BATCH=tonumber(p.batch) or 150
 local waiting=0
 for _,i in ipairs(g.world.items.other.IN_PLAY) do
  local t=df.item_type[i:getType()]
  if (t=='CORPSE' or t=='CORPSEPIECE' or t=='REMAINS') then
   local f=i.flags
   if f.dump then waiting=waiting+1
   elseif not (f.in_building or f.in_job or f.trader or f.removed or f.garbage_collect or f.in_inventory or f.hostile or f.container)
     and not person(i) then
    local x,y,z=dfhack.items.getPosition(i)
    local tf=x and dfhack.maps.getTileFlags(x,y,z)
    if tf and not tf.hidden and not on_dump(x,y,z) and out.dump.marked<BATCH and waiting<BATCH*2
      and (not home or dfhack.maps.canWalkBetween(home,xyz2pos(x,y,z))) then
     f.dump=true;f.forbid=false;out.dump.marked=out.dump.marked+1;waiting=waiting+1
    end
   end
  end
 end
 out.dump.waiting=waiting
end
-- 4. Clothes worn and thrown down (0.100.20; the owner chose to clear the floors, 2026-12-09
--    12:53: the game had slowed to 7 frames a second with 34,800 items, half of them lying
--    about: 2,200 shoes and 1,100 gloves). Worn clothing on the ground, owned by nobody, is
--    marked for the dump like the remains, a batch at a time.
out.dump.clothes=0
local CLOTHES={SHOES=true,GLOVES=true,PANTS=true,ARMOR=true,HELM=true}
if p.act and #dumps>0 and not p.threat and p.turn~='stone' then
 local BATCH=tonumber(p.batch) or 150
 for _,i in ipairs(g.world.items.other.IN_PLAY) do
  if out.dump.clothes>=BATCH then break end
  local f=i.flags
  if CLOTHES[df.item_type[i:getType()]] and f.on_ground and not f.dump and (i.wear or 0)>=1
    and not (f.in_building or f.in_job or f.trader or f.removed or f.garbage_collect or f.in_inventory or f.hostile or f.owned or f.forbid)
    and not dfhack.items.getOwner(i) then
   local x,y,z=dfhack.items.getPosition(i)
   local tf=x and dfhack.maps.getTileFlags(x,y,z)
   if tf and not tf.hidden and not on_dump(x,y,z) and (not home or dfhack.maps.canWalkBetween(home,xyz2pos(x,y,z))) then
    f.dump=true;out.dump.clothes=out.dump.clothes+1
   end
  end
 end
end
-- 5. What the dwarves have carried to the dump is gone (0.100.20): items lying on a dump tile
--    and forbidden there (as the game leaves what was dumped; 805 lay on it) or still marked
--    are removed from the world, as a pit or a smasher would, so the game no longer carries
--    them. Never an item in a job, held, built in or owned.
out.dump.removed=0
-- 0.100.332: once the refuse pit is ready (p.pit_zone, its garbage dump zone over the chute), the dwarves throw refuse
-- down the chute and the bridge crushes it, so nothing is taken out of the world here any more: the other garbage dump
-- zones are switched off, so the pit is the only dump, and what lies dumped on them is let go (unforbidden, still
-- marked) for the dwarves to carry to the pit.
if p.act and p.pit_zone then
 for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
  if z.type==df.civzone_type.Dump and z.id~=p.pit_zone and z.spec_sub_flag.active and not in_store(z) then
   z.spec_sub_flag.active=false;out.dump.switched_off=(out.dump.switched_off or 0)+1
  end
 end
 -- Only the old dumps' own map blocks are read (a walk of every item held the game still for over a minute, 0.100.333).
 local freed=0
 for _,d in ipairs(dumps) do
  if d.id~=p.pit_zone and freed<400 then
   local seenblk={}
   for x=d.x1,d.x2 do for y=d.y1,d.y2 do
    local blk=dfhack.maps.getTileBlock(x,y,d.z)
    if blk and not seenblk[blk] then
     seenblk[blk]=true
     for _,id in ipairs(blk.items) do
      local i=df.item.find(id)
      local f=i and i.flags
      if f and f.dump and f.forbid and f.on_ground and not (f.in_job or f.in_inventory or f.in_building or f.trader or f.owned or f.removed)
        and i.pos.z==d.z and i.pos.x>=d.x1 and i.pos.x<=d.x2 and i.pos.y>=d.y1 and i.pos.y<=d.y2 then
       f.forbid=false;freed=freed+1
      end
      if freed>=400 then break end
     end
    end
   end end
  end
 end
 out.dump.freed=freed
end
if p.act and #dumps>0 and not p.pit_zone then
 local on=false for _,d in ipairs(dumps) do if d.spec_sub_flag.active then on=true end end
 if not on and p.turn~='stone' then dumps[1].spec_sub_flag.active=true out.dump.switched_on=true end   -- 0.100.419: while the pit does not work, a dump does
 local gone={}
 for _,i in ipairs(g.world.items.other.IN_PLAY) do
  local f=i.flags
  -- 0.100.310: the game marks every dead creature's body dead_dwarf, so bodies were never taken from the dump and piled
  -- up there (123 on the dump at Elevation 12): now only the bodies of our own people are kept off it.
  if (f.dump or f.forbid) and f.on_ground and not (f.in_job or f.in_inventory or f.in_building or f.trader or f.owned or f.removed)
    and not (body(i) and person(i)) then
   local x,y,z=dfhack.items.getPosition(i)
   if x and on_dump(x,y,z) then
    -- What can still be used is no refuse: stone, wood and bars are let go again.
    local t=i:getType()
    if t==df.item_type.BOULDER or t==df.item_type.WOOD or t==df.item_type.BAR or t==df.item_type.BLOCKS then f.dump=false f.forbid=false out.dump.saved=(out.dump.saved or 0)+1
    else table.insert(gone,i) end
   end
  end
  if #gone>=400 then break end
 end
 for _,i in ipairs(gone) do if pcall(dfhack.items.remove,i) then out.dump.removed=out.dump.removed+1 end end
end
-- 6. Blood, vomit and the like on the floors (0.100.20): wiped once a game week (the
--    Python side asks), mud and snow left as they are.
if p.act and p.clean then
 local ok=pcall(dfhack.run_command_silent,'clean','map')
 out.cleaned=ok
end
for _,i in ipairs(g.world.items.other.IN_PLAY) do
 local f=i.flags
 if f.forbid and not f.dump and not (function() local x,y,z=dfhack.items.getPosition(i) return x and on_dump(x,y,z) end)() then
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
-- 7. A home for finished goods (0.100.34): the need to acquire something is met when a dwarf
--    carries a trinket to a stockpile, a bin or the depot (wiki, Need). The fort had no stockpile
--    that took finished goods: 278 trinkets lay in the workshops that made them and 133 on the
--    floor, and 62 dwarves wanted to acquire something. When none takes them, the emptiest
--    storage stockpile (not food, corpses or refuse) also takes finished goods, as a player sets
--    it on the stockpile screen; what it took before stays. Counted every pass (0.100.35): the
--    trinkets lying loose and the free tiles of the finished-goods stockpiles, for the storeroom
--    rule in fortress_rooms.
do
 local TRINKET={}
 for _,k in ipairs({'AMULET','BRACELET','CROWN','EARRING','FIGURINE','GOBLET','RING','SCEPTER','TOTEM','TOY','INSTRUMENT'}) do
  if df.item_type[k] then TRINKET[df.item_type[k]]=true end
 end
 local piles,fg,has={},{},false
 for _,b in ipairs(g.world.buildings.other.STOCKPILE) do
  local f=b.settings.flags
  local e={b=b,size=(b.x2-b.x1+1)*(b.y2-b.y1+1),used={},n=0}
  if f.finished_goods then has=true;fg[b.id]=e
  elseif not (f.food or f.corpses or f.refuse) then piles[b.id]=e end
 end
 local loose=0
 for _,i in ipairs(g.world.items.other.IN_PLAY) do
  if i.flags.on_ground then
   local x,y,z=dfhack.items.getPosition(i)
   local b=x and dfhack.buildings.findAtTile(xyz2pos(x,y,z))
   local e=b and (piles[b.id] or fg[b.id])
   if e then local k=x..','..y if not e.used[k] then e.used[k]=true;e.n=e.n+1 end end
   if TRINKET[i:getType()] and not (i.flags.trader or i.flags.owned or i.flags.forbid or i.flags.dump)
    and not (b and b:getType()==df.building_type.Stockpile) and not (b and b:getType()==df.building_type.TradeDepot) then
    loose=loose+1
   end
  elseif i.flags.in_building and TRINKET[i:getType()] and not (i.flags.trader or i.flags.owned or i.flags.in_job) then
   local b=dfhack.items.getHolderBuilding(i)
   if b and b:getType()==df.building_type.Workshop then loose=loose+1 end
  end
 end
 local free=0 for _,e in pairs(fg) do free=free+math.max(0,e.size-e.n) end
 out.goods={has=has,loose=loose,free=free}
 if p.act and not has and next(piles) then
  local best
  for _,e in pairs(piles) do
   local f2=e.size-e.n
   if f2>=20 and (not best or f2>best.size-best.n) then best=e end
  end
  if best then
   pcall(dfhack.run_command_silent,'stockpiles','import','-s',tostring(best.b.id),'-m','enable','library/cat_finished_goods')
   if best.b.settings.flags.finished_goods then out.goods.pile=best.b.id;out.goods.free=best.size-best.n;out.goods.has=true
   else out.goods.error='the stockpile would not take finished goods' end
  else out.goods.error='no storage stockpile with twenty free tiles' end
 end
end
print('REFUSE_RESULT:'..json.encode(out))
