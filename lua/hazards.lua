-- Where a floor of layouts may not go (0.100.357; floor grid step 2a, claude/floor-grid-plan.md). For each z in p.zs, the
-- 16x16 map blocks holding any known tile that is aquifer, water or magma, or already open (dug rooms and corridors, a
-- cave, the lake bed). Hidden tiles are never looked into: they count as rock, as fair play wants (they may be dug blind).
-- `p`: save, site, zs. Result: {z: {blocks = [[bx, by], ...], tiles = n}}, map size.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local mx,my=dfhack.maps.getTileSize()
local out={size={mx,my},levels={}}
for _,z in ipairs(p.zs or {}) do
 local lv={blocks={},tiles=0}
 for bx=0,math.floor((mx-1)/16) do for by=0,math.floor((my-1)/16) do
  local block=dfhack.maps.getTileBlock(bx*16,by*16,z)
  local bad=0
  if block then
   for i=0,15 do for j=0,15 do
    local d=block.designation[i][j]
    if not d.hidden then
     local tt=block.tiletype[i][j]
     local a=df.tiletype.attrs[tt]
     local sh=a and df.tiletype_shape[a.shape] or 'NONE'
     if d.water_table or d.flow_size>0 or (sh~='WALL' and sh~='NONE') then bad=bad+1 end
    end
   end end
  end
  if bad>0 then table.insert(lv.blocks,{bx,by});lv.tiles=lv.tiles+bad end
 end end
 out.levels[tostring(z)]=lv
end
print('HAZARDS_RESULT:'..json.encode(out))
