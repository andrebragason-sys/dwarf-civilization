-- Read-only: what the fort's justice knows (owner, 2026-12-08: "only know what the dwarves know, and when
-- they find out ... these can become big revelations"). For each crime the fort has recorded: its kind,
-- who did it, whom the fort accused, whether it was discovered and the flags of its trial; the
-- interrogations' findings (counterintelligence) are counted. Fair play is decided in Python
-- (fortress_masks.py): a hidden identity is told only once the fort itself has learned it.
-- Never changes the game. `p` (save, site) is supplied by the Python wrapper.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,crimes={}}
local crimes=try(function() return df.global.world.crimes.all end) or {}
if #crimes>0 then out.flag_names={} pcall(function() for k,_ in pairs(crimes[0].flags) do table.insert(out.flag_names,tostring(k)) end end) end
out.punishments=try(function() return #df.global.plotinfo.punishments end)
for i=0,#crimes-1 do
 local c=crimes[i]
 if c.site==p.site then
  local flags={}
  local ok=pcall(function() for k,v in pairs(c.flags) do if v==true then table.insert(flags,tostring(k)) end end end)
  table.insert(out.crimes,{id=c.id,kind=df.crime_type[c.mode],criminal=c.criminal,accused=c.accused,victim=c.victim,
   year=c.event_year,tick=c.event_time,discovered_year=c.discovered_year,discovered_tick=c.discovered_time,flags=flags,
   counterintelligence=try(function() return #c.counterintelligence end) or 0,witnesses=try(function() return #c.witnesses end) or 0,
   reports=try(function() return #c.reports end) or 0})
 end
end
print('JUSTICE_RESULT:'..require('json').encode(out))
