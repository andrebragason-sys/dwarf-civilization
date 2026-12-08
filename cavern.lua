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
     table.insert(floors[z],{x=b.map_pos.x+x,y=b.map_pos.y+y,water=d.flow_size>0})
    elseif sh=='EMPTY' or sh=='RAMP_TOP' then r.open=r.open+1 end
    out.levels[tostring(z)]=r
   end
  end end
 end
end
for z,_ in pairs(floors) do if not out.floor_z or z<out.floor_z then out.floor_z=z end end
if out.floor_z then
 for i,c in ipairs(p.columns or {}) do
  local best,bd
  for _,f in ipairs(floors[out.floor_z]) do
   if not f.water then
    local d=math.abs(f.x-c.x)+math.abs(f.y-c.y)
    if not bd or d<bd then best,bd=f,d end
   end
  end
  out.nearest[i]=best and {x=best.x,y=best.y,distance=bd} or false
 end
 out.floor_tiles=#floors[out.floor_z]
end
print('CAVERN_RESULT:'..json.encode(out))
