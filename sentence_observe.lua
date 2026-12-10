-- Read only: where the condemned are, and what the squads are doing about the Moot's kill orders.
local json=require('json')
local out={now={df.global.cur_year,df.global.cur_year_tick},targets={},squads={}}
local TITLE='Overseer: the Moot\'s sentence'
local targets={}
for _,squad in ipairs(df.global.world.squads.all) do
 if squad.entity_id==df.global.plotinfo.group_id then
  local s={id=squad.id,name=dfhack.translation and dfhack.translation.translateName(squad.name,true) or '',alias=squad.alias,orders={},members={},cur_alert=squad.cur_routine_idx}
  pcall(function() s.routine=squad.schedule[squad.cur_routine_idx] and dfhack.df2utf(squad.schedule[squad.cur_routine_idx].name) end)
  for _,o in ipairs(squad.orders) do
   local r={type=tostring(o._type),title=o.title}
   if df.squad_order_kill_listst:is_instance(o) then r.units={} for _,t in ipairs(o.units) do table.insert(r.units,t) targets[t]=true end end
   table.insert(s.orders,r)
  end
  for _,pos in ipairs(squad.positions) do if pos.occupant~=-1 then
   local hf=df.historical_figure.find(pos.occupant)
   local u=hf and df.unit.find(hf.unit_id)
   if u then
    local job=u.job.current_job and df.job_type[u.job.current_job.job_type] or nil
    local m={id=u.id,pos={u.pos.x,u.pos.y,u.pos.z},job=job,alive=not dfhack.units.isDead(u)}
    pcall(function() m.weapon=false for _,it in ipairs(u.inventory) do if it.mode==df.unit_inventory_item.T_mode.Weapon then m.weapon=true end end end)
    pcall(function() m.order=u.military.cur_uniform end)
    pcall(function() m.mood=u.mood end)
    m.unconscious=u.flags1.has_mood or nil
    table.insert(s.members,m)
   end
  end end
  table.insert(out.squads,s)
 end
end
for t,_ in pairs(targets) do
 local u=df.unit.find(t)
 local r={id=t,found=u and true or false}
 if u then
  r.pos={u.pos.x,u.pos.y,u.pos.z};r.dead=dfhack.units.isDead(u);r.active=dfhack.units.isActive(u)
  r.citizen=dfhack.units.isCitizen(u);r.job=u.job.current_job and df.job_type[u.job.current_job.job_type] or nil
  r.hidden_flags={caged=u.flags1.caged,chained=u.flags1.chained,inactive=u.flags1.inactive,on_ground=u.flags1.on_ground}
  r.squad=u.military.squad_id
  pcall(function() r.walkgroup=dfhack.maps.getWalkableGroup(u.pos) end)
  pcall(function() local b=dfhack.buildings.findAtTile(u.pos) r.building=b and df.building_type[b:getType()] end)
  local p={}
  for _,pos in ipairs(df.global.plotinfo.main.fortress_entity.positions.assignments) do
   if pos.histfig==u.hist_figure_id then table.insert(p,pos.position_id) end end
  r.posts=p
 end
 table.insert(out.targets,r)
end
print('SENTENCE_RESULT:'..json.encode(out))
