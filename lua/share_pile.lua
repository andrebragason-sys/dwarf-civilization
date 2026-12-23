-- 0.100.442: a roomy stockpile takes the kinds of goods that have none, as a player would tick another box in its settings.
-- At Hallcages the armour room held nine things on ninety tiles, while weapons, bolts, gems, cloth and sheets lay about with
-- no pile to go to. `p`: save, site, kinds (settings flag -> name of DFHack's category), may (the kinds that may share),
-- least (free tiles). Result: shared {kind: pile number}.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local may={} for _,k in ipairs(p.may) do may[k]=true end
local best,room
for _,s in ipairs(df.global.world.buildings.other.STOCKPILE) do
 local fit,any=true,false
 for k,v in pairs(s.settings.flags) do if v==true then any=true if not may[tostring(k)] then fit=false end end end
 if fit and any then
  local n,free=0,0
  for x=s.x1,s.x2 do for y=s.y1,s.y2 do if dfhack.buildings.containsTile(s,x,y) then
   n=n+1
   local b=dfhack.maps.getTileBlock(x,y,s.z)
   if b and not b.occupancy[x%16][y%16].item then free=free+1 end
  end end end
  if free>=p.least and free*2>=n and (not room or free>room) then best,room=s,free end
 end
end
local out={shared={},free=room}
if best then
 for kind,cat in pairs(p.kinds) do
  dfhack.run_command_silent('stockpiles','import','-s',tostring(best.id),'-m','enable','library/'..cat)
  if best.settings.flags[kind] then out.shared[kind]=best.stockpile_number end
 end
end
print('SHARE_RESULT:'..json.encode(out))
