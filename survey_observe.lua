-- Read-only: the fort's needs, thoughts, fighters, famous weapons, wounds and treatments, rooms, stores and where
-- its migrants came from, for the charts page (fortress_almanac; owner, 2026-12-20: "Build all of it"). Never changes
-- the game. Fair play is kept here and in Python: a dwarf going by another name gives no kills or origin of their
-- own, a death by drained blood names no killer, and only what the fort plainly has is read.
-- `p` (save, site, known = historical figure ids whose old home is already on record) is supplied by the Python wrapper.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local function native(n) return try(function() return dfhack.df2utf(dfhack.translation.translateName(n)) end) or '' end
local function english(n) return try(function() return dfhack.df2utf(dfhack.translation.translateName(n,true)) end) or '' end
local function enum(e,v) return try(function() return e[v] end) end
local W=df.global.world
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,failed={},region_z=df.global.world.map.region_z}
local seenfail={}
local function step(name,f) local ok,err=pcall(f)
 if not ok and not seenfail[name] then seenfail[name]=true;table.insert(out.failed,name..': '..tostring(err)) end end
local site_id=df.global.plotinfo.site_id
local civ_id=try(function() return df.global.plotinfo.civ_id end)
local citizens=dfhack.units.getCitizens(true,true)
local NOW=df.global.cur_year*403200+df.global.cur_year_tick
local function masked(u) return try(function() return dfhack.units.getIdentity(u) end)~=nil end
local function racename(r) return try(function() return df.creature_raw.find(r).name[0] end) or 'creature' end

-- Needs and stress: how many dwarves go without each need, and how stressed the fort is.
step('needs',function()
 out.needs,out.stress,out.dwarves={}, {0,0,0,0,0,0,0},0
 for _,u in ipairs(citizens) do
  local soul=u.status.current_soul
  if soul then
   out.dwarves=out.dwarves+1
   local cat=try(function() return dfhack.units.getStressCategory(u) end)
   if cat then out.stress[cat+1]=out.stress[cat+1]+1 end
   for _,n in ipairs(soul.personality.needs) do
    local name=enum(df.need_type,n.id) or tostring(n.id)
    local row=out.needs[name] or {unmet=0,badly=0,dwarves=0}
    row.dwarves=row.dwarves+1
    if n.focus_level<=-1000 then row.unmet=row.unmet+1 end
    if n.focus_level<=-10000 then row.badly=row.badly+1 end
    out.needs[name]=row
   end
  end
 end
end)

-- Thoughts of the last season: what eased the fort and what weighed on it, counted by dwarves.
step('thoughts',function()
 local seen={}
 for _,u in ipairs(citizens) do
  local soul=u.status.current_soul
  if soul then
   for _,e in ipairs(soul.personality.emotions) do
    if NOW-(e.year*403200+e.year_tick)<=100800 then
     local div=try(function() return df.emotion_type.attrs[e.type].divider end) or 0
     if div~=0 then
      local cap=try(function() return df.unit_thought_type.attrs[e.thought].caption end) or enum(df.unit_thought_type,e.thought) or '?'
      local key=(div>0 and 'bad|' or 'good|')..cap
      local row=seen[key] or {caption=cap,bad=div>0,dwarves={},times=0,feelings={}}
      row.times=row.times+1
      row.dwarves[u.id]=true
      local f=enum(df.emotion_type,e.type) if f then row.feelings[f]=(row.feelings[f] or 0)+1 end
      seen[key]=row
     end
    end
   end
  end
 end
 out.thoughts={}
 for _,row in pairs(seen) do
  local n=0 for _ in pairs(row.dwarves) do n=n+1 end
  local best,bc=nil,0 for f,c in pairs(row.feelings) do if c>bc then best,bc=f,c end end
  table.insert(out.thoughts,{caption=row.caption,bad=row.bad,dwarves=n,times=row.times,feeling=best})
 end
end)

