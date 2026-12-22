-- What holds the fort back (0.100.393; the owner, 2026-12-22 16:32: "this sounds more like you playing the game than teaching
-- the harness to be smart about playing the game"). One quick look, as a player glances over the screens: who has nothing to
-- do, how many hold a pick and use it, how many tiles are marked, and how full each kind of workshop is. Reads only.
-- `p`: save, site.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={adults=0,idle=0,miners=0,mining=0,picks=0,spare_picks=0,marked=0,miners_at={},shops={}}
local DIG={Dig=true,CarveUpwardStaircase=true,CarveDownwardStaircase=true,CarveUpDownStaircase=true,CarveRamp=true,DigChannel=true}
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 if dfhack.units.isAdult(u) then
  out.adults=out.adults+1
  local j=u.job.current_job
  if not j and #u.social_activities==0 and #u.individual_drills==0 then out.idle=out.idle+1 end
  if u.status.labors.MINE then out.miners=out.miners+1
   if j and DIG[df.job_type[j.job_type]] then out.mining=out.mining+1
   elseif j then local k=df.job_type[j.job_type] out.miners_at[k]=(out.miners_at[k] or 0)+1 end end
 end
end
for _,i in ipairs(df.global.world.items.other.WEAPON) do
 local d=dfhack.items.getSubtypeDef(i:getType(),i:getSubtype()) local f=i.flags
 if d and d.skill_melee==df.job_skill.MINING and not (f.trader or f.removed or f.garbage_collect or f.forbid) then
  out.picks=out.picks+1
  if not dfhack.items.getHolderUnit(i) and not f.in_job then out.spare_picks=out.spare_picks+1 end end
end
for _,b in ipairs(df.global.world.map.map_blocks) do if b.flags.designated then
 for x=0,15 do for y=0,15 do if b.designation[x][y].dig~=df.tile_dig_designation.No then out.marked=out.marked+1 end end end end end
local function shop(name,w)
 local s=out.shops[name] or {built=0,busy=0,queued=0} out.shops[name]=s
 if w:getBuildStage()<w:getMaxBuildStage() then s.building=(s.building or 0)+1 return end
 s.built=s.built+1
 for _,j in ipairs(w.jobs) do if not j.flags.suspend then s.queued=s.queued+1 if dfhack.job.getWorker(j) then s.busy=s.busy+1 end end end
end
for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do shop(df.workshop_type[w:getSubtype()],w) end
for _,w in ipairs(df.global.world.buildings.other.FURNACE_ANY) do shop(df.furnace_type[w:getSubtype()],w) end
print('BOTTLENECK_RESULT:'..json.encode(out))
