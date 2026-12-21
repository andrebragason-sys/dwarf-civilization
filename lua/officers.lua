-- The hold's officers at their posts (0.100.336; owner 2026-12-21 18:48: "make sure that whoever is set to be manager and
-- bookkeeper and doctor aren't assigned any other work specially after the fort grows larger than the initial year/more
-- than 25 citizens"). Once the fort has more than p.min citizens, the dwarves holding the posts that manage production
-- (manager), keep the accounts (bookkeeper) and run the hospital (chief medical dwarf) are set, as the labour screen does,
-- to do only the work they are given: out of every work detail, every labour off, but the chief medical dwarf keeps the
-- healing labours. Someone who leaves such a post is let go back to ordinary work. A soldier is left in the squad.
-- `p`: save, site, act, min, freed (unit ids set free before, to let go when they no longer hold a post).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={officers={},let_go={},citizens=0}
local citizens=dfhack.units.getCitizens(true)
out.citizens=#citizens
local HEAL={'DIAGNOSE','SURGERY','BONE_SETTING','SUTURING','DRESSING_WOUNDS','FEED_WATER_CIVILIANS','RECOVER_WOUNDED'}
local DUTIES={MANAGE_PRODUCTION='manager',ACCOUNTING='bookkeeper',HEALTH_MANAGEMENT='chief medical dwarf'}
local held={}
local ent=df.historical_entity.find(df.global.plotinfo.group_id)
if ent then
 local pos={} for _,x in ipairs(ent.positions.own) do pos[x.id]=x end
 for _,a in ipairs(ent.positions.assignments) do
  local x=pos[a.position_id]
  if x and a.histfig>=0 then
   for resp,name in pairs(DUTIES) do
    local ok,v=pcall(function() return x.responsibilities[resp] end)
    if ok and v then
     local hf=df.historical_figure.find(a.histfig)
     local u=hf and df.unit.find(hf.unit_id)
     if u and dfhack.units.isAlive(u) and dfhack.units.isCitizen(u) then held[u.id]=held[u.id] or name end
    end
   end
  end
 end
end
local big=#citizens>(p.min or 25)
for id,post in pairs(held) do
 local u=df.unit.find(id)
 local rec={id=id,post=post,name=dfhack.df2utf(dfhack.units.getReadableName(u)),changed=false}
 if big then
  local keep={}
  if post=='chief medical dwarf' then for _,l in ipairs(HEAL) do keep[l]=true end end
  if p.act then
   if not u.flags4.only_do_assigned_jobs then u.flags4.only_do_assigned_jobs=true;rec.changed=true end
   for _,d in ipairs(df.global.plotinfo.labor_info.work_details) do
    for i=#d.assigned_units-1,0,-1 do if d.assigned_units[i]==id then d.assigned_units:erase(i);rec.changed=true end end
   end
   for i,on in pairs(u.status.labors) do
    local name=type(i)=='string' and i or df.unit_labor[i]   -- pairs() names the labours
    if name then
     local want=keep[name]==true
     if on~=want then u.status.labors[i]=want;rec.changed=true end
    end
   end
  end
  rec.labors=0 for _,on in pairs(u.status.labors) do if on==true then rec.labors=rec.labors+1 end end
 end
 table.insert(out.officers,rec)
end
-- Those set free before who hold no such post now go back to ordinary work.
for _,id in ipairs(p.freed or {}) do
 if not held[id] then
  local u=df.unit.find(id)
  if u and p.act and u.flags4.only_do_assigned_jobs then u.flags4.only_do_assigned_jobs=false;table.insert(out.let_go,id) end
 end
end
out.big=big
print('OFFICERS_RESULT:'..json.encode(out))