-- The fighters: each dwarf's kills as the game keeps them, the fort's own folk and drained blood left out.
step('kills',function()
 out.fighters={}
 for _,u in ipairs(citizens) do
  local hf=df.historical_figure.find(u.hist_figure_id)
  local k=hf and hf.info and hf.info.kills
  if k and not masked(u) then
   local row={id=u.id,notable={},other={}}
   for _,ev in ipairs(k.events) do
    local e=df.history_event.find(ev)
    if e and df.history_event_hist_figure_diedst:is_instance(e) then
     local cause=enum(df.death_type,e.death_cause) or ''
     local v=df.historical_figure.find(e.victim_hf)
     local own=v and civ_id and v.civ_id==civ_id
     if v and not own and not cause:find('BLOOD') then
      table.insert(row.notable,{name=native(v.name),english=english(v.name),race=racename(v.race),year=e.year,cause=cause})
     end
    end
   end
   for i=0,#k.killed_race-1 do
    local r=racename(k.killed_race[i])
    if r~='dwarf' then table.insert(row.other,{race=r,count=k.killed_count[i]}) end
   end
   if #row.notable>0 or #row.other>0 then table.insert(out.fighters,row) end
  end
 end
end)

-- Weapons and shields with kills of their own; an artifact by its name.
step('weapons',function()
 out.weapons={}
 local names={}
 for _,a in ipairs(W.artifacts.all) do if a.item then names[a.item.id]=a end end
 for _,list in ipairs({W.items.other.WEAPON,W.items.other.SHIELD}) do
  for _,it in ipairs(list) do
   if not it.flags.trader and not it.flags.removed and not it.flags.garbage_collect then
    local kills=try(function() return it.history_info and it.history_info.combat and it.history_info.combat.kills end)
    if kills then
     local n=0
     step('weapon_targets',function() n=n+#kills.targets.events
      for i=0,#kills.targets.killed_count-1 do n=n+kills.targets.killed_count[i] end end)
     if n>0 then
      local a=names[it.id]
      local holder=try(function() local h=dfhack.items.getHolderUnit(it) return h and h.id end)
      local slayers={}
      step('weapon_slayers',function() for i=0,#kills.slayers-1 do
        local hf=df.historical_figure.find(kills.slayers[i])
        if hf then table.insert(slayers,{name=native(hf.name),kills=try(function() return kills.slayer_kill_counts[i] end)}) end end end)
      table.insert(out.weapons,{id=it.id,kills=n,what=try(function() return dfhack.df2utf(dfhack.items.getDescription(it,0,true)) end) or '?',
       name=a and native(a.name) or nil,english=a and english(a.name) or nil,holder=holder,slayers=slayers})
     end
    end
   end
  end
 end
end)

-- The infirmary: treatments each dwarf has had (by whom, when), parts lost, wounds now.
step('health',function()
 out.health={}
 for _,u in ipairs(citizens) do
  local row={id=u.id,ops={},lost={},wounds=#u.body.wounds}
  step('ops',function()
   if u.health then
    for _,op in ipairs(u.health.op_history) do
     local doc=df.unit.find(op.doctor_id)
     local docname=doc and native(dfhack.units.getVisibleName(doc))
     if not docname then local hf=df.historical_figure.find(op.doctor_id) docname=hf and native(hf.name) end
     table.insert(row.ops,{job=enum(df.job_type,op.job_type) or '?',year=op.year,tick=op.year_time,doctor=doc and doc.id or nil,doctor_name=docname})
    end
   end
  end)
  step('lost',function()
   local parts=df.creature_raw.find(u.race).caste[u.caste].body_info.body_parts
   for i,s in ipairs(u.body.components.body_part_status) do
    if s.missing then local bp=parts[i]
     local name=bp and bp.name_singular[0] and bp.name_singular[0].value or '?'
     if not name:find('nail') and not name:find('tooth') then table.insert(row.lost,name) end
    end
   end
  end)
  if #row.ops>0 or #row.lost>0 or row.wounds>0 then table.insert(out.health,row) end
 end
end)

-- Rooms: each zone's kind, size, owner and rough worth (furniture inside and the engravings on its tiles).
step('rooms',function()
 out.rooms={}
 local carve={}
 step('engravings',function() for _,e in ipairs(W.event.engravings) do
   local z=e.pos.z carve[z]=carve[z] or {} table.insert(carve[z],e) end end)
 local MULT={1,2,3,4,5,12}
 local locs={}
 step('locations',function() local site=df.world_site.find(site_id)
  for _,a in ipairs(site.buildings) do locs[a.id]={kind=enum(df.abstract_building_type,a:getType()),name=try(function() return english(a:getName()) end)} end end)
 local KEEP={Bedroom=1,DiningHall=1,Office=1,Tomb=1,Dormitory=1,Barracks=1,MeetingHall=1}
 for _,b in ipairs(W.buildings.other.ANY_ZONE or W.buildings.all) do
  if df.building_civzonest:is_instance(b) then
   local kind=enum(df.civzone_type,b.type) or '?'
   if KEEP[kind] then
    local loc=b.location_id>=0 and locs[b.location_id] or nil
    local value,furn=0,0
    for _,c in ipairs(b.contained_buildings) do furn=furn+1
     for _,ci in ipairs(c.contained_items) do value=value+(try(function() return dfhack.items.getValue(ci.item) end) or 0) end end
    local rm=b.room local tiles,carved=0,0
    local function inside(x,y)
     local i,j=x-rm.x,y-rm.y
     if i<0 or j<0 or i>=rm.width or j>=rm.height then return false end
     local ok=try(function() return rm.extents[i+j*rm.width]>0 end)
     return ok==nil and true or ok
    end
    for j=0,rm.height-1 do for i=0,rm.width-1 do if inside(rm.x+i,rm.y+j) then tiles=tiles+1 end end end
    for _,e in ipairs(carve[b.z] or {}) do
     if inside(e.pos.x,e.pos.y) then carved=carved+1 value=value+10*(MULT[(e.quality or 0)+1] or 1) end end
    table.insert(out.rooms,{id=b.id,kind=loc and loc.kind or kind,name=loc and loc.name or nil,z=b.z,tiles=tiles,value=value,
     furniture=furn,engraved=carved,owner=b.assigned_unit_id>=0 and b.assigned_unit_id or nil,age=b.age})
   end
  end
 end
end)

-- Stores of food and drink by kind; crops by the plant.
step('stores',function()
 out.stores={}
 local function keep(it) return not it.flags.trader and not it.flags.removed and not it.flags.garbage_collect
  and not it.flags.construction and not it.flags.rotten and not it.flags.hostile and not it.flags.dump end
 local function add(group,name,n) out.stores[group]=out.stores[group] or {} out.stores[group][name]=(out.stores[group][name] or 0)+n end
 local function mat(it) return try(function() return dfhack.matinfo.decode(it):toString() end) or '?' end
 local function plant(it) return try(function() local m=dfhack.matinfo.decode(it) return m.plant and m.plant.name_plural or m:toString() end) or '?' end
 local GROUPS={{'PLANT','crops',plant},{'PLANT_GROWTH','fruit and leaves',mat},{'DRINK','drink',mat},{'MEAT','meat',nil},
  {'FISH','fish',nil},{'FISH_RAW','fish',nil},{'EGG','eggs',nil},{'CHEESE','cheese',nil},{'FOOD','meals',nil},
  {'POWDER_MISC','flour and sugar',mat},{'SEEDS','seeds',plant}}
 for _,g in ipairs(GROUPS) do
  local list=W.items.other[g[1]]
  if list then for _,it in ipairs(list) do if keep(it) then
    add(g[2],g[3] and g[3](it) or g[2],it.stack_size or 1) end end end
 end
end)

-- Who each dwarf is in the world's records, and where those asked about lived before the hold.
step('origins',function()
 out.hf={}
 for _,u in ipairs(citizens) do if not masked(u) then out.hf[tostring(u.id)]=u.hist_figure_id end end
 local known,ask,n={}, {},0
 for _,h in ipairs(p.known or {}) do known[h]=true end
 for _,h in pairs(out.hf) do if not known[h] and n<80 then ask[h]=true n=n+1 end end
 out.origins={}
 if n==0 then return end
 local best={}
 for _,e in ipairs(W.history.events) do
  if df.history_event_change_hf_statest:is_instance(e) and ask[e.hfid] and e.site>=0 and e.site~=site_id then
   best[e.hfid]={site=e.site,year=e.year}
  end
 end
 for h,_ in pairs(ask) do
  local b=best[h]
  if b then local s=df.world_site.find(b.site)
   out.origins[tostring(h)]={site=s and english(s.name) or '?',native=s and native(s.name) or '',year=b.year,
    kind=s and enum(df.world_site_type,s.type) or nil}
  else out.origins[tostring(h)]={site=false} end
 end
end)

print('SURVEY_RESULT:'..require('json').encode(out))
