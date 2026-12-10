-- The Moot's seats (0.100.44; owner, 2026-12-10 08:36: the councils are actual dwarves of the fort,
-- whoever holds the post that makes sense, or else the most skilled of those doing that work, each
-- speaking from their own character and feelings). Read only. `p`: save, site, recent, seats.
-- Each seat: key, positions (entity position codes, first held wins), skills (job_skill names),
-- labors (unit_labor names), professions (profession names), squad (soldiers only).
-- For every seated dwarf: what the game shows on their sheet: post or profession, best skills,
-- strongest facets, values, needs left unmet, recent feelings, stress, what they are doing now.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local now=df.global.cur_year*403200+df.global.cur_year_tick
local recent=p.recent or 33600
local function enum(e,v) local s=e[v];return s and tostring(s) or nil end
local function name(u) return dfhack.df2utf(dfhack.translation.translateName(dfhack.units.getVisibleName(u))) end
local out={seated={},vacant={},unknown={}}
local function idx(e,k) local ok,v=pcall(function() return e[k] end);if ok and v~=nil then return v end;out.unknown[k]=true;return nil end

local citizens={}
local excluded={}
for _,id in ipairs(p.exclude or {}) do excluded[id]=true end  -- Found out: a confessed vampire, an agent.
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 if u.status.current_soul and not dfhack.units.isBaby(u) and not dfhack.units.isChild(u) and not excluded[u.id] then
  citizens[u.id]=u
 end
end
-- Who holds which post.
local held,posted={},{}
local ent=df.historical_entity.find(df.global.plotinfo.group_id)
if ent then
 local pos={}
 for _,x in ipairs(ent.positions.own) do pos[x.id]=x end
 for _,a in ipairs(ent.positions.assignments) do
  local x=pos[a.position_id]
  if x and a.histfig>=0 then
   local hf=df.historical_figure.find(a.histfig)
   local u=hf and citizens[hf.unit_id]
   if u and not held[x.code] then
    local title=x.name[0]
    pcall(function() if u.sex==0 and x.name_female[0]~='' then title=x.name_female[0] end end)
    held[x.code]={unit=u,title=dfhack.df2utf(title)}
    posted[u.id]=true
   end
  end
 end
end

local function rating(u,list)
 local best=0
 for _,s in ipairs(u.status.current_soul.skills) do
  for _,k in ipairs(list or {}) do
   if idx(df.job_skill,k)==s.id and s.rating>best then best=s.rating end
  end
 end
 return best
end
-- How plainly a dwarf does a seat's work: 3 their profession is that work (or, for the militia, they
-- are in a squad), 2 the work's labour is enabled, 0 not at all. A dwarf holding a post ranks below
-- every other dwarf doing the work, so a manager who may lay stone does not sit for the masons.
local function works(u,seat)
 local tier=0
 if seat.squad then
  if u.military.squad_id>=0 then tier=3 end
 else
  local prof=enum(df.profession,u.profession)
  for _,k in ipairs(seat.professions or {}) do if prof==k then tier=3 end end
  if tier==0 then
   for _,k in ipairs(seat.labors or {}) do
    local l=idx(df.unit_labor,k)
    if l and u.status.labors[l] then tier=2 end
   end
  end
  if tier==0 and #(seat.professions or {})==0 and #(seat.labors or {})==0 then tier=2 end
 end
 if tier>0 and posted[u.id] then tier=1 end
 return tier
end

local function sheet(u)
 local soul=u.status.current_soul
 local per=soul.personality
 local rec={id=u.id,name=name(u),profession=dfhack.units.getProfessionName(u),
  age=math.floor(dfhack.units.getAge(u)),stress=per.stress,soldier=u.military.squad_id>=0,
  skills={},facets={},values={},unmet={},felt={}}
 local sk={}
 -- Work and war, not the skills every dwarf picks up by living (awareness, crutch walking).
 local MISC={SITUATIONAL_AWARENESS=true,CRUTCH_WALK=true,CLIMBING=true,SWIMMING=true,DODGING=true,
  MILITARY_TACTICS=true,KNOWLEDGE_ACQUISITION=true}
 for _,s in ipairs(soul.skills) do
  local n=enum(df.job_skill,s.id)
  if s.rating>0 and n and not MISC[n] then table.insert(sk,{name=n,rating=s.rating}) end
 end
 table.sort(sk,function(a,b) return a.rating>b.rating end)
 for i=1,math.min(3,#sk) do rec.skills[i]=sk[i] end
 local fa={}
 for i=0,#per.traits-1 do
  local v=per.traits[i]
  if v>=61 or v<=39 then table.insert(fa,{name=enum(df.personality_facet_type,i),value=v}) end
 end
 table.sort(fa,function(a,b) return math.abs(a.value-50)>math.abs(b.value-50) end)
 for i=1,math.min(5,#fa) do rec.facets[i]=fa[i] end
 local va={}
 for _,v in ipairs(per.values) do
  if math.abs(v.strength)>=11 then table.insert(va,{name=enum(df.value_type,v.type),strength=v.strength}) end
 end
 table.sort(va,function(a,b) return math.abs(a.strength)>math.abs(b.strength) end)
 for i=1,math.min(3,#va) do rec.values[i]=va[i] end
 for _,n in ipairs(per.needs) do
  if n.focus_level< -999 then table.insert(rec.unmet,enum(df.need_type,n.id)) end
 end
 local felt={}
 for _,e in ipairs(per.emotions) do
  local at=e.year*403200+e.year_tick
  if now-at<=recent and e.thought>=0 and enum(df.emotion_type,e.type)~='ANYTHING' then
   table.insert(felt,{emotion=enum(df.emotion_type,e.type),thought=enum(df.unit_thought_type,e.thought),strength=e.strength})
  end
 end
 table.sort(felt,function(a,b) return a.strength>b.strength end)
 for i=1,math.min(3,#felt) do rec.felt[i]=felt[i] end
 pcall(function() local j=u.job.current_job;if j then rec.doing=dfhack.df2utf(dfhack.job.getName(j)) end end)
 return rec
end

local taken={}
for _,seat in ipairs(p.seats) do
 local chosen,title,by
 for _,code in ipairs(seat.positions or {}) do
  local h=held[code]
  if h and not taken[h.unit.id] then chosen,title,by=h.unit,h.title,'post';break end
 end
 if not chosen and seat.skills and #seat.skills>0 then
  local best=0
  for id,u in pairs(citizens) do
   if not taken[id] then
    local tier=works(u,seat)
    local r=rating(u,seat.skills)
    if tier>0 and r>0 and tier*1000+r>best then best,chosen=tier*1000+r,u end
   end
  end
  if chosen then by='skill' end
 end
 if chosen then
  taken[chosen.id]=true
  local rec=sheet(chosen)
  rec.seat=seat.key;rec.title=title;rec.by=by
  table.insert(out.seated,rec)
 else
  table.insert(out.vacant,seat.key)
 end
end
print('MOOT_RESULT:'..json.encode(out))
