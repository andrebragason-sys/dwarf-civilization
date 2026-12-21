-- Resilience (0.100.96; owner 2026-12-14: "go through all the errors and stalls Raptorpicks went through during
-- its collapse, and make the harness more adaptable and resilient against the problems it encountered, so that
-- it will find a way to accomplish what it needs to do"). One call reads what the survival ladders need and,
-- with p.act, takes the rung asked for:
--   p.water_zone  a Water Source zone on reachable water, so the dwarves can drink when there is no drink
--                 and no working well (Raptorpicks: drink 0 for eight game hours; 18 died of thirst);
--   p.fishing     a Fishing zone on reachable water when food runs short (64 starved).
-- Always: who in the hold the game openly names a necromancer (the mayor "Tirist Langgudushrir, mayor
-- necromancer" raised the dead 117 times), drink and food at hand, wells, and the hold's people.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={threats={},drink=0,food=0,wells=0,working_wells=0,dwellers=#dfhack.units.getCitizens(false,true),
 citizens=#dfhack.units.getCitizens(true,true),zones={}}
local function free(i) local f=i.flags return not (f.forbid or f.dump or f.rotten or f.trader or f.garbage_collect or f.hostile) end
for _,i in ipairs(df.global.world.items.other.DRINK) do if free(i) then out.drink=out.drink+i:getStackSize() end end
for _,k in ipairs({'FOOD','MEAT','FISH','PLANT','CHEESE','EGG'}) do
 local list=df.global.world.items.other[k]
 if list then for _,i in ipairs(list) do if free(i) then out.food=out.food+i:getStackSize() end end end
end
for _,b in ipairs(df.global.world.buildings.other.WELL or {}) do
 out.wells=out.wells+1
 if b:getBuildStage()>=b:getMaxBuildStage() then out.working_wells=out.working_wells+1 end
end
-- The hold's people the game names a necromancer (shown on screen: fair play).
for _,u in ipairs(dfhack.units.getCitizens(false,true)) do
 local name=dfhack.df2utf(dfhack.units.getReadableName(u)) or ''
 local title=name:gsub('%b""',''):lower()   -- the nickname is no title
 if title:find('necromancer') then
  table.insert(out.threats,{id=u.id,name=name,role='necromancer',citizen=dfhack.units.isCitizen(u,true) and true or false})
 elseif title:find('vampire') then
  -- 0.100.250: and a vampire ("Iteb Zoniton, Trapper vampire" at Brassvessels, never masked, so never on the
  -- revelations' list: he slipped his chain and drained a miner while the proclamation passed him by).
  table.insert(out.threats,{id=u.id,name=name,role='vampire',citizen=dfhack.units.isCitizen(u,true) and true or false})
 end
end
-- Zones by kind name (the game's own names; missing kinds are reported, never guessed).
local function zone_kind(names) for _,n in ipairs(names) do if df.civzone_type[n] then return df.civzone_type[n],n end end end
local function count(kind) local n=0 for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do if b.type==kind then n=n+1 end end return n end
local WATER,wname=zone_kind({'WaterSource','Water_Source'})
local FISH,fname=zone_kind({'FishingArea','Fishing','Fish'})
out.zones.water=WATER and count(WATER) or 'unsupported'
out.zones.fishing=FISH and count(FISH) or 'unsupported'
-- Reachable open water (3/7 or more), nearest to a citizen; never under a building.
-- 0.100.316: the walk over every water tile with eight path tests each froze the game for a minute at Brassvessels (the
-- caverns' lakes are open now), and with no zone to be made it ran on every pass. A dwarf can stand beside the water when
-- the tile beside it lies in the citizens' own walkable group (one lookup, no path search), and a fruitless search rests
-- a season.
local function find_water()
 local cits=dfhack.units.getCitizens(true,true)
 local anchor=cits[1] or dfhack.units.getCitizens(false,true)[1]
 if not anchor then return nil,'nobody to walk there' end
 local now=df.global.cur_year*403200+df.global.cur_year_tick
 local last=rawget(_G,'claude_water_find')
 if last and not last.found and now-last.at>=0 and now-last.at<100800 then return nil,'no open water a dwarf can walk to (looked lately)' end
 local group=dfhack.maps.getWalkableGroup(anchor.pos)
 -- In slices of under 0.3 s a pass, resumed where the last stopped, until the whole map has been looked at.
 local scan=rawget(_G,'claude_water_scan')
 if not scan or scan.group~=group then scan={i=0,group=group} rawset(_G,'claude_water_scan',scan) end
 local best,bd=scan.best,scan.bd
 local blocks=df.global.world.map.map_blocks
 local t0=os.clock()
 while scan.i<#blocks and os.clock()-t0<0.3 do
  local blk=blocks[scan.i];scan.i=scan.i+1
  -- Only near the dwarves: ten levels up or down, 48 tiles across (water for a survival zone must be close).
  local near=math.abs(blk.map_pos.z-anchor.pos.z)<=10 and math.abs(blk.map_pos.x+8-anchor.pos.x)<=56
   and math.abs(blk.map_pos.y+8-anchor.pos.y)<=56
  if near then for x=0,15 do for y=0,15 do
   local d=blk.designation[x][y]
   if d.flow_size>=3 and not d.liquid_type and not d.hidden then
    local pos=xyz2pos(blk.map_pos.x+x,blk.map_pos.y+y,blk.map_pos.z)
    if not dfhack.buildings.findAtTile(pos) then
     -- A dwarf must be able to stand beside it.
     local stand
     for dx=-1,1 do for dy=-1,1 do
      local q=xyz2pos(pos.x+dx,pos.y+dy,pos.z)
      if not stand and (dx~=0 or dy~=0) and dfhack.maps.isValidTilePos(q) and group>0 and dfhack.maps.getWalkableGroup(q)==group then stand=q end
     end end
     if stand then
      local dist=math.abs(pos.x-anchor.pos.x)+math.abs(pos.y-anchor.pos.y)+3*math.abs(pos.z-anchor.pos.z)
      if not bd or dist<bd then best,bd={x=pos.x,y=pos.y,z=pos.z},dist end
     end
    end
   end
  end end end
 end
 scan.best,scan.bd=best,bd
 if scan.i<#blocks then return nil,'still looking ('..scan.i..' of '..#blocks..' blocks)' end
 rawset(_G,'claude_water_scan',nil)
 rawset(_G,'claude_water_find',{at=now,found=best~=nil})
 if not best then return nil,'no open water a dwarf can walk to' end
 return xyz2pos(best.x,best.y,best.z)
end
local function make_zone(kind,label)
 local pos,why=find_water()
 if not pos then out[label]={status='none',why=why};return end
 local ok,bld=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Civzone,subtype=kind,abstract=true,
  pos=pos,width=1,height=1,fields={assigned_unit_id=-1}})
 if ok and bld then pcall(function() bld.spec_sub_flag.active=true end);out[label]={status='made',at={pos.x,pos.y,pos.z}}
 else out[label]={status='refused',why='the game would not place it'} end
end
if p.act and p.water_zone then
 if not WATER then out.water_zone={status='unsupported'} elseif count(WATER)==0 then make_zone(WATER,'water_zone') end
end
if p.act and p.fishing then
 if not FISH then out.fishing_zone={status='unsupported'} elseif count(FISH)==0 then make_zone(FISH,'fishing_zone') end
end
-- The water watch's tally (0.100.99): digs it took back beneath or beside surface water.
local ww=rawget(_G,'claude_water_watch')
out.water_watch=ww and {cleared=ww.cleared,recent={table.unpack(ww.log,math.max(1,#ww.log-4),#ww.log)}} or false
print('RESILIENCE_RESULT:'..json.encode(out))
