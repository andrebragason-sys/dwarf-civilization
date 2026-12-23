-- Crafting by turns (0.100.440). Most dwarves long to make something with their own hands, and one craftsdwarf's workshop served eighty
-- of them, its jobs taken by the two or three who are always there first. As a player sets it on the workshop's own page, only those
-- who have longed for it most and are free may work there, twelve at a time; the list is made anew each day.
-- `p`: save, site, act, on (false: the workshops are open to all again).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={shops=0,longing=0,chosen=0}
local shops={} for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 if w:getSubtype()==df.workshop_type.Craftsdwarfs and w:getBuildStage()==w:getMaxBuildStage() then shops[#shops+1]=w end end
out.shops=#shops
local kitchen={} for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_KITCHEN) do for _,id in ipairs(w.profile.permitted_workers) do kitchen[id]=true end end
local want={}
if p.on then for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local soul=u.status.current_soul
 if soul and dfhack.units.isAdult(u) and u.mood<0 and not kitchen[u.id] and #(dfhack.units.getNoblePositions(u) or {})==0 then
  for _,n in ipairs(soul.personality.needs) do if df.need_type[n.id]=='CraftObject' and n.focus_level<-999 then
   out.longing=out.longing+1
   want[#want+1]={id=u.id,f=n.focus_level-(u.job.current_job and 0 or 20000)} break end end   -- those with nothing to do first
 end
end end
-- A dwarf in a strange mood must be able to claim any workshop: while one is, all stand open.
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do if u.mood>=0 and u.mood<=df.mood_type.Possessed then want={} out.mood=true end end
table.sort(want,function(a,b) if a.f~=b.f then return a.f<b.f end return a.id<b.id end)
for _,w in ipairs(shops) do
 if p.act then
  local list=w.profile.permitted_workers
  for i=#list-1,0,-1 do list:erase(i) end
  for i=1,math.min(12,#want) do list:insert('#',want[i].id) end
 end
end
out.chosen=math.min(12,#want)
print('CRAFTERS_RESULT:'..json.encode(out))
