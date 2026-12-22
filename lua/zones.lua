-- No zone lies on another (0.100.422; the owner, 2026-12-22 22:39: "make sure we never overlap any zones on top of each other, they
-- should always go to a new room when another is needed"). Every pair of zones that share a tile is found. The one that belongs there
-- least gives way: a barracks laid over the great hall, a training ground over the barracks. It is taken away once a zone of its
-- kind stands on ground of its own; until then the harness digs a room for it (`waiting`). `p`: save, site, act.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={zones=0,overlaps={},waiting={},removed={}}
local RANK={AnimalTraining=1,Barracks=2,ArcheryRange=2,Dump=3,Pond=3,WaterSource=3,FishingArea=3,ClayCollection=3,SandCollection=3,PlantGathering=3,Pen=3,Dormitory=4}
local ROOM={Barracks=true,AnimalTraining=true}   -- kinds that get a room of their own dug for them
local L={}
for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do L[#L+1]={z=z,k=df.civzone_type[z:getSubtype()] or '?'} end
out.zones=#L
local by={} for _,e in ipairs(L) do by[e.z.z]=by[e.z.z] or {} table.insert(by[e.z.z],e) end
local function rank(e) return e.z.location_id>=0 and 9 or RANK[e.k] or 6 end
local losers={}
for _,g in pairs(by) do for i=1,#g do for j=i+1,#g do local a,b=g[i],g[j]
 if a.z.x1<=b.z.x2 and b.z.x1<=a.z.x2 and a.z.y1<=b.z.y2 and b.z.y1<=a.z.y2 then
  local lose,keep=a,b
  if rank(a)>rank(b) or (rank(a)==rank(b) and a.z.id<b.z.id) then lose,keep=b,a end
  a.over=true b.over=true losers[lose]=keep
  out.overlaps[#out.overlaps+1]={what=lose.k,on=keep.k,x=lose.z.x1,y=lose.z.y1,z=lose.z.z}
 end
end end end
local own={} for _,e in ipairs(L) do if not losers[e] then own[e.k]=(own[e.k] or 0)+1 end end
for e in pairs(losers) do
 if ROOM[e.k] and not own[e.k] then out.waiting[e.k]=(out.waiting[e.k] or 0)+1
 elseif p.act then
  local squads={} for _,i in ipairs(e.z.squad_room_info) do squads[#squads+1]=i.squad_id end
  for _,sid in ipairs(squads) do pcall(dfhack.military.updateRoomAssignments,sid,e.z.id,{train=false}) end
  if dfhack.buildings.deconstruct(e.z) then out.removed[#out.removed+1]=e.k end
 end
end
print('ZONES_RESULT:'..json.encode(out))
