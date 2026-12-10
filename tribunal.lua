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
  local rec={alive=here(u) and true or false,
   citizen=(u and dfhack.units.isCitizen(u)) and true or false,
   profession=u and dfhack.units.getProfessionName(u) or nil}
  -- Their people, as their sheet shows it, and whether we are at war with them, as the
  -- civilizations screen shows it (0.100.62: death for a spy only on behalf of an enemy).
  pcall(function()
   local e=df.historical_entity.find(u.civ_id)
   if e then
    rec.people=dfhack.df2utf(dfhack.translation.translateName(e.name,true))
    local ours=df.historical_entity.find(df.global.plotinfo.civ_id)
    rec.at_war=false
    for _,d in ipairs(ours.relations.diplomacy.state) do
     if d.group_id==e.id then
      local st=df.diplomacy_state_type[d.relation]
      rec.relation=st
      rec.at_war=(st=='TotalWar' or st=='Skirmishing')
     end
    end
   end
  end)
  out.units[tostring(id)]=rec
 end
elseif p.mode=='execute' then
 -- At most two squads, the fullest, are sent (0.100.59): with the order on every squad, all nine
 -- squads (57 of the fort's 63 citizens) stood on duty for hours and the fort's work stopped,
 -- the smoothing of the sealed shaft with it. The order is withdrawn from any other squad.
 local u=df.unit.find(p.id)
 local ours={}
 for _,squad in ipairs(df.global.world.squads.all) do
  if squad.entity_id==df.global.plotinfo.group_id then
   local members=0
   for _,pos in ipairs(squad.positions) do if pos.occupant~=-1 then members=members+1 end end
   table.insert(ours,{squad=squad,members=members})
  end
 end
 table.sort(ours,function(a,b) return a.members>b.members end)
 local function holds(squad)
  for i,o in ipairs(squad.orders) do
   if df.squad_order_kill_listst:is_instance(o) and o.title==TITLE then
    for _,t in ipairs(o.units) do if t==p.id then return i end end
   end
  end
 end
 local given,withdrawn=0,0
 for rank,s in ipairs(ours) do
  local i=holds(s.squad)
  local send=here(u) and rank<=(p.squads or 2) and s.members>0
  if send and not i and p.act then
   local o=df.squad_order_kill_listst:new()
   o.year=df.global.cur_year;o.year_tick=df.global.cur_year_tick
   o.title=TITLE
   o.units:insert('#',p.id)
   s.squad.orders:insert('#',o)
   given=given+1
  elseif send and i then given=given+1
  elseif not send and i and p.act then
   local o=s.squad.orders[i];s.squad.orders:erase(i);o:delete();withdrawn=withdrawn+1
  end
 end
 out.squads=given;out.withdrawn=withdrawn
 out.status=not here(u) and 'gone' or (given>0 and 'ordered' or 'no squad')
elseif p.mode=='pardon' then
 -- A death sentence set aside (0.100.62): the Moot's order on this unit is withdrawn from every squad.
 local n=0
 for _,squad in ipairs(df.global.world.squads.all) do
  for i=#squad.orders-1,0,-1 do
   local o=squad.orders[i]
   if df.squad_order_kill_listst:is_instance(o) and o.title==TITLE then
    local hit=false for _,t in ipairs(o.units) do if t==p.id then hit=true end end
    if hit and p.act then squad.orders:erase(i);o:delete();n=n+1 end
   end
  end
 end
 out.status='pardoned';out.withdrawn=n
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
  -- The game takes the citizenship away as the exile walks off the map, not at once (0.100.69: the
  -- mayor was reported 'failed' and was gone from the map minutes later).
  out.status=ok and 'exiled' or 'failed'
  if not ok then out.error=tostring(err) end
 else out.status='would exile' end
end
print('TRIBUNAL_RESULT:'..json.encode(out))
