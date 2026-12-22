-- One look at a work being dug (0.100.382), and the marks for its step in hand. fortress_worksdig.py says which step.
-- `p`: save, site, act, step={tiles={{x,y,z,want}}}, own={{x,y,z}} (all tiles the water system will have), dry={{x,y,z}} (the
-- well room and passages, which must never be wet), drain={{x,y,z}} (the last stretch of the drain, lowest last), seeping
-- (true once the wet stone is cut), empty (true when nobody may stand in `own`).
-- want: dig (floor), down/up/updown (stairs), channel, Well, Door, GrateWall, Wall.
-- Result: done, left, marked, wet (tiles of `own` or `dry` with water), inside (citizens in `own`), open (the drain's foot meets
-- a cavern's open ground). Hidden rock is dug blind; nothing hidden is told.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={done=0,left=0,marked=0,wet=0,wet_dry=0,inside=0,open=false,waiting={}}
local T,D=df.tiletype.attrs,df.tile_dig_designation
local function flags(x,y,z) return dfhack.maps.getTileFlags(x,y,z) end
local function shape(x,y,z) local t=dfhack.maps.getTileType(x,y,z) return t and df.tiletype_shape[T[t].shape] or 'NONE' end
local DIG={dig=D.Default,down=D.DownStair,up=D.UpStair,updown=D.UpDownStair,channel=D.Channel}
local function ready(x,y,z,want)
 local f=flags(x,y,z) if not f or f.hidden then return false end
 local s=shape(x,y,z)
 if want=='dig' then return s~='WALL' and s~='NONE'
 elseif want=='channel' then return s=='EMPTY' or s=='RAMP_TOP'
 elseif want=='down' then return s=='STAIR_DOWN' or s=='STAIR_UPDOWN'
 elseif want=='up' then return s=='STAIR_UP' or s=='STAIR_UPDOWN'
 elseif want=='updown' then return s=='STAIR_UPDOWN' end
 if want=='Wall' then local c=dfhack.constructions.findAtTile(xyz2pos(x,y,z)) return c~=nil and s=='WALL' end
 local b=dfhack.buildings.findAtTile(x,y,z)
 return b~=nil and b:getType()==df.building_type[want] and b:getBuildStage()==b:getMaxBuildStage()
end
local jobs={} do local l=df.global.world.jobs.list.next while l do local j=l.item l=l.next if j then jobs[j.pos.x..','..j.pos.y..','..j.pos.z]=true end end end
for _,t in ipairs(p.step.tiles) do local x,y,z,want=t[1],t[2],t[3],t[4]
 if ready(x,y,z,want) then out.done=out.done+1
 else
  out.left=out.left+1
  if #out.waiting<3 then out.waiting[#out.waiting+1]={x=x,y=y,z=z,want=want} end
  if p.act and not jobs[x..','..y..','..z] then
   local f=flags(x,y,z)
   if DIG[want] then
    if f and f.dig~=DIG[want] then
     f.dig=DIG[want] dfhack.maps.getTileBlock(x,y,z).flags.designated=true
     AQ.mark(x,y,z) out.marked=out.marked+1 end
   elseif not dfhack.buildings.findAtTile(x,y,z) then
    local spec=want=='Wall' and {type=df.building_type.Construction,subtype=df.construction_type.Wall,pos=xyz2pos(x,y,z)} or {type=df.building_type[want],pos=xyz2pos(x,y,z)}
    local ok,b=pcall(dfhack.buildings.constructBuilding,spec)
    if ok and b then pcall(function() require('plugins.buildingplan').addPlannedBuilding(b) end) out.marked=out.marked+1 end
   end
  end
 end
end
local own={} for _,t in ipairs(p.own) do own[t[1]..','..t[2]..','..t[3]]=true local f=flags(t[1],t[2],t[3]) if f and not f.hidden and f.flow_size>0 then out.wet=out.wet+1 end end
for _,t in ipairs(p.dry) do local f=flags(t[1],t[2],t[3]) if f and not f.hidden and f.flow_size>0 then out.wet_dry=out.wet_dry+1 out.first_wet=out.first_wet or {x=t[1],y=t[2],z=t[3]} end end
for _,u in ipairs(dfhack.units.getCitizens(true)) do if own[u.pos.x..','..u.pos.y..','..u.pos.z] then out.inside=out.inside+1 end end
-- The drain is open when its foot stands beside, or over, ground of a cavern the dwarves can now see.
for _,t in ipairs(p.drain or {}) do if ready(t[1],t[2],t[3],'dig') then
 for dz=0,-1,-1 do for dx=-1,1 do for dy=-1,1 do if not own[(t[1]+dx)..','..(t[2]+dy)..','..(t[3]+dz)] then
  local f=flags(t[1]+dx,t[2]+dy,t[3]+dz) local s=shape(t[1]+dx,t[2]+dy,t[3]+dz)
  if f and not f.hidden and (f.feature_global or f.feature_local) and s~='WALL' and (dz==0 or s=='EMPTY' or s=='RAMP_TOP' or s:find('STAIR')) then out.open=true end end end end end end end
print('WORKSDIG_RESULT:'..json.encode(out))
