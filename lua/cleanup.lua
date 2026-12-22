-- Things that clear away with time (0.100.78; owner 2026-12-11 08:13: "fix dead units and deteriorate
-- (for non dwarf corpses) on a regular interval ... run whatever cleanups help based on how long
-- they've been there so things don't pile up too much ... it's kind of like they are clearing naturally
-- over time"). Run once a game day. `p`: save, site, act, months (game months since the last dead-units pass).
--   flows   gas, smoke and dust the game has already marked dead are handed back to it (their pool is
--           woken, the way DFHack's clear-smoke lets the game remove a flow); smoke still alive is left
--           until it has hung in one place for SMOKE_DAYS game days, then let go the same way.
--   bodies  corpses and unusable body parts of anything but dwarves, not in a coffin, wear away a step
--           each day and crumble after about BODY_DAYS days (deteriorate's own wear rule, at its pace).
--   units   once a game month, DFHack's fix/dead-units scrubs creatures dead over a month from the list
--           the game walks every tick.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local SMOKE_DAYS=7   -- (until 0.100.351; now p.linger_days, 3 by default)
local BODY_STEP=8   -- days per wear step; four steps and it crumbles: about a month
local out={flows_dead=0,smoke_aged=0,smoke_live=0,bodies_worn=0,bodies_gone=0,dead_units=nil}
local now=df.global.cur_year*403200+df.global.cur_year_tick
local function wake(flow)
 local block=dfhack.maps.getTileBlock(flow.pos)
 if block then block.flow_pool.flags.active=true else df.global.world.orphaned_flow_pool.flags.active=true end
end
-- 0.100.351 (owner 2026-12-21 22:28: "can we do something about clearing these things up when they become
-- unmanageable"): not smoke alone. Every lingering harmless cloud (miasma, steam, mist, dust, magma mist, smoke, sea
-- foam, item clouds, ocean waves) that has hung in one place for LINGER days is let go the same way; when the list
-- holds more than p.flow_cap flows (Brassvessels had 51,876 and the game fell silent for half an hour at a time), one
-- day is enough. Fire, dragonfire, webs and the gases and vapours of beasts and syndromes are never touched.
local LINGER_TYPES={Miasma=true,Steam=true,Mist=true,MaterialDust=true,MagmaMist=true,Smoke=true,SeaFoam=true,
 ItemCloud=true,OceanWave=true}
local crowded_flows=#df.global.flows>(p.flow_cap or 20000)
local linger=crowded_flows and 1 or (p.linger_days or 3)
out.flow_types={};out.flows_aged=0;out.flows_crowded=crowded_flows
_G.dc_flow_seen=_G.dc_flow_seen or _G.dc_smoke_seen or {}
local seen,keep=_G.dc_flow_seen,{}
-- 0.100.362: where the clouds are, so a burst can be traced (12,569 item clouds appeared within ten minutes of the
-- 08:09 load on 2026-12-22 and none after the next one): the three biggest heaps by kind and level, with a material.
local where={}
for _,f in ipairs(df.global.flows) do
 local tname=df.flow_type[f.type] or tostring(f.type)
 out.flow_types[tname]=(out.flow_types[tname] or 0)+1
 local wk=tname..'@'..f.pos.z local w=where[wk] if not w then w={type=tname,z=f.pos.z,elevation=f.pos.z+df.global.world.map.region_z-100,n=0,x=f.pos.x,y=f.pos.y,mat_type=f.mat_type,mat_index=f.mat_index} where[wk]=w end w.n=w.n+1
 if f.flags.DEAD then
  out.flows_dead=out.flows_dead+1
  if p.act then wake(f) end
 elseif LINGER_TYPES[tname] then
  if f.type==df.flow_type.Smoke then out.smoke_live=out.smoke_live+1 end
  local k=f.type..':'..f.pos.x..','..f.pos.y..','..f.pos.z
  local first=seen[k] or now
  keep[k]=first
  if now-first>=linger*1200 then
   out.flows_aged=out.flows_aged+1
   if f.type==df.flow_type.Smoke then out.smoke_aged=out.smoke_aged+1 end
   if p.act then f.flags.DEAD=true;wake(f) end
  end
 end
end
_G.dc_flow_seen=keep
if #df.global.flows>(p.where_from or 2000) then
 local list={} for _,w in pairs(where) do table.insert(list,w) end
 table.sort(list,function(a,b) return a.n>b.n end)
 out.flow_where={}
 for i=1,math.min(3,#list) do local w=list[i] local ok,mi=pcall(dfhack.matinfo.decode,w.mat_type,w.mat_index)
  w.material=ok and mi and mi:toString() or nil w.mat_type=nil w.mat_index=nil table.insert(out.flow_where,w) end
end
_G.dc_smoke_seen=nil
-- Bodies of anything but dwarves, out of coffins.
local DWARF=df.global.plotinfo.race_id
local usable={'plant','silk','leather','bone','shell','wood','soap','tooth','horn','pearl','skull','hair_wool','yarn'}
local function usable_piece(i)
 if i.corpse_flags.unbutchered then return true end
 for _,f in ipairs(usable) do if i.corpse_flags[f] then return true end end
 return false
end
local gone={}
local function wear(i)
 if i.flags.in_building or i.flags.dead_dwarf or i.flags.garbage_collect or i.flags.in_job then return end
 if i.race==DWARF then return end
 i.wear_timer=i.wear_timer+1
 if i.wear_timer>BODY_STEP then i.wear_timer=0;i.wear=i.wear+1 end
 out.bodies_worn=out.bodies_worn+1
 if i.wear>3 then gone[#gone+1]=i end
end
if p.act then
 for _,v in ipairs{df.global.world.items.other.CORPSE,df.global.world.items.other.REMAINS} do
  for _,i in ipairs(v) do pcall(wear,i) end end
 for _,i in ipairs(df.global.world.items.other.CORPSEPIECE) do
  if not usable_piece(i) then pcall(wear,i) end end
 for _,i in ipairs(gone) do if dfhack.items.remove(i) then out.bodies_gone=out.bodies_gone+1 end end
 -- 0.100.351: daily while the map is crowded (more than p.unit_cap units in the list the game walks every tick).
 if (p.months or 0)>=1 or #df.global.world.units.active>(p.unit_cap or 600) then
  local o,r=dfhack.run_command_silent('fix/dead-units','--active','-q')
  out.dead_units=tonumber((o or ''):match('(%d+)')) or 0
 end
end
-- 0.100.82 (owner 2026-12-12): no dwarf keeps the specialist lock ("only do assigned tasks"), which
-- stopped most of the fort from picking up building, hauling and other odd jobs.
out.specialists=0
if p.act then
 for _,u in ipairs(df.global.world.units.active) do
  -- 0.100.351: never the officers' lock (owner 2026-12-21 18:48: manager, bookkeeper and chief medical dwarf do no
  -- other work; the officers service sets it, and this pass took it off again every day).
  local officer=false
  pcall(function() for _,np in ipairs(dfhack.units.getNoblePositions(u) or {}) do local r=np.position.responsibilities
   if r.MANAGE_PRODUCTION or r.ACCOUNTING or r.HEALTH_MANAGEMENT then officer=true end end end)
  if dfhack.units.isCitizen(u) and u.flags4.only_do_assigned_jobs and not officer then
   u.flags4.only_do_assigned_jobs=false;out.specialists=out.specialists+1 end
 end
end
out.active_units=#df.global.world.units.active
out.flows=#df.global.flows
-- 0.100.362: the game's work-order check. At Brassvessels it stood still at 2 for a day and more with 0 of 51 orders
-- active (2026-12-21); after the reload of 2026-12-22 it ran again (0, 3, 6 within half a minute, 11 orders active).
out.manager_timer=df.global.plotinfo.manager_timer
local mo=df.global.world.manager_orders
out.orders=#(mo.all or mo)
print('CLEANUP_RESULT:'..json.encode(out))
