-- The first dormitory and offices given up (0.100.416; owner 2026-12-22 21:15: "make sure to disband the initial dormitory and offices
-- when we've built replacements in the main fort"). `p`: save, site, act, top (the main fortress's highest level), dorm, offices.
-- Dormitories above it: with `dorm`, the zone goes and the beds are taken down for use elsewhere, those nobody sleeps in first.
-- Offices above it: a holder moves to a furnished office below that nobody holds; with every officer housed below, the old ones go.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={officers=0,below=0,moved={},old_offices=0,old_dorms=0,beds_left=0,taken_down=0}
local T,Z=df.building_type,df.civzone_type
local function inside(z,kinds)
 local l,seen={},{}
 for x=z.x1,z.x2 do for y=z.y1,z.y2 do local b=dfhack.buildings.findAtTile(x,y,z.z) if b and kinds[b:getType()] and not seen[b.id] then seen[b.id]=true l[#l+1]=b end end end
 return l
end
local function going(b) for _,j in ipairs(b.jobs) do if j.job_type==df.job_type.DestroyBuilding then return true end end return false end
local slept={}
for _,u in ipairs(df.global.world.units.active) do local j=u.job.current_job if j and j.job_type==df.job_type.Sleep then slept[u.pos.x..','..u.pos.y..','..u.pos.z]=true end end
local old_offices,free={},{}
local has={}
for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 local k=z:getSubtype()
 if k==Z.Office then
  local u=z.assigned_unit_id>=0 and df.unit.find(z.assigned_unit_id) or nil
  if u and not dfhack.units.isAlive(u) then u=nil end
  if z.z>p.top then old_offices[#old_offices+1]={z=z,u=u}
  elseif u then has[u.id]=true
  elseif z.assigned_unit_id<0 and #inside(z,{[T.Chair]=true})>0 then free[#free+1]=z end
 end
end
local officers={}
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do if #(dfhack.units.getNoblePositions(u) or {})>0 then officers[#officers+1]=u end end
out.officers=#officers
for _,o in ipairs(old_offices) do
 if o.u and not has[o.u.id] and #free>0 and p.act then
  local z=table.remove(free,1)
  if pcall(dfhack.buildings.setOwner,z,o.u) then has[o.u.id]=true pcall(dfhack.buildings.setOwner,o.z,nil) out.moved[#out.moved+1]=dfhack.df2utf(dfhack.units.getReadableName(o.u)) o.u=nil end
 end
end
for _,u in ipairs(officers) do if has[u.id] then out.below=out.below+1 end end
out.free_below=#free
local function take_down(b) if not going(b) and p.act and dfhack.buildings.deconstruct(b) then out.taken_down=out.taken_down+1 end end
-- An old office goes once its holder sits below; nobody is left without one for it.
for _,o in ipairs(old_offices) do
 if p.offices and not (o.u and not has[o.u.id]) then
  for _,b in ipairs(inside(o.z,{[T.Table]=true,[T.Chair]=true,[T.Box]=true,[T.Cabinet]=true})) do take_down(b) end
  if p.act then pcall(dfhack.buildings.deconstruct,o.z) end
 else out.old_offices=out.old_offices+1 end
end
local dorms={}
for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do if z:getSubtype()==Z.Dormitory and z.z>p.top then dorms[#dorms+1]=z end end
for _,z in ipairs(dorms) do
 local beds=inside(z,{[T.Bed]=true})
 local held=0
 if p.dorm then
  for _,b in ipairs(beds) do if slept[b.centerx..','..b.centery..','..b.z] then held=held+1 else take_down(b) end end
  if held==0 then for _,b in ipairs(inside(z,{[T.Box]=true,[T.Cabinet]=true})) do take_down(b) end if p.act then pcall(dfhack.buildings.deconstruct,z) end end
 else held=#beds end
 out.beds_left=out.beds_left+held
 if held>0 or not p.dorm then out.old_dorms=out.old_dorms+1 end
end
print('RETIRE_RESULT:'..json.encode(out))
