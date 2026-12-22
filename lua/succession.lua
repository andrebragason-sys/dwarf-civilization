-- Stand-ins for the key jobs (0.100.368; owner 2026-12-22 10:09: "implement number 9 [a trained stand-in for every key
-- job], this should happen after fort is larger than 60 citizens"). Reads who is best at each key job and practises a
-- stand-in as a player would: the labour switched on, and one workshop of a craft that has two or more kept for the
-- master, the stand-in and two more, so the work makes a few dwarves good instead of everybody poor at it.
-- `p`: save, site, act, posts={{key,skill,labor,office,shop,near (related skills, when nobody has the skill itself)}}, keep={key=unit id}, unfit={ids}, school={key=building id}
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={posts={},citizens=0}
local unfit={} for _,id in ipairs(p.unfit or {}) do unfit[id]=true end
local people={}
for _,u in ipairs(dfhack.units.getCitizens(true)) do
 out.citizens=out.citizens+1
 if dfhack.units.isAdult(u) then people[#people+1]=u end
end
local holders={}   -- office code -> unit id
local ent=df.historical_entity.find(df.global.plotinfo.group_id)
local in_office={}
if ent then
 local pos={} for _,x in ipairs(ent.positions.own) do pos[x.id]=x end
 for _,a in ipairs(ent.positions.assignments) do
  local x=pos[a.position_id]
  local hf=x and a.histfig>=0 and df.historical_figure.find(a.histfig)
  local u=hf and df.unit.find(hf.unit_id)
  if u and dfhack.units.isAlive(u) then holders[x.code]=u.id in_office[u.id]=true end
 end
end
local function soldier(u) return u.military.squad_id~=-1 end
local function name(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end
local function level(u,s) return dfhack.units.getNominalSkill(u,s,true) end
local function points(u,s) return dfhack.units.getExperience(u,s,true) end
local used={}
for _,post in ipairs(p.posts or {}) do
 local s=df.job_skill[post.skill]
 local rec={key=post.key,office=post.office,skill=post.skill}
 if s then
  local list={}
  for _,u in ipairs(people) do if not unfit[u.id] then local near=0 for _,k in ipairs(post.near or {}) do if df.job_skill[k] then near=near+level(u,df.job_skill[k]) end end list[#list+1]={u=u,l=level(u,s),x=points(u,s),n=near} end end
  table.sort(list,function(a,b) if a.l~=b.l then return a.l>b.l end if a.x~=b.x then return a.x>b.x end if a.n~=b.n then return a.n>b.n end return a.u.id<b.u.id end)
  local master
  if post.office then master=holders[post.office] and df.unit.find(holders[post.office]) else master=list[1] and list[1].l>0 and list[1].u or nil end
  if master then rec.master={id=master.id,name=name(master),level=level(master,s)} end
  local pick
  local function fit(u) return u and dfhack.units.isAlive(u) and dfhack.units.isCitizen(u) and dfhack.units.isAdult(u)
   and not unfit[u.id] and not (master and u.id==master.id) and not in_office[u.id] and not used[u.id] end
  local kept=p.keep and p.keep[post.key] and df.unit.find(p.keep[post.key])
  if fit(kept) and not soldier(kept) then pick=kept end   -- once chosen, the stand-in stays: practice takes years
  if not pick then for _,c in ipairs(list) do if fit(c.u) and not soldier(c.u) then pick=c.u break end end end
  if pick then
   used[pick.id]=true
   rec.standin={id=pick.id,name=name(pick),level=level(pick,s)}
   local lab=post.labor and df.unit_labor[post.labor]
   if lab and not pick.status.labors[lab] then rec.labour_on=true if p.act then pick.status.labors[lab]=true end end
  end
  rec.able=0 for _,c in ipairs(list) do if c.l>=5 then rec.able=rec.able+1 end end
  -- The school shop: only where the craft has two or more shops, so the others stay open to everybody.
  if post.shop and pick then
   local shops={}
   local T=post.furnace and df.furnace_type[post.shop] or df.workshop_type[post.shop]
   for _,b in ipairs(df.global.world.buildings.other[post.furnace and 'FURNACE_ANY' or 'WORKSHOP_ANY']) do
    if b:getSubtype()==T and b:getBuildStage()==b:getMaxBuildStage() then shops[#shops+1]=b end
   end
   table.sort(shops,function(a,b) return a.id<b.id end)
   local school for _,b in ipairs(shops) do if p.school and b.id==p.school[post.key] then school=b end end
   if #shops>=2 then
    school=school or shops[#shops]
    local want,has={},{}
    if master then want[#want+1]=master.id has[master.id]=true end
    if not has[pick.id] then want[#want+1]=pick.id has[pick.id]=true end
    for _,c in ipairs(list) do if #want<4 and not has[c.u.id] and not soldier(c.u) and not in_office[c.u.id] then want[#want+1]=c.u.id has[c.u.id]=true end end
    local same=#school.profile.permitted_workers==#want
    if same then for _,id in ipairs(school.profile.permitted_workers) do if not has[id] then same=false end end end
    rec.school={id=school.id,x=school.centerx,y=school.centery,z=school.z,workers=#want}
    if not same then
     rec.school.changed=true
     if p.act then school.profile.permitted_workers:resize(0) for _,id in ipairs(want) do school.profile.permitted_workers:insert('#',id) end end
    end
   elseif school and #school.profile.permitted_workers>0 then   -- the second shop is gone: open the last one again
    if p.act then school.profile.permitted_workers:resize(0) end
    rec.opened=true
   end
  end
 else rec.error='unknown skill' end
 table.insert(out.posts,rec)
end
print('SUCCESSION_RESULT:'..json.encode(out))
