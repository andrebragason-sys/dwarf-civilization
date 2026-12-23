-- A well over water that has risen under a hole of the fort's own (0.100.468). At Hallcages a trial shaft was given up dry; the aquifer
-- it had touched filled it afterwards, seven deep, under a finished room, and nobody looked again. Once a day, while the fort has fewer
-- wells than p.want: every hole the dwarves have seen indoors with fresh water, five deep or more, right below it. It must be a closed
-- pocket: every tile the water reaches is known, none of it is a cavern, the outdoors, or a floor somebody walks on, and a wall of it is
-- known to be aquifer, so it fills again. The nearest to the fort's stair gets the well. `p`: save, site, act, want, near {x,y,z}.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={wells=0,waiting=0,found={}}
local home for _,b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do if not home and b:getBuildStage()>=b:getMaxBuildStage() then home=xyz2pos(b.centerx,b.centery,b.z) end end
for _,b in ipairs(df.global.world.buildings.other.WELL) do if b:getBuildStage()>=b:getMaxBuildStage() then out.wells=out.wells+1 else out.waiting=out.waiting+1 end end
local function flags(x,y,z) return dfhack.maps.getTileFlags(x,y,z) end
local function shape(x,y,z) local t=dfhack.maps.getTileType(x,y,z) return t and df.tiletype_shape[df.tiletype.attrs[t].shape] or 'NONE' end
local SIDES={{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}}
local function pocket(x,y,z)
 local seen,todo,feeds,n={},{{x,y,z}},false,0 seen[x..','..y..','..z]=true
 local function put(a,b,c,roof) local k=a..','..b..','..c if seen[k] then return true end
  local f=flags(a,b,c) if not f or f.hidden then return false end
  if shape(a,b,c)=='WALL' then if f.water_table then feeds=true end return true end
  if f.outside or f.feature_global then return false end
  if c>=roof then return true end        -- the room over the hole itself
  if f.flow_size==0 and dfhack.maps.getWalkableGroup(xyz2pos(a,b,c))~=0 then return false end
  seen[k]=true todo[#todo+1]={a,b,c} return true end
 local i=1
 while i<=#todo do local q=todo[i] i=i+1 n=n+1 if n>80 then return false end
  for _,d in ipairs(SIDES) do if not put(q[1]+d[1],q[2]+d[2],q[3],z+1) then return false end end
  local s=shape(q[1],q[2],q[3]) if s=='EMPTY' or s=='RAMP_TOP' or s=='STAIR_DOWN' or s=='STAIR_UPDOWN' then if not put(q[1],q[2],q[3]-1,z+1) then return false end end
  if not put(q[1],q[2],q[3]+1,z+1) and flags(q[1],q[2],q[3]+1) and not flags(q[1],q[2],q[3]+1).hidden then return false end
 end
 return feeds,n
end
if home and out.wells+out.waiting<p.want then
 -- The ground round the fort's stair alone: the whole map took five seconds.
 local near=p.near or {x=home.x,y=home.y,z=home.z}
 for z=near.z-14,near.z+3 do for bx=near.x-64,near.x+64,16 do for by=near.y-64,near.y+64,16 do
  local b=z>0 and dfhack.maps.getTileBlock(bx,by,z) or nil local up=b and dfhack.maps.getTileBlock(bx,by,z+1)
  if up then for i=0,15 do for j=0,15 do local d=b.designation[i][j]
   if d.flow_size>=5 and not d.hidden and not d.water_salt and not d.water_stagnant and tostring(d.liquid_type)~='true' and d.liquid_type~=df.tile_liquid.Magma then
    local x,y=b.map_pos.x+i,b.map_pos.y+j local u=up.designation[i][j]
    if not u.hidden and not u.outside and u.flow_size==0 and shape(x,y,z+1)=='EMPTY' and not dfhack.buildings.findAtTile(x,y,z+1) then
     local beside=false for k=1,4 do local q=xyz2pos(x+SIDES[k][1],y+SIDES[k][2],z+1) if dfhack.maps.canWalkBetween(home,q) then beside=true end end
     if beside then local ok,n=pocket(x,y,z) if ok then out.found[#out.found+1]={x=x,y=y,z=z+1,tiles=n,deep=d.flow_size} end end
    end
   end end end end
 end end end
 table.sort(out.found,function(a,b) local function d(q) return math.abs(q.x-near.x)+math.abs(q.y-near.y)+4*math.abs(q.z-near.z) end if d(a)~=d(b) then return d(a)<d(b) end return a.x*1000+a.y<b.x*1000+b.y end)
 local best=out.found[1]
 if best and p.act then
  local nb=dfhack.buildings.constructBuilding{type=df.building_type.Well,pos=xyz2pos(best.x,best.y,best.z)}
  if nb then pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end) out.placed=best end
 end
end
print('SPRINGWELL_RESULT:'..json.encode(out))
