-- Bedrooms for the living (0.79.0). `p`: save, site, act.
-- A bedroom whose owner is dead, or has left the fort, is freed; then each
-- citizen without a bedroom (or a married couple's shared one) is given a free
-- one: the single-bed rooms to anyone, the larger rooms (the rulers' rooms) only
-- to a noble or office holder. In 260, twelve rooms were held by the dead and
-- the departed while eighteen citizens slept in dormitories.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={freed={},given={},rooms=0,free=0,without=0}
local citizens=dfhack.units.getCitizens(true,true)
local is_citizen,owns={},{}
for _,u in ipairs(citizens) do is_citizen[u.id]=true end
local function name(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end
local function set_owner(z,u)
 local ok=pcall(dfhack.buildings.setOwner,z,u)
 if not ok then
  ok=pcall(function() z.assigned_unit_id=u and u.id or -1 end)
 end
 return ok
end
local PLAIN=16
local free_small,free_large={},{}
local owned_by={}
for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 if z.type==df.civzone_type.Bedroom then
  out.rooms=out.rooms+1
  -- 0.100.419: a ruler's room is one of more than sixteen tiles. The main fortress's plain bedrooms are three by three, and as
  -- 'large' rooms they were kept for nobles: thirty-four stood empty while eight newcomers slept on the floor.
  local large=(z.x2-z.x1+1)*(z.y2-z.y1+1)>PLAIN
  local owner=z.assigned_unit_id>=0 and df.unit.find(z.assigned_unit_id) or nil
  if z.assigned_unit_id>=0 and not is_citizen[z.assigned_unit_id] then
   local gone=not owner or dfhack.units.isDead(owner) or not dfhack.units.isActive(owner)
   if gone then
    if p.act and set_owner(z,nil) then
     table.insert(out.freed,owner and name(owner) or 'someone long gone')
     owner=nil
    end
   end
  end
  if owner and is_citizen[owner.id] then owns[owner.id]=true;owned_by[owner.id]={z=z,large=large}
  elseif not owner and (not p.act or z.assigned_unit_id<0) then
   table.insert(large and free_large or free_small,z)
  end
 end
end
-- 0.100.283: one bedroom a dwarf. A noble given a suite (the rulers' rooms, 7x7, fortress_rooms.assign_suites) kept
-- the old 3x3 bedroom too (owner, 2026-12-20: "Make sure the nobles aren't assigned to old bedrooms once the new suites
-- are built"). Once the largest bedroom a dwarf owns has a bed built in it, every other bedroom they own is freed.
out.released={}
do
 local by_owner={}
 for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
  if z.type==df.civzone_type.Bedroom and z.assigned_unit_id>=0 and is_citizen[z.assigned_unit_id] then
   local l=by_owner[z.assigned_unit_id] or {}
   l[#l+1]=z
   by_owner[z.assigned_unit_id]=l
  end
 end
 local function area(z) return (z.x2-z.x1+1)*(z.y2-z.y1+1) end
 local function has_bed(z)
  for _,b in ipairs(df.global.world.buildings.other.BED) do
   if b.z==z.z and b.centerx>=z.x1 and b.centerx<=z.x2 and b.centery>=z.y1 and b.centery<=z.y2
     and b:getBuildStage()==b:getMaxBuildStage() then return true end
  end
  return false
 end
 for id,l in pairs(by_owner) do
  if #l>1 then
   table.sort(l,function(a,b) return area(a)>area(b) end)
   if has_bed(l[1]) then
    local u=df.unit.find(id)
    for i=2,#l do
     if p.act and set_owner(l[i],nil) then
      table.insert(area(l[i])>PLAIN and free_large or free_small,l[i])
      table.insert(out.released,(u and name(u) or tostring(id))..' left a bedroom at '..l[i].x1..','..l[i].y1..','..l[i].z)
     end
    end
    owned_by[id]={z=l[1],large=area(l[1])>PLAIN}
   end
  end
 end
end
local function spouse_owns(u)
 local ok,id=pcall(function() return u.relationship_ids.Spouse end)
 return ok and id and id>=0 and owns[id]
end
local function noble(u) return #(dfhack.units.getNoblePositions(u) or {})>0 end
-- The rulers' rooms for the rulers (0.100.0; the owner: "extra nice bedrooms, probably
-- for leadership, that have no dwarves assigned to them"): a noble or office holder in a
-- plain room moves into a free ruler's room, and the plain room is free for another.
out.moved={}
for _,u in ipairs(citizens) do
 local o=owned_by[u.id]
 if noble(u) and o and not o.large and #free_large>0 and p.act then
  local z=table.remove(free_large,1)
  if set_owner(z,u) then
   if set_owner(o.z,nil) then table.insert(free_small,o.z) end
   owned_by[u.id]={z=z,large=true}
   table.insert(out.moved,name(u))
  end
 end
end
for _,u in ipairs(citizens) do
 if not owns[u.id] and not spouse_owns(u) and dfhack.units.isAdult(u) then
  out.without=out.without+1
  local pool=(noble(u) and #free_large>0) and free_large or free_small
  local z=table.remove(pool,1)
  if z and p.act and set_owner(z,u) then
   owns[u.id]=true
   table.insert(out.given,name(u))
  end
 end
end
out.free=#free_small+#free_large
-- 0.100.403: a furnished office that nobody holds goes to the officer without one, the head of the fort first: he receives the
-- envoys there. Hallcages' two offices stood empty while its leader met the liaison in a bedroom.
do
 local RANK={MONARCH=1,DUKE=2,COUNT=3,BARON=4,MAYOR=5,EXPEDITION_LEADER=6,MANAGER=7,BOOKKEEPER=8,SHERIFF=9,CAPTAIN_OF_THE_GUARD=9,MILITIA_COMMANDER=10,BROKER=11,CHIEF_MEDICAL_DWARF=12}
 local empty,has={},{}
 for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do if z:getSubtype()==df.civzone_type.Office then
  local u=z.assigned_unit_id>=0 and df.unit.find(z.assigned_unit_id)
  if u and dfhack.units.isAlive(u) then has[u.id]=true
  elseif z.assigned_unit_id<0 then
   local chair=false for x=z.x1,z.x2 do for y=z.y1,z.y2 do local b=dfhack.buildings.findAtTile(x,y,z.z) if b and b:getType()==df.building_type.Chair then chair=true end end end
   if chair then empty[#empty+1]=z end end
 end end
 local want={}
 for _,u in ipairs(citizens) do if not has[u.id] then local best
  for _,q in ipairs(dfhack.units.getNoblePositions(u) or {}) do local r=RANK[q.position.code] if r and (not best or r<best) then best=r end end
  if best then want[#want+1]={u=u,r=best} end end end
 table.sort(want,function(a,b) return a.r<b.r end)
 out.offices={}
 for _,w in ipairs(want) do local z=table.remove(empty,1) if not z then break end
  if p.act and set_owner(z,w.u) then out.offices[#out.offices+1]=name(w.u) end end
end
print('HOUSING_RESULT:'..json.encode(out))
