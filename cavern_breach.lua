-- Cavern breaches (0.100.268). The cavern is shut (fortress_deep.CAVERN_SHUT): four forgotten beasts came up into
-- Brassvessels in years 275-276. Digging (search grids, shafts, veins) can still break into a cavern unseen: a
-- corridor at 169,170 on level -46 ran into a second cavern. This finds, from revealed cavern ground that the fort's
-- citizens can walk to, the first tiles of the fort on the way in, and orders a stone-block wall on each (doors and
-- stairs of the fort's seals are left to defence.lua). Nothing is walled while a citizen stands on cavern ground (they
-- would be shut out; fortress_trapped lets them in first). `p`: save, site, act, home ({x,y,z}: a tile of the fort).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={breaches={},walled=0,status='sealed'}
local home=p.home and xyz2pos(p.home.x,p.home.y,p.home.z)
local G=home and dfhack.maps.getWalkableGroup(home) or 0
if G==0 then out.status='no home' print('CAVERN_BREACH_RESULT:'..json.encode(out)) return end
-- 0.100.276: loose items lying on revealed cavern ground are forbidden, so no hauler or workshop job sends a dwarf out
-- into the cavern (year 277: with the seal open to let shut-out dwarves home, carpenters fetched wood, haulers barrels
-- and peasants webs from the cavern, and the wall could not go back up behind them).
if p.act then
 for _,i in ipairs(df.global.world.items.other.IN_PLAY) do
  local fl=i.flags
  if fl.on_ground and not fl.forbid and not fl.in_job and not fl.in_building and not fl.construction then
   local f=dfhack.maps.getTileFlags(i.pos.x,i.pos.y,i.pos.z)
   if f and f.feature_global and not f.hidden then fl.forbid=true;out.forbidden=(out.forbidden or 0)+1 end
  end
 end
end
-- A citizen on cavern ground: wait.
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
 if f and f.feature_global and not p.dry then out.status='a citizen is in the cavern' print('CAVERN_BREACH_RESULT:'..json.encode(out)) return end
end
-- Starting points: revealed cavern floor in the fort's walkable group (sampled every fourth tile).
local starts={}
local mx,my,mz=dfhack.maps.getTileSize()
for z=0,mz-1,1 do
 for x=0,mx-1,4 do for y=0,my-1,4 do
  local f=dfhack.maps.getTileFlags(x,y,z)
  if f and f.feature_global and not f.hidden and dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==G then
   starts[#starts+1]={x,y,z} if #starts>=40 then break end
  end
 end if #starts>=40 then break end end
 if #starts>=40 then break end
end
if #starts==0 then print('CAVERN_BREACH_RESULT:'..json.encode(out)) return end
out.status='open'
local function k(x,y,z) return x..','..y..','..z end
local seen,q,head={},{},1
for _,s in ipairs(starts) do q[#q+1]=s seen[k(s[1],s[2],s[3])]=true end
local entries={}
while head<=#q and #q<300000 do
 local c=q[head] head=head+1
 for dz=-1,1 do for dx=-1,1 do for dy=-1,1 do
  local x,y,z=c[1]+dx,c[2]+dy,c[3]+dz
  local key=k(x,y,z)
  if not seen[key] then seen[key]=true
   if dfhack.maps.isValidTilePos(x,y,z) and dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==G then
    local f=dfhack.maps.getTileFlags(x,y,z)
    if not f.feature_global and not f.outside then entries[#entries+1]={x,y,z}
    elseif not f.outside then q[#q+1]={x,y,z} end
   end
  end
 end end end
end
for _,e in ipairs(entries) do
 local x,y,z=e[1],e[2],e[3]
 local tt=dfhack.maps.getTileType(x,y,z)
 local shape=tt and df.tiletype_shape[df.tiletype.attrs[tt].shape] or ''
 local b=dfhack.buildings.findAtTile(xyz2pos(x,y,z))
 local rec={x=x,y=y,z=z,shape=shape}
 if b then rec.state='building there: '..df.building_type[b:getType()]
 elseif shape=='WALL' then rec.state='wall'
 elseif p.act then
  local ok=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Construction,subtype=df.construction_type.Wall,
    pos=xyz2pos(x,y,z),filters={{item_type=df.item_type.BLOCKS,vector_id=df.job_item_vector_id.BLOCKS,quantity=1}}})
  rec.state=ok and 'wall ordered' or 'could not order'
  if ok then out.walled=out.walled+1 end
 else rec.state='would wall' end
 if #out.breaches<20 then out.breaches[#out.breaches+1]=rec end
end
print('CAVERN_BREACH_RESULT:'..json.encode(out))
