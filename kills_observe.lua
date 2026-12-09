-- Read-only: every death at the fort the game records (Death incidents), sorted into who died and
-- by whose hand, for the charts of foes and their fates (owner, 2026-12-09). Never changes the game.
-- Fair play: a death by drained blood never names a side for its killer (the dwarves do not know).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local GREAT={'TITAN','MEGABEAST','FEATURE_BEAST','SEMIMEGABEAST','UNIQUE_DEMON','DEMON'}
local function side(u)
 if not u then return 'unknown' end
 if try(dfhack.units.isCitizen,u) or try(dfhack.units.isResident,u) then return 'ours' end
 local raw=df.creature_raw.find(u.race); local caste=raw and raw.caste[u.caste]
 for _,f in ipairs(GREAT) do if try(function() return caste.flags[f] end) then return f=='FEATURE_BEAST' and 'forgotten beast' or 'great beast' end end
 if try(dfhack.units.isUndead,u) then return 'undead' end
 if try(dfhack.units.isInvader,u) or u.flags1.active_invader or u.flags1.invader_origin then return 'enemy' end
 if try(dfhack.units.isVisitor,u) or try(dfhack.units.isMerchant,u) or try(dfhack.units.isDiplomat,u) then return 'guest' end
 if u.civ_id==df.global.plotinfo.civ_id and u.civ_id~=-1 and u.race==df.global.plotinfo.race_id then return 'ours' end  -- A citizen who has since died.
 if try(dfhack.units.isAnimal,u) or try(dfhack.units.isWildlife,u) then return 'animal' end
 return 'other'
end
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,deaths={}}
for _,inc in ipairs(df.global.world.incidents.all) do
 if try(function() return df.incident_type[inc.type]=='Death' end) and inc.site==p.site then
  local cause=try(function() return df.death_type[inc.death_cause] end)
  local v=df.unit.find(inc.victim)
  local k=(cause~='DRAIN_BLOOD') and df.unit.find(inc.criminal) or nil
  table.insert(out.deaths,{year=inc.event_year,tick=inc.event_time,victim=side(v),killer=cause=='DRAIN_BLOOD' and 'unknown' or (k and side(k) or 'none'),cause=cause})
 end
end
print('KILLS_RESULT:'..require('json').encode(out))
