-- Read-only: the great dangers the dwarves can see. Never changes the game.
-- Titans, megabeasts, forgotten beasts, demons, werebeasts in their beast shape,
-- necromancers, the walking dead and invaders: alive or slain, still on the map
-- or gone, and where they are when the spot is one the dwarves have revealed.
-- Fair play: citizens and residents are never listed (a cursed one is unknown to
-- the dwarves), a creature on a hidden tile or lying in ambush is "unseen", and
-- a killer is never read for a death by drained blood.
-- `p` (save, site) is supplied by the Python wrapper.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local function native(n) return dfhack.df2utf(dfhack.translation.translateName(n)) end
local function english(n) return dfhack.df2utf(dfhack.translation.translateName(n,true)) end
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,beasts={},invaders={},undead={seen=0,slain=0}}

local GREAT={'TITAN','MEGABEAST','FEATURE_BEAST','SEMIMEGABEAST','UNIQUE_DEMON','DEMON'}
local KIND={TITAN='titan',MEGABEAST='megabeast',FEATURE_BEAST='forgotten beast',SEMIMEGABEAST='great beast',
 UNIQUE_DEMON='demon',DEMON='demon'}

local function ours(u)
 return try(dfhack.units.isCitizen,u) or try(dfhack.units.isResident,u) or try(dfhack.units.isFortControlled,u)
end

local function seen_at(u)
 -- Where the dwarves could see it: on the map, not lying in ambush, not on a hidden tile.
 if u.flags1.inactive or u.flags1.hidden_in_ambush then return nil end
 local d=try(function() return dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z) end)
 if not d or d.hidden then return nil end
 return {x=u.pos.x,y=u.pos.y,z=u.pos.z,surface=d.outside and true or false}
end

local function kind_of(u,raw,caste)
 for _,f in ipairs(GREAT) do
  if try(function() return caste.flags[f] end) then return KIND[f] end
 end
 local race=raw and raw.name[0] or ''
 if race:lower():match('^were') then return 'werebeast' end
 local readable=try(function() return dfhack.units.getReadableName(u) end) or ''
 if readable:lower():find('necromancer') then return 'necromancer' end
 return nil
end

local function victims(u)
 -- Deaths the game pins on this creature. Only for the beasts above, never a hidden killer.
 local list={}
 for _,inc in ipairs(df.global.world.incidents.all) do
  if #list>=20 then break end
  if inc.criminal==u.id and try(function() return df.incident_type[inc.type]=='Death' end)
   and df.death_type[inc.death_cause]~='DRAIN_BLOOD' then
   local v=df.unit.find(inc.victim)
   if v then table.insert(list,{name=native(v.name),citizen=try(dfhack.units.isCitizen,v) and true or false,
    year=inc.event_year,tick=inc.event_time}) end
  end
 end
 return list
end

for _,u in ipairs(df.global.world.units.all) do
 if not ours(u) then
  local raw=df.creature_raw.find(u.race)
  local caste=raw and raw.caste[u.caste]
  local kind=caste and kind_of(u,raw,caste)
  local dead=try(dfhack.units.isDead,u) and true or false
  if kind and #out.beasts<40 then
   local b={id=u.id,kind=kind,race=raw.name[0],alive=not dead,on_map=not u.flags1.inactive,
    name=u.name.has_name and native(u.name) or nil,name_english=u.name.has_name and english(u.name) or nil,
    readable=try(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end)}
   -- How it looks, in the game's own words (generated beasts are described at world creation).
   b.description=try(function() return dfhack.df2utf(caste.description) end)
   b.colour=try(function() return {raw.color[0],raw.color[1],raw.color[2]} end)
   if not dead then b.where=seen_at(u) end
   if dead then
    local inc=try(function() return df.incident.find(u.counters.death_id) end)
    if inc then
     -- A death on a tile the dwarves have never revealed is not known to them.
     local d=try(function() return dfhack.maps.getTileFlags(inc.pos.x,inc.pos.y,inc.pos.z) end)
     b.death_seen=(d and not d.hidden) and true or false
     b.cause=try(function() return df.death_type[inc.death_cause] end)
     b.died={year=inc.event_year,tick=inc.event_time}
     local k=df.unit.find(inc.criminal)
     if k then b.killed_by=dfhack.df2utf(dfhack.units.getReadableName(k)) end
    end
   end
   b.victims=try(victims,u) or {}
   table.insert(out.beasts,b)
  elseif (try(dfhack.units.isUndead,u)) and not kind then
   if dead then out.undead.slain=out.undead.slain+1 elseif seen_at(u) then out.undead.seen=out.undead.seen+1 end
  elseif try(dfhack.units.isInvader,u) or u.flags1.active_invader or u.flags1.invader_origin then
   local race=raw and raw.name[0] or '?'
   local row=out.invaders[race] or {seen=0,slain=0,gone=0}
   if dead then row.slain=row.slain+1
   elseif u.flags1.inactive then row.gone=row.gone+1
   elseif seen_at(u) then row.seen=row.seen+1 end
   out.invaders[race]=row
  end
 end
end
print('BEASTS_RESULT:'..require('json').encode(out))
