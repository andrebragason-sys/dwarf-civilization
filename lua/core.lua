-- The shallow fort's core, one level underground: a stair down, a workshop hall
-- and the manager's office behind a door. `p` comes from Python: save, site,
-- mode ('survey' | 'advance'), plan, designate, workshops (names to place now),
-- manager (unit id or nil).
--
-- Layout, in rows forward from the stair and columns to either side:
--   row 0      stair (down from the surface floor S)
--   rows 1..5  hall, 19 wide; six 3x3 workshop slots on rows 2..4,
--              column 0 kept free as the walkway
--   row 6      the office door, column 0
--   rows 7..9  the office, 3x3: table in the middle, chair beside it
-- Fair play: hidden ground is unknown. A site is refused only for ground the
-- dwarves have seen to be wet, open or unsuitable; digging that later uncovers
-- water reports the plan as flooded so Python can choose another site.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local function emit(t) print('CORE_RESULT:'..json.encode(t)) end
local citizens=dfhack.units.getCitizens(true,true)
if #citizens==0 and p.designate then emit({status='no_citizens'}) return end
local anchor
for _,b in ipairs(df.global.world.buildings.all) do
 if b:getType()==df.building_type.Wagon then anchor={x=b.centerx,y=b.centery,z=b.z};break end
end
anchor=anchor or (citizens[1] and citizens[1].pos)
if not anchor then emit({status='no_citizens'}) return end
local mx,my,mz=dfhack.maps.getTileSize()
local function inside(q) return q.x>=1 and q.y>=1 and q.z>=1 and q.x<mx-1 and q.y<my-1 and q.z<mz-1 end
-- Plain coordinates: plan tiles carry extra fields DFHack will not accept.
local function xyz(q) return {x=q.x,y=q.y,z=q.z} end
local function attrs(q) local t=dfhack.maps.getTileType(xyz(q)); return t and df.tiletype.attrs[t] end
local function shape(q) local a=attrs(q); return a and df.tiletype_shape[a.shape] end
local function material(q) local a=attrs(q); return a and df.tiletype_material[a.material] end
local function flags(q) return dfhack.maps.getTileFlags(xyz(q)) end
local DIGGABLE={STONE=true,SOIL=true,MINERAL=true,LAVA_STONE=true}
-- A sapling or shrub that sprouts on a dug soil floor is still dug ground (seen in 259).
local OPEN={FLOOR=true,STAIR_UP=true,STAIR_DOWN=true,STAIR_UPDOWN=true,RAMP=true,SAPLING=true,SHRUB=true}
-- Standing water stops the core; an aquifer does not, except straight above (0.100.107: dug through and walled).
local function wet(q) local f=flags(q); return f and not f.hidden and f.flow_size>0 end
local function known_bad(q)
 if not inside(q) then return true end
 local f,o=flags(q)
 if not f then return true end
 if o.building~=0 then return true end
 if f.hidden then return false end
 if wet(q) then return true end
 local s=shape(q)
 if s=='WALL' then return not DIGGABLE[material(q)] end
 return not OPEN[s]
end

local function seen_wet_near(q)
 for dx=-1,1 do for dy=-1,1 do for dz=-1,1 do
  if not (dx==0 and dy==0 and dz==0) and wet({x=q.x+dx,y=q.y+dy,z=q.z+dz}) then return true end
 end end end
 return AQ.aquifer(q.x,q.y,q.z+1)
