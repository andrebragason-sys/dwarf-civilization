-- Count brewable plants and, in mode "designate", mark up to p.count reachable
-- surface shrubs for gathering. `p` (save, site, mode, count) comes from Python.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local citizens=dfhack.units.getCitizens(true,true)
if #citizens==0 then print('HARVEST_RESULT:'..require('json').encode({status='no_citizens'})) return end
local anchor=citizens[1].pos
local plants=0
for _,i in ipairs(df.global.world.items.all) do
 local kind=df.item_type[i:getType()]
 if kind=='PLANT' or kind=='PLANT_GROWTH' then
  local f=i.flags
  if not (f.forbid or f.rotten or f.removed or f.garbage_collect or f.trader or f.dump or f.on_fire) then
   plants=plants+i:getStackSize()
  end
 end
end
local open,designated={},0
for z=anchor.z-1,anchor.z+1 do for x=anchor.x-40,anchor.x+40 do for y=anchor.y-40,anchor.y+40 do
 local q={x=x,y=y,z=z};local f,o=dfhack.maps.getTileFlags(q)
 local t=f and dfhack.maps.getTileType(q)
 if t and not f.hidden and f.flow_size==0 and o.building==0
  and df.tiletype.attrs[t].shape==df.tiletype_shape.SHRUB and dfhack.maps.canWalkBetween(anchor,q) then
  if f.dig==df.tile_dig_designation.No then
   table.insert(open,{q=q,d=math.abs(x-anchor.x)+math.abs(y-anchor.y)+10*math.abs(z-anchor.z)})
  else designated=designated+1 end
 end
end end end
table.sort(open,function(a,b) return a.d<b.d end)
local marked=0
if p.mode=='designate' then
 for i=1,math.min(p.count or 0,#open,200) do
  local q=open[i].q
  dfhack.maps.getTileFlags(q).dig=df.tile_dig_designation.Default
  dfhack.maps.getTileBlock(q).flags.designated=true
  marked=marked+1
 end
end
print('HARVEST_RESULT:'..require('json').encode({status='observed',plants=plants,designated=designated+marked,
 available=#open-marked,marked=marked,citizens=#citizens}))
