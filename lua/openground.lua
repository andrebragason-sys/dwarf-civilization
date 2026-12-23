-- The tiles of each level in p.zs where no hall may be joined (0.100.465): what the dwarves have seen there that is open, holds water,
-- magma or an aquifer, or lies right under a known aquifer or pool. Unseen tiles count as rock. As runs along y: {z: [[x,y1,y2],...]}.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json') local out={levels={}}
local mx,my=dfhack.maps.getTileSize()
local function wet(d) return d.water_table or d.flow_size>0 end
for _,z in ipairs(p.zs) do local runs={}
 for bx=0,mx-1,16 do
  local col,up={},{} for by=0,my-1,16 do col[by]=dfhack.maps.getTileBlock(bx,by,z) up[by]=dfhack.maps.getTileBlock(bx,by,z+1) end
  for i=0,15 do local from
   for y=0,my-1 do local by,j=y-y%16,y%16 local b,u=col[by],up[by] local bad=false
    if b then local d=b.designation[i][j] if not d.hidden then local a=df.tiletype.attrs[b.tiletype[i][j]] bad=wet(d) or df.tiletype_shape[a.shape]~='WALL' end end
    if not bad and u then local d=u.designation[i][j] if not d.hidden and wet(d) then bad=true end end
    if bad then from=from or y elseif from then runs[#runs+1]={bx+i,from,y-1} from=nil end end
   if from then runs[#runs+1]={bx+i,from,my-1} end
  end end
 out.levels[tostring(z)]=runs
end
print('OPENGROUND_RESULT:'..json.encode(out))
