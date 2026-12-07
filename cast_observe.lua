-- Fixed read-only story observation: who lives here, what they are like, what
-- they made, and how watched citizens died. Optional fields are individually
-- guarded so one unsupported structure field cannot hide the rest.
-- `p` (save, site, watch) is supplied by the Python wrapper.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local function native(n) return dfhack.df2utf(dfhack.translation.translateName(n)) end
local function english(n) return dfhack.df2utf(dfhack.translation.translateName(n,true)) end
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,
 people={},artifacts={},dead={},failed_fields={}}
local function field(name,f,...)
 local ok,v=pcall(f,...)
 if ok then return v end
 out.failed_fields[name]=true;return nil
end
out.fort_name=try(function()
 local site=df.world_site.find(df.global.plotinfo.site_id)
 return {native=native(site.name),english=english(site.name)} end)
local citizens=dfhack.units.getCitizens(true,true)
local here={}
for _,u in ipairs(citizens) do if u.hist_figure_id~=-1 then here[u.hist_figure_id]=u.id end end
local KIN={SPOUSE=true,DECEASED_SPOUSE=true,LOVER=true,CHILD=true,MOTHER=true,FATHER=true}
for _,u in ipairs(citizens) do
 local person={id=u.id,name=native(u.name),profession=dfhack.units.getProfessionName(u,true)}
 person.name_english=field('name_english',english,u.name)
 person.age=field('age',function() return math.floor(dfhack.units.getAge(u)) end)
 person.sex=field('sex',function() return u.sex==0 and 'female' or u.sex==1 and 'male' or nil end)
 person.mood=field('mood',function() local m=df.mood_type[u.mood];if m~='None' and m~='Baby' then return m end end)
 -- What a dwarf in a strange mood is working at, and what the job still waits for
 -- (the same as the game shows the player on that dwarf's job).
 if person.mood then
  person.mood_work=field('mood_work',function()
   local job=u.job.current_job
   if not job then return {started=false,needs={}} end
   local needs={}
   for _,ji in ipairs(job.job_items) do
    local m=dfhack.matinfo.decode(ji.mat_type,ji.mat_index)
    table.insert(needs,{item=tostring(df.item_type[ji.item_type]),quantity=ji.quantity,material=m and m:toString() or nil})
   end
   return {started=true,job=df.job_type[job.job_type],gathered=#job.items,needs=needs}
  end)
 end
 person.in_squad=field('squad',function() return u.military.squad_id~=-1 end)
 local soul=u.status.current_soul
 if soul then
  person.traits=field('traits',function()
   local found={}
   local traits=soul.personality.traits
   for i=0,#traits-1 do
    local v=traits[i]
    if v>=76 or v<=24 then table.insert(found,{name=df.personality_facet_type[i],value=v}) end
   end
   table.sort(found,function(a,b) return math.abs(a.value-50)>math.abs(b.value-50) end)
   local top={};for i=1,math.min(4,#found) do top[i]=found[i] end;return top end)
  person.skills=field('skills',function()
   local found={}
   for _,s in ipairs(soul.skills) do
    if s.rating>0 then table.insert(found,{name=df.job_skill[s.id],rating=s.rating}) end
   end
   table.sort(found,function(a,b) return a.rating>b.rating end)
   local top={};for i=1,math.min(3,#found) do top[i]=found[i] end;return top end)
  person.feelings=field('feelings',function()
   local recent={}
   local emotions=soul.personality.emotions
   for i=#emotions-1,math.max(0,#emotions-40),-1 do
    local e=emotions[i]
    if #recent<3 and e.severity~=0 then
     table.insert(recent,{emotion=df.emotion_type[e.type],about=df.unit_thought_type[e.thought],
      year=e.year,tick=e.year_tick})
    end
   end
   return recent end)
 end
 person.kin=field('kin',function()
  local kin={}
  local hf=df.historical_figure.find(u.hist_figure_id)
  if hf then for _,link in ipairs(hf.histfig_links) do
   local kind=df.histfig_hf_link_type[link:getType()]
   local target=KIN[kind] and df.historical_figure.find(link.target_hf)
   if target and #kin<8 then
    table.insert(kin,{relation=kind,name=native(target.name),unit_id=here[link.target_hf]})
   end
  end end
  return kin end)
 table.insert(out.people,person)
end
field('artifacts',function()
 for _,a in ipairs(df.global.world.artifacts.all) do
  local item=a.item
  if item and #out.artifacts<60 and dfhack.items.getPosition(item) then
   table.insert(out.artifacts,{id=a.id,name=native(a.name),name_english=english(a.name),
    description=try(function() return dfhack.df2utf(dfhack.items.getDescription(item,0,true)) end)})
  end
 end
end)
for _,id in ipairs(p.watch or {}) do
 local u=df.unit.find(id)
 if u and dfhack.units.isDead(u) then
  local entry={id=id,name=native(u.name)}
  entry.cause=try(function() return df.death_type[df.incident.find(u.counters.death_id).death_cause] end)
  -- Fair play: a dwarf drained of blood is found dead with nobody seen doing it. The game
  -- knows the vampire; the dwarves do not, so the killer is not read for that death.
  if entry.cause~='DRAIN_BLOOD' then
   entry.killer=try(function()
    local k=df.unit.find(df.incident.find(u.counters.death_id).criminal)
    if k then return dfhack.df2utf(dfhack.units.getReadableName(k)) end end)
  end
  table.insert(out.dead,entry)
 end
end
print('CAST_RESULT:'..require('json').encode(out))
