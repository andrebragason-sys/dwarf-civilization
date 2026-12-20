-- Guildhalls (0.100.219) and temples (0.100.222) for the guilds and faiths the fort granted one. An accepted guildhall petition is an agreement the
-- fort must keep: a hall zoned as a guildhall of that trade. At Brassvessels four were granted (miners twice, rangers,
-- farmers) and none stood, while six finished halls stood zoned as plain meeting halls or not at all. `p.halls`:
-- [{profession, x, y, z, w, h}] (a room's inside). A meeting-hall zone there without the location is replaced by one
-- carrying it (quickfort `m{location=guildhall profession=...}`); a hall already right is left alone.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local quickfort=reqscript('quickfort')
local site=df.world_site.find(df.global.plotinfo.site_id)
local function location(id) for _,b in ipairs(site.buildings) do if b.id==id then return b end end end
local function profession_of(loc) local pr pcall(function() pr=df.profession[loc.contents.profession] end) return pr end
local out={halls={}}
for _,h in ipairs(p.halls or {}) do
 local rec={profession=h.profession,x=h.x,y=h.y,z=h.z}
 local zone
 for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
  if b.z==h.z and b.x1==h.x and b.y1==h.y and b:getSubtype()==df.civzone_type.MeetingHall then zone=b end
 end
 if zone and zone.location_id>=0 then
  local loc=location(zone.location_id)
  local dt,did=h.profession:match('^TEMPLE:(%-?%d+):(%-?%d+)$')
  local right=loc and (dt and (function() local d=-1 pcall(function() d=loc.deity_data.Deity end) return d==tonumber(did) end)()
                           or profession_of(loc)==h.profession)
  rec.result=right and 'stands' or 'another location'
 else
  if zone then dfhack.buildings.deconstruct(zone) rec.replaced=true end
  local dt,did=h.profession:match('^TEMPLE:(%-?%d+):(%-?%d+)$')
  local code=dt and 'm{location=temple}' or ('m{location=guildhall profession=%s}'):format(h.profession)
  local ok,err=pcall(quickfort.apply_blueprint,{mode='zone',data=('%s(%dx%d)'):format(code,h.w,h.h),pos=xyz2pos(h.x,h.y,h.z)})
  -- 0.100.222: a temple is dedicated to the religion or god that asked, as a player chooses in the location's menu.
  if ok and dt then
   for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
    if b.z==h.z and b.x1==h.x and b.y1==h.y and b:getSubtype()==df.civzone_type.MeetingHall and b.location_id>=0 then
     local loc=location(b.location_id)
     if loc then pcall(function() loc.deity_type=tonumber(dt) loc.deity_data.Deity=tonumber(did) end) rec.dedicated=tonumber(did) end
    end
   end
  end
  rec.result=ok and 'zoned' or ('failed: '..tostring(err):sub(1,120))
  for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
   if b.z==h.z and b.x1==h.x and b.y1==h.y and b:getSubtype()==df.civzone_type.MeetingHall then
    rec.zone=b.id rec.location=b.location_id local loc=location(b.location_id) rec.location_profession=loc and profession_of(loc)
   end
  end
 end
 table.insert(out.halls,rec)
end
-- 0.100.226: a temple to no god dedicated to the religion or god granted one, when no hall was free.
out.dedicated={}
for _,t in ipairs(p.dedicate or {}) do
 local loc=location(t.loc)
 local rec={loc=t.loc,key=t.key}
 if loc and df.abstract_building_type[loc:getType()]=='TEMPLE' then
  local d=-1 pcall(function() d=loc.deity_data.Deity end)
  if d<0 or d==t.id then
   local ok=pcall(function() loc.deity_type=t.dt loc.deity_data.Deity=t.id end)
   rec.result=ok and 'dedicated' or 'failed'
  else rec.result='taken' end
 else rec.result='no temple' end
 table.insert(out.dedicated,rec)
end
print('GUILDHALLS_RESULT:'..json.encode(out))
