-- How full the stores are, by kind (0.100.344). For every stockpile, the kinds it takes (its settings' flags) and its
-- tiles, free or holding something. A kind whose piles are all but full, or that no pile takes, leaves the haulers idle:
-- in 283 Brassvessels had 152 of 162 dwarves standing about, no store jobs at all, while its food, furniture, finished
-- goods, leather and bar piles were full to the last tile. `p`: save, site. Result: kinds {kind: {piles, tiles, free}}.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={kinds={},piles=0}
for _,s in ipairs(df.global.world.buildings.other.STOCKPILE) do
 out.piles=out.piles+1
 local tiles,free=0,0
 for x=s.x1,s.x2 do for y=s.y1,s.y2 do
  if dfhack.buildings.containsTile(s,x,y) then
   tiles=tiles+1
   local b=dfhack.maps.getTileBlock(x,y,s.z)
   if b and not b.occupancy[x%16][y%16].item then free=free+1 end
  end
 end end
 -- 0.100.345: a corner of four tiles or fewer (a dining room's meal and drink corners, the soap maker's lye corner) is
 -- no store: the dining corners' free tiles hid that the food stores were full.
 for k,v in pairs(s.settings.flags) do
  if v==true and tiles>=5 then
   local e=out.kinds[k] or {piles=0,tiles=0,free=0}
   e.piles=e.piles+1;e.tiles=e.tiles+tiles;e.free=e.free+free
   out.kinds[k]=e
  end
 end
end
print('STORAGE_RESULT:'..json.encode(out))
