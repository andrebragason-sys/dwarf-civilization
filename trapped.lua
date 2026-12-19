-- Trapped citizens (0.100.161; Brassvessels, year 262: the aquifer seal walled a gallery arm of the third stair on z132 off
-- from its stair while two dwarves worked inside, smoothing and engraving; they reached thirst 67,000 of about 75,000
-- before the wall was taken down by hand). A player sees a dwarf who cannot get out and opens a way. `p`: save, site,
-- act. The fort's ground is the walkable area most citizens stand in. A citizen standing elsewhere is trapped; from where
-- they stand the ground they can reach is walked (up to 4,000 tiles, stairs and ramps included), and the first
-- constructed wall on its edge whose far side is the fort's ground is taken down at once (do_now). Their names go back.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local utils=require('utils')
local out={trapped={},opened={}}
local count={}
local cits=dfhack.units.getCitizens(true)
for _,u in ipairs(cits) do local g=dfhack.maps.getWalkableGroup(u.pos) if g>0 then count[g]=(count[g] or 0)+1 end end
local main,best=nil,0
for g,n in pairs(count) do if n>best then main,best=g,n end end
if not main then print('TRAPPED_RESULT:'..json.encode(out)) return end
local done={}
local function key(x,y,z) return x..','..y..','..z end
for _,u in ipairs(cits) do
 local g=dfhack.maps.getWalkableGroup(u.pos)
 if g>0 and g~=main and not done[g] and not dfhack.units.isDead(u) then
  done[g]=true
  local rec={name=dfhack.units.getReadableName(u),pos={x=u.pos.x,y=u.pos.y,z=u.pos.z},thirst=u.counters2.thirst_timer,
             hunger=u.counters2.hunger_timer}
  out.trapped[#out.trapped+1]=rec
  -- Walk the ground this group can reach.
  -- 0.100.272: a wall may open onto a small walled pocket rather than the fort (Brassvessels, year 277: walls at 90,35
  -- and 93,35 on level -30 with two floor tiles between). The walk goes on into such a pocket, and every wall crossed on
  -- the way is taken down with the last one. Each queued tile carries the walls crossed to reach it (at most three).
  local q,seen,head={{u.pos.x,u.pos.y,u.pos.z,{}}},{},1
  seen[key(u.pos.x,u.pos.y,u.pos.z)]=true
  local inside={[g]=true}
  local wall,chain
  while head<=#q and #q<20000 and not wall do
   local t=q[head];head=head+1
   for dz=-1,1 do for dx=-1,1 do for dy=-1,1 do
    if not (dx==0 and dy==0 and dz==0) and not wall then
     local x,y,z=t[1]+dx,t[2]+dy,t[3]+dz
     local k=key(x,y,z)
     if not seen[k] and dfhack.maps.isValidTilePos(x,y,z) then
      seen[k]=true
      local pos=xyz2pos(x,y,z)
      local wg=dfhack.maps.getWalkableGroup(pos)
      if inside[wg] then q[#q+1]={x,y,z,t[4]}
      elseif dz==0 and dfhack.constructions.findAtTile(pos) then
       -- A built wall on the edge: does its far side reach the fort, or a pocket that might?
       local pocket
       for ox=-1,1 do for oy=-1,1 do
        local fg=dfhack.maps.getWalkableGroup(xyz2pos(x+ox,y+oy,z))
        if fg==main then wall=wall or pos
        elseif fg>0 and not inside[fg] and not pocket then pocket={x+ox,y+oy,z,fg} end
       end end
       if wall then
        chain={} for _,c in ipairs(t[4]) do chain[#chain+1]=c end
       elseif pocket and #t[4]<3 then
        local crossed={} for _,c in ipairs(t[4]) do crossed[#crossed+1]=c end
        crossed[#crossed+1]=pos
        inside[pocket[4]]=true
        local pk=key(pocket[1],pocket[2],pocket[3])
        seen[pk]=true
        q[#q+1]={pocket[1],pocket[2],pocket[3],crossed}
       end
      end
     end
    end
   end end end
  end
  -- 0.100.258: a dwarf shut out on cavern ground is let in only while no great beast is about (p.beast).
  local cavern=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z).feature_global
  if wall and cavern and p.beast then rec.wall={x=wall.x,y=wall.y,z=wall.z} rec.held='a great beast is about' wall=nil end
  if wall then
   rec.wall={x=wall.x,y=wall.y,z=wall.z}
   if chain and #chain>0 then
    rec.pocket_walls={}
    for _,c in ipairs(chain) do rec.pocket_walls[#rec.pocket_walls+1]={x=c.x,y=c.y,z=c.z} end
   end
   if p.act then
    local ok=pcall(dfhack.constructions.designateRemove,wall)
    rec.opened=ok
    out.opened[#out.opened+1]=rec.wall
    for _,c in ipairs(chain or {}) do
     pcall(dfhack.constructions.designateRemove,c)
     out.opened[#out.opened+1]={x=c.x,y=c.y,z=c.z}
    end
   end
  end
 end
end
-- A removal job already posted on a wall of ours goes first.
if p.act and #out.opened>0 then
 for _,j in utils.listpairs(df.global.world.jobs.list) do
  for _,w in ipairs(out.opened) do if j.pos.x==w.x and j.pos.y==w.y and j.pos.z==w.z then j.flags.do_now=true end end
 end
end
print('TRAPPED_RESULT:'..json.encode(out))
