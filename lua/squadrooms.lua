-- Rooms for every squad (0.100.331; owner 2026-12-21 16:38: "the harness should be building and setting these things up
-- automatically by now"). Every squad with soldiers trains in a barracks (the one with fewest squads), and a squad of
-- marksdwarves (ammunition in its kit) also trains at every archery range, as the squad screen gives rooms.
-- The game crashed twice 'while saving buildings' after DFHack's room call gave a squad a room (12-17, 12-19): each time
-- the squad or the zone had been made minutes before and never saved. A squad given old rooms on 2026-12-21 saved
-- cleanly (autosave 3, 17:03). So a room is given only when both the squad and the zone were already there at the last
-- save: each is noted when first seen (all that is there when the game is loaded counts as saved), and p.last_save is
-- the game tick of the last save the overseer saw.
-- `p`: save, site, act, last_save (game tick, or nil when none seen since this game was loaded).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local now=df.global.cur_year*403200+df.global.cur_year_tick
local born=rawget(_G,'claude_born')
local loaded=false
if not born then born={squad={},zone={}};rawset(_G,'claude_born',born);loaded=true end
local function seen(kind,id) if born[kind][id]==nil then born[kind][id]=loaded and -1 or now end return born[kind][id] end
local function saved(kind,id) local t=seen(kind,id) return t==-1 or (p.last_save and t<p.last_save) end
local out={assigned={},waiting={},squads=0}
local barracks,ranges={},{}
for _,b in ipairs(df.global.world.buildings.other.ACTIVITY_ZONE) do
 if b.type==df.civzone_type.Barracks then table.insert(barracks,b) elseif b.type==df.civzone_type.ArcheryRange then table.insert(ranges,b) end
 seen('zone',b.id)
end
local function has(zone,sid) for _,i in ipairs(zone.squad_room_info) do if i.squad_id==sid and i.mode.train then return true end end return false end
local function load(zone) local n=0 for _,i in ipairs(zone.squad_room_info) do if i.mode.train then n=n+1 end end return n end
local function give(sq,zone,what)
 if not (saved('squad',sq.id) and saved('zone',zone.id)) then table.insert(out.waiting,{squad=sq.id,zone=zone.id,why='not saved yet'}) return end
 if not p.act then table.insert(out.assigned,{squad=sq.id,zone=zone.id,what=what,look=true}) return end
 local ok=pcall(dfhack.military.updateRoomAssignments,sq.id,zone.id,{train=true})
 if ok and has(zone,sq.id) then table.insert(out.assigned,{squad=sq.id,zone=zone.id,what=what}) end
end
local ent=df.historical_entity.find(df.global.plotinfo.group_id)
for _,sid in ipairs(ent and ent.squads or {}) do
 local sq=df.squad.find(sid)
 if sq then
  seen('squad',sq.id)
  local members=0 for _,pos in ipairs(sq.positions) do if pos.occupant>=0 then members=members+1 end end
  if members>0 then
   out.squads=out.squads+1
   local trains=false
   for _,z in ipairs(barracks) do if has(z,sq.id) then trains=true end end
   if not trains and #barracks>0 then
    local best for _,z in ipairs(barracks) do if not best or load(z)<load(best) then best=z end end
    give(sq,best,'barracks')
   end
   if #sq.ammo.ammunition>0 then
    for _,z in ipairs(ranges) do if not has(z,sq.id) then give(sq,z,'archery range') end end
   end
  end
 end
end
print('SQUADROOMS_RESULT:'..json.encode(out))
