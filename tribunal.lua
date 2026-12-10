-- The Moot's sentences (0.100.52; owner, 2026-12-10 11:52: "Have the moot decide the vampires fate, and
-- others in such cases, by arguing about the severity of their crimes and what punishment it deserves").
-- `p`: save, site, mode ('facts' | 'execute' | 'exile'), ids (facts) or id, act.
--   facts:   for each id, whether the unit lives here: alive, on the map, a citizen, its profession.
--   execute: every squad is given a kill order on the condemned, as the player gives one on the
--            unit's sheet; the squads carry it out in the game.
--   exile:   a citizen is sent away, as the game lets a fortress expel one (DFHack's emigration
--            tool, as the werebeast rule in defence.lua does).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local TITLE='Overseer: the Moot\'s sentence'
local out={status='ok'}
local function here(u) return u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) end
if p.mode=='facts' then
 out.units={}
 for _,id in ipairs(p.ids or {}) do
  local u=df.unit.find(id)
  out.units[tostring(id)]={alive=here(u) and true or false,
   citizen=(u and dfhack.units.isCitizen(u)) and true or false,
   profession=u and dfhack.units.getProfessionName(u) or nil}
 end
elseif p.mode=='execute' then
 local u=df.unit.find(p.id)
 if not here(u) then out.status='gone'
 else
  local squads,given=df.global.world.squads.all,0
  for _,squad in ipairs(squads) do
   if squad.entity_id==df.global.plotinfo.group_id then
    local has=false
    for _,o in ipairs(squad.orders) do
     if df.squad_order_kill_listst:is_instance(o) and o.title==TITLE then
      for _,t in ipairs(o.units) do if t==p.id then has=true end end
     end
    end
    local members=0
    for _,pos in ipairs(squad.positions) do if pos.occupant~=-1 then members=members+1 end end
    if not has and members>0 and p.act then
     local o=df.squad_order_kill_listst:new()
     o.year=df.global.cur_year;o.year_tick=df.global.cur_year_tick
     o.title=TITLE
     o.units:insert('#',p.id)
     squad.orders:insert('#',o)
     given=given+1
    elseif has then given=given+1 end
   end
  end
  out.status=given>0 and 'ordered' or 'no squad'
  out.squads=given
 end
elseif p.mode=='exile' then
 local u=df.unit.find(p.id)
 if not here(u) then out.status='gone'
 elseif not dfhack.units.isCitizen(u) then out.status='not a citizen'
 elseif p.act then
  local ok,err=pcall(function()
   if u.military.squad_id>=0 then pcall(dfhack.military.removeFromSquad,u.id) end
   local civ=df.global.plotinfo.main.fortress_entity.entity_links[0].target
   reqscript('emigration').desert(u,'wild',civ)
  end)
  out.status=(ok and not dfhack.units.isCitizen(u)) and 'exiled' or 'failed'
  if not ok then out.error=tostring(err) end
 else out.status='would exile' end
end
print('TRIBUNAL_RESULT:'..json.encode(out))
