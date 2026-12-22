-- Grass for the grazers (0.100.400). Hallcages' horse, camel and alpacas starved one by one: grazing animals eat only grass,
-- and the harness never laid a pasture. As a player does: a pen zone over open grass near the gate, four animals to a pen,
-- each new grazer assigned as it is born or bought. `p`: save, site, act, gate {x,y,z}, size, each.
-- Result: PASTURE_RESULT {grazers, hungry, unpenned, assigned, pens, made, no_grass}.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={grazers=0,hungry=0,unpenned=0,assigned=0,pens=0,made=0}
local SIZE,EACH=p.size or 11,p.each or 4
local PENNED=df.general_ref_type.BUILDING_CIVZONE_ASSIGNED
local free={}
for _,u in ipairs(df.global.world.units.active) do
 if dfhack.units.isTame(u) and dfhack.units.isAlive(u) and dfhack.units.isActive(u) and dfhack.units.isFortControlled(u) and not dfhack.units.isCitizen(u)
    and not u.flags1.caged and not u.flags1.chained and not u.flags2.slaughter then
  local r=df.creature_raw.find(u.race) local c=r and r.caste[u.caste]
  if c and (c.misc.grazer or 0)>0 then
   out.grazers=out.grazers+1
   if u.counters2.hunger_timer>50000 then out.hungry=out.hungry+1 end
   local has=false for _,ref in ipairs(u.general_refs) do if ref:getType()==PENNED then has=true end end
   if not has then free[#free+1]=u end
  end
 end
end
out.unpenned=#free
local pens={}
for _,z in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 if z:getSubtype()==df.civzone_type.Pen then out.pens=out.pens+1 if #z.assigned_units<EACH then pens[#pens+1]=z end end
end
local function put(u,z)
 local ref=df.new('general_ref_building_civzone_assignedst') ref.building_id=z.id
 u.general_refs:insert('#',ref) z.assigned_units:insert('#',u.id) out.assigned=out.assigned+1
end
local function grass(x,y,z)
 local t=dfhack.maps.getTileType(x,y,z) local f=dfhack.maps.getTileFlags(x,y,z)
 if not t or not f or f.hidden or f.subterranean or f.flow_size>0 then return false end
 local a=df.tiletype.attrs[t] local m=df.tiletype_material[a.material]
 return df.tiletype_shape[a.shape]=='FLOOR' and m:find('GRASS')~=nil
end
-- The nearest open meadow a citizen can walk to: seven tenths grass, no building and no other zone on it.
local function meadow()
 local g=p.gate if not g then return end
 local home=dfhack.units.getCitizens(true,true)[1] if not home then return end
 local R=56 local X0,Y0=g.x-R,g.y-R
 for _,z in ipairs({g.z,g.z+1,g.z-1}) do
  local S={} for i=0,2*R+1 do S[i]={} for j=0,2*R+1 do S[i][j]=0 end end
  for i=1,2*R+1 do for j=1,2*R+1 do S[i][j]=(grass(X0+i-1,Y0+j-1,z) and 1 or 0)+S[i-1][j]+S[i][j-1]-S[i-1][j-1] end end
  local spots={}
  for i=1,2*R+2-SIZE,3 do for j=1,2*R+2-SIZE,3 do
   local n=S[i+SIZE-1][j+SIZE-1]-S[i-1][j+SIZE-1]-S[i+SIZE-1][j-1]+S[i-1][j-1]
   if n>=0.7*SIZE*SIZE then spots[#spots+1]={x=X0+i-1,y=Y0+j-1,d=math.abs(X0+i-1+SIZE/2-g.x)+math.abs(Y0+j-1+SIZE/2-g.y)} end
  end end
  -- Not in the gateway itself: a dozen steps off, where the squads and the caravans do not tread.
  for k=#spots,1,-1 do if spots[k].d<14 then table.remove(spots,k) end end
  table.sort(spots,function(a,b) return a.d<b.d end)
  for _,s in ipairs(spots) do
   local mid=xyz2pos(s.x+math.floor(SIZE/2),s.y+math.floor(SIZE/2),z)
   local ok=dfhack.maps.canWalkBetween(home.pos,mid)
   for x=s.x,s.x+SIZE-1 do if not ok then break end for y=s.y,s.y+SIZE-1 do
    if dfhack.buildings.findAtTile(x,y,z) or #(dfhack.buildings.findCivzonesAt(xyz2pos(x,y,z)) or {})>0 then ok=false break end end end
   if ok then return {x=s.x,y=s.y,z=z} end
  end
 end
end
if p.act then
 while #free>0 do
  local z=pens[1]
  if not z then
   if out.made>=3 then break end
   local m=meadow() if not m then out.no_grass=true break end
   local ok,b=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Civzone,subtype=df.civzone_type.Pen,abstract=true,
    pos=xyz2pos(m.x,m.y,m.z),width=SIZE,height=SIZE,fields={assigned_unit_id=-1}})
   if not ok or not b then out.no_grass=true break end
   b.spec_sub_flag.active=true out.made=out.made+1 out.at=m pens[1]=b z=b
  end
  put(table.remove(free),z)
  if #z.assigned_units>=EACH then table.remove(pens,1) end
 end
end
print('PASTURE_RESULT:'..json.encode(out))
