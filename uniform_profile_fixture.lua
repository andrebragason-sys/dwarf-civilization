-- Real DF structures, detached from the world; all mutable global targets shadowed.
local native_df=df
local position=native_df.squad_position:new()
local ok,err=pcall(function()
 local soldier={id=11,military={squad_id=7,squad_position=1},uniform={pickup_flags={}}}
 position.occupant=100
 local squad={id=7,entity_id=9,positions={position},ammo={update={}}}
 local df=setmetatable({
  global={pause_state=true,plotinfo={site_id=1,group_id=9,equipment={update={}}},
   world={cur_savegame={save_dir='fixture'},squads={all={squad}}}},
  squad={find=function()return squad end},unit={find=function()return soldier end},
  historical_figure={find=function()return {unit_id=11}end}}, {__index=native_df})
 local dfhack=setmetatable({isMapLoaded=function()return true end,world={isFortressMode=function()return true end},
  units={getCitizens=function()return {soldier}end}}, {__index=dfhack})
 local function execute(p)
 -- UNIFORM_SOURCE_INSERT
 end
 local p={save='fixture',site=1,mode='inspect_return'}
 local initial=execute(p)
 assert(initial.supported and initial.positions[1].empty,'Constructor is not the expected empty profile')
 p.mode='configure';p.allow_changes=true;p.context_verified=true;p.signature=initial.signature
 p.unit_id=11;p.squad_id=7;p.position=1
 execute(p)
 p.mode='inspect_return'
 local configured=execute(p)
 assert(configured.positions[1].configured and not configured.positions[1].empty)
 assert(soldier.uniform.pickup_flags.update)
 for _,name in ipairs({'weapon','armor','pants','helm','gloves','shoes','shield'}) do
  assert(squad.ammo.update[name] and df.global.plotinfo.equipment.update[name])
 end
 -- Repeating against an existing profile must leave all specifications intact.
 p.mode='configure';p.signature=configured.signature
 execute(p)
 p.mode='inspect_return'
 assert(execute(p).signature==configured.signature)
 print('UNIFORM_FIXTURE_OK')
end)
-- Pointer vectors do not own/delete their pointed-to specifications automatically.
for _,specs in ipairs(position.equipment.uniform) do
 for index=#specs-1,0,-1 do local spec=specs[index];specs:erase(index);spec:delete() end
end
position:delete()
if not ok then error(err)end
