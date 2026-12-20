-- Follow what the miners have uncovered: every ore or gem tile the dwarves can
-- see in the stone quarter is marked for digging, so a vein is followed as it
-- is revealed. Fair play: a tile still hidden is never looked at.
-- `p`: save, site, designate, box = {x1,y1,x2,y2,z1,z2}, auto (0.100.305: the game's own "automated vein and gem mining"
-- set on each tile marked, so the miners follow the vein on as it opens up; for the deep search grids).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local out={ore=0,gems=0,marked=0,kinds={},kept=0}
-- Tiles never dug for a vein: the walls around private bedrooms (0.71.0; the
-- owner found bedrooms left open where miners had followed ore through them).
local keep={}
for _,k in ipairs(p.keep or {}) do keep[k]=true end
local b=p.box
for z=b.z1,b.z2 do
 for bx=math.floor(b.x1/16),math.floor(b.x2/16) do for by=math.floor(b.y1/16),math.floor(b.y2/16) do
  local block=dfhack.maps.getBlock(bx,by,z)
  if block then
   for _,ev in ipairs(block.block_events) do
    if df.block_square_event_mineralst:is_instance(ev) then
     local raw=df.inorganic_raw.find(ev.inorganic_mat)
     local gem=raw and raw.material.flags.IS_GEM
     local ore=raw and #raw.metal_ore.mat_index>0
     -- Never adamantine: its veins are hollow, and what lies inside is no ore.
     -- The season's council may follow only ores, or only gems (0.75.0).
     if p.only=='ores' then gem=false elseif p.only=='gems' then ore=false end
     if (gem or ore) and raw.id~='RAW_ADAMANTINE' then
      for y=0,15 do for x=0,15 do
       if (ev.tile_bitmask.bits[y]>>x)&1==1 then
        local d=block.designation[x][y]
        local wx,wy=block.map_pos.x+x,block.map_pos.y+y
        if not d.hidden and wx>=b.x1 and wx<=b.x2 and wy>=b.y1 and wy<=b.y2
          and df.tiletype.attrs[block.tiletype[x][y]].shape==df.tiletype_shape.WALL then
         if gem then out.gems=out.gems+1 else out.ore=out.ore+1 end
         out.kinds[raw.id]=(out.kinds[raw.id] or 0)+1
         -- Only a tile a miner can stand beside: one seen across a gap stays unmarked.
         local beside=false
         for dx=-1,1 do for dy=-1,1 do
          local t=dfhack.maps.getTileType(wx+dx,wy+dy,z)
          if t and not (dx==0 and dy==0) then
           local sh=df.tiletype.attrs[t].shape
           if sh==df.tiletype_shape.FLOOR or sh==df.tiletype_shape.STAIR_UPDOWN or sh==df.tiletype_shape.STAIR_UP or sh==df.tiletype_shape.STAIR_DOWN then
            local nf=dfhack.maps.getTileFlags(wx+dx,wy+dy,z)
            if nf and not nf.hidden and nf.flow_size==0 then beside=true end
           end
          end
         end end
         if keep[wx..','..wy..','..z] then out.kept=out.kept+1;beside=false end
         if beside and d.dig==df.tile_dig_designation.No and d.flow_size==0 and p.designate then
          d.dig=df.tile_dig_designation.Default;block.flags.designated=true;out.marked=out.marked+1
         end
         if p.auto and p.designate and d.dig~=df.tile_dig_designation.No then
          local occ=block.occupancy[x][y]
          if pcall(function() if not occ.dig_auto then occ.dig_auto=true;out.auto=(out.auto or 0)+1 end end) then else out.auto_failed=true end
         end
        end
       end
      end end
     end
    end
   end
  end
 end end
end
print('PROSPECT_RESULT:'..require('json').encode(out))
