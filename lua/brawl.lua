-- Brawls among our own (0.100.26; owner, 2026-12-09 17:17: "A lot of dwarves died of
-- suffocation, read up on what we can do about it and improve"; 17:26: "That fix feels a bit
-- like cheating ... let's address the underlying causes in an ingame appropriate manner").
-- Since 263, 51 of our dwarves suffocated, almost all in fist fights with their own: punches and
-- grips to the neck. The game keeps a fight as a Conflict activity, and bystanders join it
-- ("This is my fight too") until it is a melee. As players do (Steam: "forbid all doors
-- surrounding the fighting"), the doors near a fight are locked while it lasts, so no one else
-- walks in to take a side, and opened again when it is over. Nothing else is touched: the fight
-- itself runs its course. `p`: save, site, act, locked (door ids this rule locked before).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local RADIUS=12
local out={brawls={},fights=0,locked={},unlocked={},skipped={}}
local condemned={}
for _,id in ipairs(p.condemned or {}) do condemned[id]=true end
local function units_of(obj,acc)
 -- Every unit id named in an activity event's sides (their layout differs between versions).
 pcall(function()
  for k,v in pairs(obj) do
   if k=='unit_ids' or k=='units' then for _,id in ipairs(v) do acc[id]=true end
   elseif type(v)=='userdata' and (k=='sides' or tostring(k):find('side')) then
    for _,side in ipairs(v) do units_of(side,acc) end
   end
  end
 end)
end
local spots={}
for _,a in ipairs(df.global.world.activities.all) do
 if a.type==df.activity_entry_type.Conflict then
  out.fights=out.fights+1
  local ids={}
  for _,ev in ipairs(a.events) do units_of(ev,ids) end
  local ours,foe,names,where,why=0,false,{},nil,{}
  for id,_ in pairs(ids) do
   local u=df.unit.find(id)
   if u and not dfhack.units.isDead(u) then
    if dfhack.units.isDanger(u) or dfhack.units.isInvader(u) then foe=true;why[#why+1]='danger:'..dfhack.df2utf(dfhack.units.getReadableName(u)) end
    -- The Moot's sentence carried out (0.100.55): the squads killing a condemned citizen is no
    -- brawl, and the doors locked round it kept the soldiers from him.
    if condemned[id] then foe=true end
    if dfhack.units.isCitizen(u) then ours=ours+1;where=where or {x=u.pos.x,y=u.pos.y,z=u.pos.z} end
    -- Anyone not of the fort (a giant rat, a wild beast, a visitor): no brawl among our own.
    if not dfhack.units.isCitizen(u) and not (dfhack.units.isResident and dfhack.units.isResident(u)) then foe=true;why[#why+1]='outsider:'..dfhack.df2utf(dfhack.units.getReadableName(u)) end
    if #names<8 then table.insert(names,dfhack.df2utf(dfhack.units.getReadableName(u))) end
   end
  end
  -- Two of ours at least, and nobody else (0.100.33: a dwarf against a giant rat was taken
  -- for a brawl and 85 doors were locked around it).
  if ours>=2 and not foe and where then
   table.insert(out.brawls,{id=a.id,citizens=ours,people=names,where=where})
   table.insert(spots,where)
  end
  -- Fights of ours set aside because someone else is in them (0.100.77): told, so a missed brawl
  -- can be understood (the manager was choked by the militia commander on 19 Timber 268 and no
  -- brawl was seen).
  if ours>=2 and foe and #out.skipped<6 then
   table.insert(out.skipped,{id=a.id,citizens=ours,why={why[1],why[2],why[3]}})
  end
 end
end
-- Doors near a fight: locked (forbidden) while it lasts. Never a door that was already locked.
local mine={}
for _,id in ipairs(p.locked or {}) do mine[id]=true end
local near={}
for _,d in ipairs(df.global.world.buildings.other.DOOR) do
 for _,s in ipairs(spots) do
  if math.abs(d.z-s.z)<=1 and math.abs(d.centerx-s.x)<=RADIUS and math.abs(d.centery-s.y)<=RADIUS then near[d.id]=d end
 end
end
if p.act then
 for id,d in pairs(near) do
  if not d.door_flags.forbidden then d.door_flags.forbidden=true;table.insert(out.locked,id)
  elseif mine[id] then table.insert(out.locked,id) end
 end
 -- Doors this rule locked for a fight now over: opened again.
 for id,_ in pairs(mine) do
  if not near[id] then
   local d=df.building.find(id)
   if d and df.building_doorst:is_instance(d) and d.door_flags.forbidden then d.door_flags.forbidden=false end
   table.insert(out.unlocked,id)
  end
 end
end
print('BRAWL_RESULT:'..json.encode(out))
