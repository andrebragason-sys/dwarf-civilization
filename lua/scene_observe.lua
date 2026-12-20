-- Read-only: what is really at one place in the fort, for a picture (owner, 2026-12-08:
-- "Never draw something that doesn't exist. Use the available data on the location to
-- create an image prompt, also the mood and feelings of the dwarves").
-- Never changes the game. Fair play: only revealed tiles and units in plain sight.
-- `p`: save, site, and one of: zone (a zone building's id), unit (a unit id), name (part of a
-- unit's name), or x/y/z; radius (default 10).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local function readable(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,
 buildings={},workshops={},floor={},walls={},liquids={},plants={},dwarves={},others={},failed={}}
local function field(name,f) local ok,e=pcall(f);if not ok then out.failed[name]=tostring(e) end end
local function bump(t,k,n) if k then t[k]=(t[k] or 0)+(n or 1) end end

-- Where to look.
local cx,cy,cz,R=p.x,p.y,p.z,p.radius or 10
local x1,y1,x2,y2
if p.room_of then
 -- A dwarf's own bedroom (a portrait for their page): the bedroom zone assigned to them.
 local u=df.unit.find(p.room_of)
 if not u then error('No such dwarf') end
 local room
 for _,b in ipairs(df.global.world.buildings.all) do
  if not room and try(function() return b:getType()==df.building_type.Civzone and b.assigned_unit_id==u.id
     and b.type==df.civzone_type.Bedroom end) then room=b end
 end
 if not room then error('No room of their own') end
 p.zone=room.id
 out.subject={id=u.id,name=readable(u)}
 out.room_of=u.id
end
if p.zone then
 local z=df.building.find(p.zone)
 if not z then error('No such zone') end
 x1,y1,x2,y2,cz=z.x1,z.y1,z.x2,z.y2,z.z
 cx,cy=math.floor((x1+x2)/2),math.floor((y1+y2)/2)
 if p.radius then x1,y1,x2,y2=nil,nil,nil,nil end  -- A hall of many zones: look around its centre instead.
 out.place='zone'
elseif p.unit or p.name then
 local found
 if p.unit then found=df.unit.find(p.unit) end
 if not found and p.name then
  for _,u in ipairs(df.global.world.units.active) do
   if not found and u.name.has_name and dfhack.df2utf(dfhack.translation.translateName(u.name)):find(p.name,1,true) then found=u end
  end
 end
 if not found or found.flags1.inactive then error('Not in sight') end
 local d=dfhack.maps.getTileFlags(found.pos.x,found.pos.y,found.pos.z)
 if not d or d.hidden or found.flags1.hidden_in_ambush then error('Not in sight') end
 cx,cy,cz=found.pos.x,found.pos.y,found.pos.z
 out.subject={id=found.id,name=readable(found)}
 out.place='unit'
end
if not cx then error('No place given') end
x1,y1,x2,y2=x1 or cx-R,y1 or cy-R,x2 or cx+R,y2 or cy+R
out.centre={x=cx,y=cy,z=cz}
out.box={x1=x1,y1=y1,x2=x2,y2=y2}

local mx,my=dfhack.maps.getTileSize()
local function seen(x,y,z)
 local d=dfhack.maps.getTileFlags(x,y,z)
 return d and not d.hidden,d
end

-- The ground and walls of the place, and anything wet or growing there.
field('tiles',function()
 local outside,inside=0,0
 for x=math.max(0,x1),math.min(mx-1,x2) do
  for y=math.max(0,y1),math.min(my-1,y2) do
   local ok,d=seen(x,y,cz)
   if ok then
    if d.outside then outside=outside+1 else inside=inside+1 end
    if d.flow_size>0 then bump(out.liquids,d.liquid_type==df.tile_liquid.Magma and 'magma' or 'water') end
    local tt=dfhack.maps.getTileType(x,y,cz)
    if tt then
     local a=df.tiletype.attrs[tt]
     local shape,mat,special=df.tiletype_shape[a.shape],df.tiletype_material[a.material],df.tiletype_special[a.special]
     if shape=='WALL' then bump(out.walls,tostring(mat)..(special=='SMOOTH' and ' smooth' or ''))
     elseif shape=='FLOOR' or shape=='RAMP' or shape=='STAIR_UP' or shape=='STAIR_DOWN' or shape=='STAIR_UPDOWN' then
      bump(out.floor,tostring(mat)..(special=='SMOOTH' and ' smooth' or ''))
     elseif shape=='TREE' or shape=='TRUNK_BRANCH' or shape=='BRANCH' then bump(out.plants,'tree')
     elseif shape=='SHRUB' or shape=='SAPLING' then bump(out.plants,'shrub') end
     if shape=='STAIR_DOWN' or shape=='STAIR_UPDOWN' or shape=='RAMP' then bump(out.buildings,'Stairs or ramp') end
    end
   end
  end
 end
 out.outside=outside>inside
end)

-- Furniture, doors, hatches and workshops in the place, with the colour of their material.
field('buildings',function()
 for _,b in ipairs(df.global.world.buildings.all) do
  if b.z==cz and b.x2>=x1 and b.x1<=x2 and b.y2>=y1 and b.y1<=y2 and seen(b.centerx,b.centery,b.z) then
   local t=df.building_type[b:getType()]
   if t=='Workshop' or t=='Furnace' then
    bump(out.workshops,tostring(t=='Workshop' and df.workshop_type[b:getSubtype()] or df.furnace_type[b:getSubtype()]))
   elseif t~='Civzone' and t~='Stockpile' and t~='Construction' then
    bump(out.buildings,t)
    if not out.colours then out.colours={} end
    if not out.colours[t] then
     local mi=try(function() return dfhack.matinfo.decode(b.mat_type,b.mat_index) end)
     if mi and mi.material then local c=mi.material.basic_color;out.colours[t]=c[0]+((c[1] or 0)>0 and 8 or 0) end
    end
   end
  end
 end
end)

-- Who is there: dwarves of the hold with how they feel, and anyone or anything else.
local function band(u)
 local soul=u.status.current_soul
 if not soul then return nil end
 local s=soul.personality.stress
 if s>=90000 then return 'miserable' elseif s>=50000 then return 'unhappy'
 elseif s<=-25000 then return 'content' else return 'getting by' end
end
local function feeling(u)
 local soul=u.status.current_soul
 if not soul then return nil end
 local best
 for _,e in ipairs(soul.personality.emotions) do
  if not best or e.strength>best.strength then best=e end
 end
 if best then
  local th=try(function() return tostring(df.unit_thought_type[best.thought]) end)
  return {emotion=tostring(df.emotion_type[best.type]),about=th}
 end
end
field('units',function()
 for _,u in ipairs(df.global.world.units.active) do
  if math.abs(u.pos.z-cz)<=0 and u.pos.x>=x1 and u.pos.x<=x2 and u.pos.y>=y1 and u.pos.y<=y2
   and not u.flags1.inactive and not u.flags1.hidden_in_ambush and not try(dfhack.units.isDead,u) and seen(u.pos.x,u.pos.y,u.pos.z) then
   if try(dfhack.units.isCitizen,u) then
    if #out.dwarves<24 then
     table.insert(out.dwarves,{id=u.id,name=readable(u),child=(try(dfhack.units.isChild,u) or try(dfhack.units.isBaby,u)) and true or false,
      soldier=u.military.squad_id>=0,band=band(u),feeling=feeling(u),
      job=try(function() return u.job.current_job and tostring(df.job_type[u.job.current_job.job_type]) end)})
    end
   else
    local raw=df.creature_raw.find(u.race)
    local what=raw and raw.name[0] or '?'
    -- Hostile only as the dwarves can see it: an invader, the walking dead, or a great beast by its
    -- kind. Never isGreatDanger, which also knows a night creature hiding among the guests.
    local caste=raw and raw.caste[u.caste]
    local great=false
    for _,f in ipairs({'MEGABEAST','SEMIMEGABEAST','FEATURE_BEAST','TITAN','DEMON','UNIQUE_DEMON'}) do
     if try(function() return caste.flags[f] end) then great=true end
    end
    local hostile=(try(dfhack.units.isInvader,u) or try(dfhack.units.isUndead,u) or great) and true or false
    local key=what..(hostile and ' (hostile)' or '')
    bump(out.others,key)
    if great then out.beasts=out.beasts or {};table.insert(out.beasts,{name=readable(u),race=what}) end
   end
  end
 end
end)
print('SCENE_RESULT:'..require('json').encode(out))
