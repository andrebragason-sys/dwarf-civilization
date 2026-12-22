-- Work for idle hands (0.100.421; the owner, 2026-12-22 22:28: "When so many dwarves are unoccupied we should be trying to have more
-- work they can take up doing on their own accord yes?, unless they are socialising (that is important too)").
-- Smoothing, engraving and gathering wait on short lists made when the fort was small: at Hallcages seven of 52 might polish, with
-- hundreds of such jobs waiting and a dozen dwarves standing about. Dwarves who do nothing now are put on the list of the work that
-- waits; when other work waits for want of hands, the last ones added are taken off again. Who talks, prays, plays, listens, drills
-- or rests is not idle and is left alone. `p`: save, site, act.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={adults=0,idle=0,company=0,waiting={},others=0,added={},taken_off=0,lists={}}
local all=dfhack.units.getCitizens(true,true)
local cook={} for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_KITCHEN) do for _,id in ipairs(w.profile.permitted_workers) do cook[id]=true end end
local idle={}
for _,u in ipairs(all) do if dfhack.units.isAdult(u) then
 out.adults=out.adults+1
 if not u.job.current_job then
  if #u.social_activities>0 or #u.individual_drills>0 then out.company=out.company+1
  else out.idle=out.idle+1
   if not u.status.labors.MINE and not cook[u.id] and (#all<=25 or #(dfhack.units.getNoblePositions(u) or {})==0) then idle[#idle+1]=u end end
 end
end end
local KIND={SmoothFloor='STONECUTTER',SmoothWall='STONECUTTER',DetailFloor='ENGRAVER',DetailWall='ENGRAVER',GatherPlants='HERBALIST'}
local link=df.global.world.jobs.list.next
while link do local j=link.item
 if j and not j.flags.suspend and not dfhack.job.getWorker(j) then local k=KIND[df.job_type[j.job_type]]
  if k then out.waiting[k]=(out.waiting[k] or 0)+1 else out.others=out.others+1 end end
 link=link.next
end
local share=out.idle/math.max(1,out.adults)
for _,d in ipairs(df.global.plotinfo.labor_info.work_details) do
 local labor=(d.allowed_labors.STONECUTTER and 'STONECUTTER') or (d.allowed_labors.ENGRAVER and 'ENGRAVER') or (d.allowed_labors.HERBALIST and 'HERBALIST')
 if labor and not d.allowed_labors.MINE and df.work_detail_mode[d.flags.mode]=='OnlySelectedDoesThis' then
  local on,alive={},{} for _,u in ipairs(all) do alive[u.id]=u end
  for k=#d.assigned_units-1,0,-1 do local id=d.assigned_units[k] if not alive[id] then if p.act then d.assigned_units:erase(k) end else on[id]=true end end
  local waits=out.waiting[labor] or 0
  if share>=0.1 and waits>=5 then
   -- As many as stand idle, but no more than there are pieces of work for, five to a dwarf.
   local room=math.min(math.ceil(waits/5),math.ceil(#idle*(labor=='HERBALIST' and 0.3 or 0.7)))
   for _,u in ipairs(idle) do if room<=0 then break end
    if not on[u.id] then room=room-1
     if p.act then d.assigned_units:insert('#',u.id) for l,yes in pairs(d.allowed_labors) do if yes then u.status.labors[l]=true end end end
     out.added[labor]=(out.added[labor] or 0)+1 end end
  elseif share<0.05 and out.others>=15 then
   local floor=math.max(3,math.ceil(out.adults*0.12))
   for k=#d.assigned_units-1,floor,-1 do if out.taken_off>=6 then break end
    local u=alive[d.assigned_units[k]] out.taken_off=out.taken_off+1
    if p.act then d.assigned_units:erase(k) if u then for l,yes in pairs(d.allowed_labors) do if yes then u.status.labors[l]=false end end end end end
  end
  out.lists[labor]=#d.assigned_units
 end
end
print('HANDS_RESULT:'..json.encode(out))
