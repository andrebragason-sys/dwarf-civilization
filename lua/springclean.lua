-- Spring cleaning (0.100.310; owner 2026-12-21 10:07: "There is an obscene amount of corpses/skeletons and trash strewn
-- about the inside of the fortress, make sure we run a scan once a year (maybe spring cleaning like), to find and address
-- the issue"). Once a year, as a player sweeps the fort with the items screen:
--   counts what lies about under the roof (the dead of our people, other bodies and parts, remains, worn clothes), by
--   level; the bodies of our people are let be carried to their tombs (never dumped), and the graves still missing are
--   counted (our dead lying, less the coffins standing empty) so the rooms pass lays crypt halls for them;
--   every other body, part, remains and worn piece of clothing the dwarves can reach is marked for the garbage dump at
--   once (the refuse pass only marks 150 at a time). `p`: save, site, act.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local civ,race=df.global.plotinfo.civ_id,df.global.plotinfo.race_id
local out={counts={},levels={},marked=0,unforbidden=0,empty_coffins=0,graves_needed=0}
local function person(i)
 local ok,r=pcall(function()
  if i.race==race then return true end
  if i.hist_figure_id and i.hist_figure_id>=0 then
   local hf=df.historical_figure.find(i.hist_figure_id)
   local cr=df.creature_raw.find(i.race)
   return hf and hf.civ_id==civ and cr and cr.caste[0] and cr.caste[0].flags.CAN_LEARN or false
  end
  return false
 end)
 return not ok or r
end
local dumps={}
for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 if z.type==df.civzone_type.Dump or z.type==df.civzone_type.GarbageDump then table.insert(dumps,z) end
end
local function on_dump(x,y,z)
 for _,d in ipairs(dumps) do if z==d.z and x>=d.x1 and x<=d.x2 and y>=d.y1 and y<=d.y2 then return true end end
 return false
end
local home
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
 if f and not f.outside then home=u.pos;break end
end
for _,b in ipairs(df.global.world.buildings.other.COFFIN or {}) do
 local has=false
 for _,ci in ipairs(b.contained_items) do local t=df.item_type[ci.item:getType()] if t=='CORPSE' or t=='CORPSEPIECE' then has=true end end
 if not has then out.empty_coffins=out.empty_coffins+1 end
end
local CLOTHES={SHOES=true,GLOVES=true,PANTS=true,ARMOR=true,HELM=true}
local people=0
for _,i in ipairs(df.global.world.items.other.IN_PLAY) do
 local f=i.flags
 if f.on_ground and not (f.in_building or f.removed or f.in_job or f.in_inventory or f.trader or f.garbage_collect) then
  local t=df.item_type[i:getType()]
  local kind
  if t=='CORPSE' or t=='CORPSEPIECE' then kind=person(i) and 'our dead' or (t=='CORPSE' and 'other bodies' or 'other parts')
  elseif t=='REMAINS' then kind='remains'
  elseif CLOTHES[t] and (i.wear or 0)>=1 and not f.owned and not dfhack.items.getOwner(i) then kind='worn clothes' end
  if kind then
   local x,y,z=dfhack.items.getPosition(i)
   local tf=x and dfhack.maps.getTileFlags(x,y,z)
   if tf and not tf.hidden and not tf.outside and not on_dump(x,y,z) then
    out.counts[kind]=(out.counts[kind] or 0)+1
    local e=tostring(z+df.global.world.map.region_z-100)
    out.levels[e]=(out.levels[e] or 0)+1
    local reach=not home or dfhack.maps.canWalkBetween(home,xyz2pos(x,y,z))
    if kind=='our dead' then
     people=people+1
     if f.forbid and reach then if p.act then f.forbid=false end out.unforbidden=out.unforbidden+1 end
    elseif reach and #dumps>0 and not f.dump then
     if p.act then f.dump=true;f.forbid=false end
     out.marked=out.marked+1
    end
   end
  end
 end
end
out.graves_needed=math.max(0,people-out.empty_coffins)
out.dumps=#dumps
print('SPRING_RESULT:'..json.encode(out))