end
-- Tile lists for a site: start s on the surface, forward (fx,fy).
local SLOTS={-8,-5,-2,2,5,8}   -- six workshop centre columns
local function layout(s,fx,fy)
 local sx,sy=fy,fx
 local z=s.z-1
 local function at(row,col) return {x=s.x+fx*row+sx*col,y=s.y+fy*row+sy*col,z=z} end
 local L={start=s,dir={fx,fy},z=z,dig={},slots={},office={}}
 table.insert(L.dig,{x=s.x,y=s.y,z=s.z,dig='DownStair'})
 local st=at(0,0);st.dig='UpStair';table.insert(L.dig,st)
 for row=1,5 do for col=-9,9 do local q=at(row,col);q.dig='Default';table.insert(L.dig,q) end end
 local door=at(6,0);door.dig='Default';table.insert(L.dig,door)
 for row=7,9 do for col=-1,1 do local q=at(row,col);q.dig='Default';table.insert(L.dig,q) end end
 for i,c in ipairs(SLOTS) do
  local a,b=at(2,c-1),at(4,c+1)
  L.slots[i]={x=math.min(a.x,b.x),y=math.min(a.y,b.y),z=z}
 end
 local o1,o2=at(7,-1),at(9,1)
 L.office={x1=math.min(o1.x,o2.x),y1=math.min(o1.y,o2.y),x2=math.max(o1.x,o2.x),y2=math.max(o1.y,o2.y),z=z,
  door=at(6,0),table=at(8,0),chair=at(8,1)}
 L.chair_pos=at(8,1)
 -- Dormitory behind the hall, beside the office: rows 7..9, columns 3..9,
 -- entered through row 6 column 6. Beds on rows 7 and 9, every other column.
 L.dorm={dig={},beds={}}
 local dd=at(6,6);dd.dig='Default';table.insert(L.dorm.dig,dd)
 for row=7,9 do for col=3,9 do local q=at(row,col);q.dig='Default';table.insert(L.dorm.dig,q) end end
 for _,row in ipairs({7,9}) do for _,col in ipairs({3,5,7,9}) do table.insert(L.dorm.beds,at(row,col)) end end
 local d1,d2=at(7,3),at(9,9)
 L.dorm.zone={x=math.min(d1.x,d2.x),y=math.min(d1.y,d2.y),z=z,w=math.abs(d1.x-d2.x)+1,h=math.abs(d1.y-d2.y)+1}
 -- Farm on the other side of the office: rows 7..9, columns -9..-3 of the
 -- core's soil, entered through row 6 column -6. Underground crops need no sun.
 L.farm={dig={}}
 local fd=at(6,-6);fd.dig='Default';table.insert(L.farm.dig,fd)
 for row=7,9 do for col=-9,-3 do local q=at(row,col);q.dig='Default';table.insert(L.farm.dig,q) end end
 local f1,f2=at(7,-9),at(9,-3)
 L.farm.plot={x=math.min(f1.x,f2.x),y=math.min(f1.y,f2.y),z=z,w=math.abs(f1.x-f2.x)+1,h=math.abs(f1.y-f2.y)+1}
 return L
end

if p.mode=='survey' then
 local starts={}
 for x=anchor.x-15,anchor.x+15 do for y=anchor.y-15,anchor.y+15 do
  local q={x=x,y=y,z=anchor.z}
  if inside(q) then
   local f,o=flags(q)
   if f and not f.hidden and o.building==0 and shape(q)=='FLOOR' and f.flow_size==0
    and f.dig==df.tile_dig_designation.No and dfhack.maps.canWalkBetween(anchor,q) then table.insert(starts,q) end
  end
 end end
 local avoid={}
 for _,a in ipairs(p.avoid or {}) do avoid[a.x..','..a.y] =true end
 table.sort(starts,function(a,b)
  return math.abs(a.x-anchor.x)+math.abs(a.y-anchor.y)<math.abs(b.x-anchor.x)+math.abs(b.y-anchor.y) end)
 for _,s in ipairs(starts) do
  if not avoid[s.x..','..s.y] then
   for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do
    local L=layout(s,d[1],d[2])
    local ok=true
    for i,q in ipairs(L.dig) do
     if i>1 and (known_bad(q) or seen_wet_near(q) or flags(q).outside) then ok=false;break end
    end
    if ok then emit({status='site',plan=L}) return end
   end
  end
 end
 emit({status='no_site'})
 return
end

-- advance --------------------------------------------------------------------
local plan=p.plan
local DIG={Default=df.tile_dig_designation.Default,DownStair=df.tile_dig_designation.DownStair,
 UpStair=df.tile_dig_designation.UpStair}
local DONE={Default=OPEN,DownStair={STAIR_DOWN=true,STAIR_UPDOWN=true},UpStair={STAIR_UP=true,STAIR_UPDOWN=true}}
local function designate(t)
 local f=flags(t)
 if f.dig~=DIG[t.dig] then f.dig=DIG[t.dig];dfhack.maps.getTileBlock(xyz(t)).flags.designated=true end
