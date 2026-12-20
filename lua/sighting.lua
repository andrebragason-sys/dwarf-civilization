-- Who saw what (0.99.3; the owner: "the snatcher messages are getting a bit repetitive,
-- surely someone must have seen something?"). `p`: save, site, known (unit ids already
-- recorded). Fair play: only creatures the fort can see (not hidden, on a revealed tile).
-- Returns every hostile creature in sight (name, kind, where, and the dwarves nearest it:
-- those who would have seen it), and what became of each known one: still here, gone
-- from the map, or dead (and by whose hand, when the record says).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={seen={},known={}}
local function name(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end
local function visible(u)
 if dfhack.units.isHidden(u) then return false end
 local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
 return f and not f.hidden
end
local citizens=dfhack.units.getCitizens(true,true)
local function witnesses(pos)
 local near={}
 for _,c in ipairs(citizens) do
  local dz=math.abs(c.pos.z-pos.z)
  if dz<=1 then
   local d=math.max(math.abs(c.pos.x-pos.x),math.abs(c.pos.y-pos.y))+dz*5
   if d<=20 then table.insert(near,{d=d,name=name(c),child=dfhack.units.isChild(c) or dfhack.units.isBaby(c)}) end
  end
 end
 table.sort(near,function(a,b) return a.d<b.d end)
 local list={}
 for i=1,math.min(3,#near) do list[i]={name=near[i].name,distance=near[i].d,child=near[i].child} end
 return list,#near
end
local function hostile(u)
 if dfhack.units.isCitizen(u) or dfhack.units.isFortControlled(u) then return nil end
 if dfhack.units.isGreatDanger(u) then return 'great beast' end
 if dfhack.units.isInvader(u) then return 'invader' end
 if dfhack.units.isUndead(u) then return 'undead' end
 local ok,danger=pcall(dfhack.units.isDanger,u)
 if ok and danger then return 'night creature' end
 return nil
end
for _,u in ipairs(df.global.world.units.active) do
 if dfhack.units.isActive(u) and dfhack.units.isAlive(u) and not u.flags1.caged then
  local kind=hostile(u)
  if kind and visible(u) and #out.seen<40 then
   local w,count=witnesses(u.pos)
   local carrying
   for _,inv in ipairs(u.inventory) do
    if inv.item and inv.item:getType()==df.item_type.CORPSE then carrying='a body' end
   end
   table.insert(out.seen,{id=u.id,name=name(u),kind=kind,race=dfhack.df2utf(dfhack.units.getRaceReadableName(u) or ''),
    profession=dfhack.units.getProfessionName(u),pos={x=u.pos.x,y=u.pos.y,z=u.pos.z},witnesses=w,near=count,
    carrying=carrying})
  end
 end
end
-- What became of the creatures seen before.
local killers={}
pcall(function()
 local all=df.global.world.incidents.all
 for i=#all-1,math.max(0,#all-600),-1 do
  local inc=all[i]
  if inc.type==df.incident_type.Death and inc.victim>=0 then killers[inc.victim]=inc.criminal end
 end
end)
for _,id in ipairs(p.known or {}) do
 local u=df.unit.find(id)
 local rec={id=id}
 if not u then rec.state='gone'
 elseif not dfhack.units.isAlive(u) then
  rec.state='dead'
  local k=killers[id] and df.unit.find(killers[id])
  if k then rec.killer=name(k);rec.killer_ours=dfhack.units.isCitizen(k) end
 elseif not dfhack.units.isActive(u) then rec.state='gone'
 elseif u.flags1.caged then rec.state='caged'
 elseif visible(u) then rec.state='here'
 else rec.state='unseen' end
 table.insert(out.known,rec)
end
print('SIGHTING_RESULT:'..json.encode(out))
