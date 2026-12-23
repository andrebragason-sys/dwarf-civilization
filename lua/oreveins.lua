-- Ore and coal in the walls of old workings (0.100.452). `p`: save, site, mode, z1, z2, tiles.
--  'look': every tile of ore or coal the dwarves can see and walk up to on Elevations z1..z2, dry on every side they can see.
--  'mark': the tiles given ('x,y,z') are marked for digging, each looked at again first.
-- Fair play: a hidden tile is never looked at, and never named.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local out={found={},marked=0,waiting=0}
local home for _,u in ipairs(dfhack.units.getCitizens(true)) do local g=dfhack.maps.getWalkableGroup(u.pos) if g>0 then home=g break end end
local want=nil
if p.mode=='mark' then want={} for _,k in ipairs(p.tiles) do want[k]=true end end
local shapes=df.tiletype_shape
local function fit(x,y,z)
 local beside=false
 for dz=-1,1 do for dx=-1,1 do for dy=-1,1 do
  local f=dfhack.maps.getTileFlags(x+dx,y+dy,z+dz)
  if f and not f.hidden then
   if f.flow_size>0 or f.water_table then return false end
   if dz==0 and not beside and dfhack.maps.getWalkableGroup{x=x+dx,y=y+dy,z=z}==home then beside=true end
  end
 end end end
 return beside
end
for _,b in ipairs(df.global.world.map.map_blocks) do
 local z=b.map_pos.z
 if z>=p.z1 and z<=p.z2 then
  for _,e in ipairs(b.block_events) do
   if df.block_square_event_mineralst:is_instance(e) then
    local r=df.inorganic_raw.find(e.inorganic_mat)
    if r and (#r.metal_ore.mat_index>0 or r.id=='COAL_BITUMINOUS' or r.id=='LIGNITE') and r.id~='RAW_ADAMANTINE' then
     for y=0,15 do for x=0,15 do
      if (e.tile_bitmask.bits[y]>>x)&1==1 and not b.designation[x][y].hidden then
       local a=df.tiletype.attrs[b.tiletype[x][y]]
       if a.shape==shapes.WALL and a.material==df.tiletype_material.MINERAL then
        local wx,wy=b.map_pos.x+x,b.map_pos.y+y
        local key=wx..','..wy..','..z
        if b.designation[x][y].dig~=df.tile_dig_designation.No then out.waiting=out.waiting+1
        elseif (not want or want[key]) and fit(wx,wy,z) then
         if want then b.designation[x][y].dig=df.tile_dig_designation.Default;b.flags.designated=true;out.marked=out.marked+1
         else table.insert(out.found,r.id..' '..key) end
        end
       end
      end
     end end
    end
   end
  end
 end
end
print('OREVEINS_RESULT:'..require('json').encode(out))