end
local out={status='digging',remaining=0,flooded=0,placed={},needs={}}
for _,t in ipairs(plan.dig) do
 local s=shape(t)
 if not (DONE[t.dig][s]) then
  out.remaining=out.remaining+1
  local f=flags(t)
  -- Water the digging has uncovered, in or right beside a tile still to dig: stop.
  -- That includes a designation the game cancelled for damp stone; never redo it.
  if wet(t) or seen_wet_near(t) then out.flooded=out.flooded+1
  elseif p.designate and f.dig~=DIG[t.dig] then f.dig=DIG[t.dig];dfhack.maps.getTileBlock(xyz(t)).flags.designated=true;AQ.mark(t.x,t.y,t.z) end
 end
end
-- Aquifer faces the core opens onto: dug out and walled at once (0.100.107).
do
 local own={}
 for _,t in ipairs(plan.dig) do own[t.x..','..t.y..','..t.z]=true end
 local s=AQ.seal(plan.dig,own,p.designate)
 if s.faces>0 or s.walled>0 then out.aquifer=s end
end
if out.flooded>0 then
 if p.designate then
  -- Abandon the site: take back every designation still waiting.
  for _,t in ipairs(plan.dig) do
   if not DONE[t.dig][shape(t)] then flags(t).dig=df.tile_dig_designation.No end
  end
 end
 out.status='flooded';emit(out) return
end
local function floor(q) return shape(q)=='FLOOR' and not wet(q) end
-- Only a real building blocks a slot (0.100.100): a stockpile or a zone laid over the hall does not; the game
-- builds a workshop over them. Latesmith never got its still because its free slots lay under zones.
local function blocking(q)
 local b=dfhack.buildings.findAtTile(q)
 if not b then return false end
 local t=b:getType()
 return t~=df.building_type.Stockpile and t~=df.building_type.Civzone
end
local function free3(c)
 for x=c.x,c.x+2 do for y=c.y,c.y+2 do
  local q={x=x,y=y,z=c.z}
  if not floor(q) or blocking(q) then return false end
 end end
 return true
end
-- Any free 3x3 of dug, dry floor on the core's level near its stair, when the hall's slots are all taken.
local function spare_spot()
 local s=plan.start
 for r=2,16 do
  for dx=-r,r do for dy=-r,r do
   if math.max(math.abs(dx),math.abs(dy))==r then
    local c={x=s.x+dx,y=s.y+dy,z=plan.z or (s.z-1)}
    if free3(c) then return c end
   end
  end end
 end
end
-- Workshops: each slot holds at most one; place those Python asks for once dug.
local KIND={carpenter=df.workshop_type.Carpenters,still=df.workshop_type.Still,mason=df.workshop_type.Masons,
 mechanic=df.workshop_type.Mechanics,craftsdwarf=df.workshop_type.Craftsdwarfs,clothier=df.workshop_type.Clothiers,
 butcher=df.workshop_type.Butchers}
local present={}
for _,b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 for name,k in pairs(KIND) do
  if b:getSubtype()==k then
   local under=not flags({x=b.centerx,y=b.centery,z=b.z}).outside
   if not present[name] or (under and not present[name].underground) then  -- An underground one wins.
    present[name]={id=b.id,complete=b:getBuildStage()==b:getMaxBuildStage(),underground=under}
   end
  end
 end
end
out.workshops=present
for _,name in ipairs(p.workshops or {}) do
 -- Only an underground workshop counts: the starting fort works below ground.
 if not (present[name] and present[name].underground) and KIND[name] then
  local spot
  for _,c in ipairs(plan.slots) do if free3(c) then spot=c;break end end
  spot=spot or spare_spot()
  if not spot then
   out.unplaced=out.unplaced or {};table.insert(out.unplaced,name)
  elseif p.designate then
   local b,err=dfhack.buildings.constructBuilding{type=df.building_type.Workshop,subtype=KIND[name],pos=spot}
   if b then table.insert(out.placed,name);present[name]={id=b.id,complete=false,underground=true}
   else out.place_error=tostring(err);out.unplaced=out.unplaced or {};table.insert(out.unplaced,name) end
  end
 end
