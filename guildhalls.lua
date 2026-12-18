-- Guildhalls for the guilds the fort granted one (0.100.219). An accepted guildhall petition is an agreement the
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
  rec.result=(loc and profession_of(loc)==h.profession) and 'stands' or 'another location'
 else
  if zone then dfhack.buildings.deconstruct(zone) rec.replaced=true end
  local ok,err=pcall(quickfort.apply_blueprint,{mode='zone',data=('m{location=guildhall profession=%s}(%dx%d)'):format(h.profession,h.w,h.h),
                                                 pos=xyz2pos(h.x,h.y,h.z)})
  rec.result=ok and 'zoned' or ('failed: '..tostring(err):sub(1,120))
  for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
   if b.z==h.z and b.x1==h.x and b.y1==h.y and b:getSubtype()==df.civzone_type.MeetingHall then
    rec.zone=b.id rec.location=b.location_id local loc=location(b.location_id) rec.location_profession=loc and profession_of(loc)
   end
  end
 end
 table.insert(out.halls,rec)
end
print('GUILDHALLS_RESULT:'..json.encode(out))
