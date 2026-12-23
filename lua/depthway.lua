-- A stair from the fort's lowest step down to the cavern's floor (0.100.459; the owner, 2026-12-23: "keep access to the depths open").
-- At Hallcages the main stair ended in the cavern's roof, two levels above the ground. One step is built a look, from above, of
-- whatever block is nearest; never while a foe stands near the foot. `p`: save, site, act, at {x,y,z} (the hatch over the depths).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local out={status='none'}
local function done() print('DEPTHWAY_RESULT:'..require('json').encode(out)) end
local x,y=p.at.x,p.at.y
local home=dfhack.maps.getWalkableGroup(xyz2pos(x,y,p.at.z))
local function shape(z) local t=dfhack.maps.getTileType(x,y,z) return t and df.tiletype_shape[df.tiletype.attrs[t].shape] or '' end
local z=p.at.z
while z>0 and shape(z):find('STAIR') do z=z-1 end
local top=z                                   -- the first level without a step
local f=dfhack.maps.getTileFlags(x,y,top)
if not f or f.hidden then out.status='unseen' return done() end
if shape(top)~='EMPTY' and shape(top)~='RAMP_TOP' and shape(top)~='FLOOR' then
 out.status=dfhack.maps.getWalkableGroup(xyz2pos(x,y,top+1))==home and 'built' or 'rock below' out.foot=top+1 return done()
end
local foot=top
while foot>top-14 and (shape(foot)=='EMPTY' or shape(foot)=='RAMP_TOP') do foot=foot-1 end
local ff=dfhack.maps.getTileFlags(x,y,foot)
if not ff or ff.hidden or shape(foot)~='FLOOR' or ff.flow_size>0 then out.status='no ground below' out.foot=foot out.shape=shape(foot) return done() end
out.top,out.foot,out.left=top,foot,top-foot+1
for _,u in ipairs(df.global.world.units.active) do
 if dfhack.units.isActive(u) and dfhack.units.isAlive(u) and not dfhack.units.isCitizen(u) and not dfhack.units.isTame(u)
   and math.abs(u.pos.x-x)<=20 and math.abs(u.pos.y-y)<=20 and u.pos.z<=top and u.pos.z>=foot-2 then
  local s=dfhack.maps.getTileFlags(u.pos) if s and not s.hidden and not dfhack.units.isHidden(u) then
   local cr=df.creature_raw.find(u.race) local cs=cr and cr.caste[u.caste]
   if dfhack.units.isGreatDanger(u) or dfhack.units.isDanger(u) or (cs and cs.flags.LARGE_PREDATOR) then out.status='a foe is near' return done() end end
 end
end
local b=dfhack.buildings.findAtTile(x,y,top)
if b then out.status='building' out.stage=b:getBuildStage() return done() end
if not p.act then out.status='wanted' return done() end
local kind=top==foot and df.construction_type.UpStair or df.construction_type.UpDownStair
local ok,nb=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Construction,subtype=kind,pos=xyz2pos(x,y,top)})
if ok and nb then pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end) out.status='placed' else out.status='refused' out.why=tostring(nb) end
done()
