local json=require('json')
local out={squads={}}
for _,id in ipairs({341,358}) do
 local sq=df.squad.find(id)
 local s={id=id,activity=sq.activity,cur_routine_idx=sq.cur_routine_idx,members={}}
 pcall(function() s.routine=sq.schedule[sq.cur_routine_idx].name end)
 pcall(function() local m=sq.schedule[sq.cur_routine_idx].month[df.global.cur_year_tick//33600]
   s.month={sleep_mode=m.sleep_mode,uniform_mode=m.uniform_mode,orders=#m.orders} end)
 for _,pos in ipairs(sq.positions) do if pos.occupant~=-1 then
  local hf=df.historical_figure.find(pos.occupant); local u=hf and df.unit.find(hf.unit_id)
  if u then
   local inv={}
   for _,it in ipairs(u.inventory) do table.insert(inv,{mode=it.mode,item=df.item_type[it.item:getType()]}) end
   local m={id=u.id,inv=inv,uniform_items=#pos.equipment.uniform[0]}
   pcall(function() m.uniform_items=0 for k=0,6 do m.uniform_items=m.uniform_items+#pos.equipment.uniform[k] end end)
   pcall(function() m.wounds=#u.body.wounds m.pain=u.counters.pain m.unconscious=u.counters.unconscious end)
   pcall(function() m.job=u.job.current_job and df.job_type[u.job.current_job.job_type] end)
   pcall(function() m.cur_uniform=u.military.cur_uniform m.pickup=u.military.pickup_flags.whole end)
   table.insert(s.members,m)
  end end end
 table.insert(out.squads,s)
end
print('SOLDIERS_RESULT:'..json.encode(out))
