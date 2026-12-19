-- The cavern as the dwarves have seen it (0.99.0). `p`: save, site, columns (the deep
-- shafts' columns: {x,y}), top (the level where the mine met it). Fair play: only
-- tiles the fort has revealed. Reports each level of the cavern seen (floor and
-- open tiles), its lowest floor, and for that floor the revealed floor tile
-- nearest each column (the way in at the cavern's ground).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={levels={},floor_z=nil,nearest={}}
local floors={}
local top=tonumber(p.top) or 200
for _,b in ipairs(df.global.world.map.map_blocks) do
 local z=b.map_pos.z
 if z<=top and z>=top-40 then
  for x=0,15 do for y=0,15 do
   local d=b.designation[x][y]
   if d.feature_global and not d.hidden then
    local sh=df.tiletype_shape[df.tiletype.attrs[b.tiletype[x][y]].shape]
    local r=out.levels[tostring(z)] or {floor=0,open=0}
    if sh=='FLOOR' then
     r.floor=r.floor+1
     floors[z]=floors[z] or {}
     local wx,wy=b.map_pos.x+x,b.map_pos.y+y
     local near=false
     for dx=-1,1 do for dy=-1,1 do local ff=dfhack.maps.getTileFlags(wx+dx,wy+dy,z) if ff and ff.flow_size>0 then near=true end end end
     table.insert(floors[z],{x=wx,y=wy,water=d.flow_size>0,wet_near=near})
    elseif sh=='EMPTY' or sh=='RAMP_TOP' then r.open=r.open+1 end
    out.levels[tostring(z)]=r
   end
  end end
 end
end
-- 0.100.242: the ground floor is the lowest level with dry floor to stand on (twenty tiles at least). Brassvessels'
-- lowest cavern level (z119) is a lake bed, every one of its 566 floor tiles under water, so no shaft was ever offered a
-- way in and the passage for the monster slayers was never dug.
local DRY_MIN=tonumber(p.dry_min) or 20
for z,list in pairs(floors) do
 local dry=0 for _,f in ipairs(list) do if not f.water then dry=dry+1 end end
 local r=out.levels[tostring(z)] if r then r.dry=dry end
 -- and mostly dry: z120 there had 59 dry tiles among 2222 under water, and a way in beside a lake would let it into
 -- the fort (owner, 2026-12-14: never dig into a lake or other body of water).
 if dry>=DRY_MIN and dry*2>=#list and (not out.floor_z or z<out.floor_z) then out.floor_z=z end
end
if out.floor_z then
 for i,c in ipairs(p.columns or {}) do
  local best,bd
  for _,f in ipairs(floors[out.floor_z]) do
   if not f.water and not f.wet_near then
    local d=math.abs(f.x-c.x)+math.abs(f.y-c.y)
    if not bd or d<bd then best,bd=f,d end
   end
  end
  out.nearest[i]=best and {x=best.x,y=best.y,distance=bd} or false
 end
 out.floor_tiles=#floors[out.floor_z]
end
print('CAVERN_RESULT:'..json.encode(out))