end
-- More wood furnaces when charcoal holds the forges back (0.100.123): p.wood_furnaces is how many the fort wants in all.
do
 local want=tonumber(p.wood_furnaces) or 0
 local have=0
 for _,b in ipairs(df.global.world.buildings.all) do
  if b:getType()==df.building_type.Furnace and b:getSubtype()==df.furnace_type.WoodFurnace then have=have+1 end
 end
 out.wood_furnaces=have
 while p.designate and have<want do
  local spot
  for _,c in ipairs(plan.slots) do if free3(c) then spot=c;break end end
  spot=spot or spare_spot()
  if not spot then out.unplaced=out.unplaced or {};table.insert(out.unplaced,'wood_furnace');break end
  local b,err=dfhack.buildings.constructBuilding{type=df.building_type.Furnace,subtype=df.furnace_type.WoodFurnace,pos=spot}
  if not b then out.place_error=tostring(err);break end
  table.insert(out.placed,'wood_furnace');have=have+1
 end
end
-- Office: zone as soon as it is dug, then wooden door, table and chair.
local o=plan.office
local office_dug=true
-- Dug means open to walk on and dry; a stair someone carved in a corner still counts.
local function dug(q) return OPEN[shape(q)] and not wet(q) end
for x=o.x1,o.x2 do for y=o.y1,o.y2 do if not dug({x=x,y=y,z=o.z}) then office_dug=false end end end
office_dug=office_dug and floor(o.door)
out.office={dug=office_dug}
if office_dug and not p.no_office then
 local zone
 for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
  if b.z==o.z and b:getSubtype()==df.civzone_type.Office and b.x1==o.x1 and b.y1==o.y1 then zone=b end
 end
 if not zone and p.designate then
  local quickfort=reqscript('quickfort')
  quickfort.apply_blueprint{mode='zone',data='o(3x3)',pos={x=o.x1,y=o.y1,z=o.z}}
  for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
   if b.z==o.z and b:getSubtype()==df.civzone_type.Office and b.x1==o.x1 and b.y1==o.y1 then zone=b end
  end
 end
 if zone then
  out.office.zone=zone.id
  local owner=dfhack.buildings.getOwner(zone)
  -- 0.100.338 (owner 2026-12-21 19:14: "Offices and rooms with zones inside need to be enclosed (walled aside from doors
  -- and windows)"): the core office is given to the manager only while it is closed in, and only when he has no closed-in
  -- office of his own elsewhere (the core office at Brassvessels stood open on its west side, his suite's office is walled).
  local function enclosed(z)
   for x=z.x1-1,z.x2+1 do for y=z.y1-1,z.y2+1 do
    if x<z.x1 or x>z.x2 or y<z.y1 or y>z.y2 then
     local tt=dfhack.maps.getTileType(x,y,z.z)
     local sh=tt and df.tiletype.attrs[tt].shape
     local b=dfhack.buildings.findAtTile(x,y,z.z)
     local bt=b and df.building_type[b:getType()] or ''
     if sh~=df.tiletype_shape.WALL and bt~='Door' and not bt:find('Window') and bt~='Floodgate' then return false end
    end
   end end
   return true
  end
  local u=p.manager and df.unit.find(p.manager)
  local walled_elsewhere=false
  for _,b in ipairs(u and u.owned_buildings or {}) do
   if b.id~=zone.id and b:getType()==df.building_type.Civzone and b.type==df.civzone_type.Office and enclosed(b) then walled_elsewhere=true end
  end
  out.office.enclosed=enclosed(zone)
  if u and p.designate and owner and owner.id==p.manager and walled_elsewhere then
   pcall(dfhack.buildings.setOwner,zone,nil);owner=nil;out.office.released=true
  elseif u and p.designate and (not owner or owner.id~=p.manager) and not walled_elsewhere then   -- open or not: better than none
   dfhack.buildings.setOwner(zone,u);owner=dfhack.buildings.getOwner(zone)
  end
  out.office.owner=owner and owner.id or nil
 end
 local function wooden(kind)
  for _,i in ipairs(df.global.world.items.other[kind]) do
   local f=i.flags
   if not (f.in_job or f.in_building or f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.owned or f.hostile or f.on_fire or f.artifact) then
    local mi=dfhack.matinfo.decode(i)
    local x,y,z=dfhack.items.getPosition(i)
    if mi and mi.material and mi.material.flags.WOOD and x and dfhack.maps.canWalkBetween(anchor,{x=x,y=y,z=z}) then return i end
   end
  end
 end
 local FURNITURE={{name='door',type=df.building_type.Door,items='DOOR',pos=o.door},
  {name='table',type=df.building_type.Table,items='TABLE',pos=o.table},
  {name='chair',type=df.building_type.Chair,items='CHAIR',pos=o.chair}}
 for _,f in ipairs(FURNITURE) do
  local b=dfhack.buildings.findAtTile(xyz(f.pos))
  if b and b:getType()==f.type then out.office[f.name]=(b:getBuildStage()==b:getMaxBuildStage()) and 'built' or 'placed'
  elseif not b then
   local item=wooden(f.items)
   if item and p.designate then
    local nb,err=dfhack.buildings.constructBuilding{type=f.type,pos=xyz(f.pos),items={item}}
    out.office[f.name]=nb and 'placed' or ('failed: '..tostring(err))
   else
    out.office[f.name]='missing';table.insert(out.needs,f.name)
   end
  end
 end
end
-- Dormitory: dug once the core is done, then a zone and beds from any bed items.
if p.dorm and out.remaining==0 then
 local D=layout(plan.start,plan.dir[1],plan.dir[2]).dorm
 local left,wetn=0,0
 for _,t in ipairs(D.dig) do
  if not DONE[t.dig][shape(t)] then
   left=left+1
   if wet(t) or seen_wet_near(t) then wetn=wetn+1
   elseif p.designate then designate(t) end
  end
 end
 out.dorm={left=left,wet=wetn,slots=#D.beds,placed=0,built=0}
 if left==0 then
  local z=D.zone
  local zone
  for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
   if b.z==z.z and b:getSubtype()==df.civzone_type.Dormitory and b.x1==z.x and b.y1==z.y then zone=b end
  end
  if not zone and p.designate then
   reqscript('quickfort').apply_blueprint{mode='zone',data='D('..z.w..'x'..z.h..')',pos={x=z.x,y=z.y,z=z.z}}
  end
  out.dorm.zone=zone and zone.id or nil
  local free={}
  for _,i in ipairs(df.global.world.items.other.BED) do
   local f=i.flags
   if not (f.in_job or f.in_building or f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.owned or f.hostile or f.on_fire) then
    table.insert(free,i)
   end
  end
  for _,q in ipairs(D.beds) do
   local b=dfhack.buildings.findAtTile(xyz(q))
   if b and b:getType()==df.building_type.Bed then
    out.dorm.placed=out.dorm.placed+1
    if b:getBuildStage()==b:getMaxBuildStage() then out.dorm.built=out.dorm.built+1 end
   elseif not b and #free>0 and p.designate then
    local item=table.remove(free)
    if dfhack.buildings.constructBuilding{type=df.building_type.Bed,pos=xyz(q),items={item}} then
     out.dorm.placed=out.dorm.placed+1
    end
   end
  end
  out.dorm.free_beds=#free
 end
end
-- Farm: dug after the core, then one farm plot over it; autofarm picks the crops.
if p.farm and out.remaining==0 then
 local F=layout(plan.start,plan.dir[1],plan.dir[2]).farm
 local left,wetn=0,0
 for _,t in ipairs(F.dig) do
  if not DONE[t.dig][shape(t)] then
   left=left+1
   if wet(t) or seen_wet_near(t) then wetn=wetn+1 elseif p.designate then designate(t) end
  end
 end
 out.farm={left=left,wet=wetn}
 if left==0 then
  local pl=F.plot
  local plot=dfhack.buildings.findAtTile({x=pl.x,y=pl.y,z=pl.z})
  if plot and plot:getType()==df.building_type.FarmPlot then out.farm.plot=plot.id
  elseif not plot and p.designate then
   local b,err=dfhack.buildings.constructBuilding{type=df.building_type.FarmPlot,pos={x=pl.x,y=pl.y,z=pl.z},width=pl.w,height=pl.h}
   out.farm.plot=b and b.id or nil;out.farm.error=(not b) and tostring(err) or nil
  end
 end
end
if out.remaining==0 then out.status='dug' end
local all=p.no_office or office_dug and out.office.door=='built' and out.office.table=='built' and out.office.chair=='built'
if out.remaining==0 and all then out.status='ready' end
emit(out)
