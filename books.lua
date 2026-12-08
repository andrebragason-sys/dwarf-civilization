-- Books and scholars (0.77.0). `p`: save, site, act, paper_plants (plant ids that
-- make paper), pigtail (autofarm threshold to set, or nil), paper (blank quires
-- and scrolls each library should keep in its chests), crew (dwarves wanted at
-- papermaking and at bookbinding).
-- Reads: the libraries (paper wanted and held, their scholars and scribes), the
-- bookcases built, the written works in the fort, blank quires and scrolls,
-- sheets, slurry, the plants that make paper and their seeds, and who may make
-- paper and bind books. Acts: tells each library how much paper to keep, asks
-- autofarm to grow pig tails, and lets a few dwarves make paper and bind books.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local site_id=df.global.plotinfo.site_id
local out={libraries={},act=p.act and true or false}
local function free(i)
 local f=i.flags
 return not (f.forbid or f.dump or f.removed or f.garbage_collect or f.trader or f.hostile or f.in_job)
end
local defs=df.global.world.raws.itemdefs.tools
local function tool(id) for i,d in ipairs(defs) do if d.id==id then return i end end return -2 end
local QUIRE,SCROLL=tool('ITEM_TOOL_QUIRE'),tool('ITEM_TOOL_SCROLL')
local function title(i)
 local ok,t=pcall(dfhack.items.getBookTitle,i)
 return ok and t and t~='' and t or nil
end
-- Written works and blank writing materials.
local works,titles={},{}
out.blank_quires,out.blank_scrolls,out.codices=0,0,0
for _,i in ipairs(df.global.world.items.other.BOOK) do
 if not i.flags.trader then
  out.codices=out.codices+1
  local t=title(i)
  if t then titles[t]=true end
 end
end
for _,i in ipairs(df.global.world.items.other.TOOL) do
 if not i.flags.trader then
  local s=i:getSubtype()
  if s==QUIRE or s==SCROLL then
   local t=title(i)
   if t then titles[t]=true
   elseif free(i) then
    if s==QUIRE then out.blank_quires=out.blank_quires+1 else out.blank_scrolls=out.blank_scrolls+1 end
   end
  end
 end
end
out.works=0 for _ in pairs(titles) do out.works=out.works+1 end
out.sheets=0
for _,i in ipairs(df.global.world.items.other.SHEET) do if free(i) then out.sheets=out.sheets+i:getStackSize() end end
local paper_plant={}
for _,id in ipairs(p.paper_plants or {}) do paper_plant[id]=true end
-- Slurry is a glob of the plant's own fibre (pig tail slurry is "THREAD" of the
-- plant), so it is told by its plant (0.93.0: eleven globs lay unpressed).
out.slurry=0
for _,i in ipairs(df.global.world.items.other.GLOB) do
 local m=dfhack.matinfo.decode(i)
 local id=m and m.material and tostring(m.material.id) or ''
 if free(i) and ((m and m.plant and paper_plant[m.plant.id]) or id:find('SLURRY') or id:find('PULP') or id:find('PAPER')) then out.slurry=out.slurry+1 end
end
out.paper_plants,out.paper_seeds=0,0
for _,i in ipairs(df.global.world.items.other.PLANT) do
 local m=dfhack.matinfo.decode(i)
 if free(i) and m and m.plant and paper_plant[m.plant.id] then out.paper_plants=out.paper_plants+i:getStackSize() end
end
for _,i in ipairs(df.global.world.items.other.SEEDS) do
 local m=dfhack.matinfo.decode(i)
 if free(i) and m and m.plant and paper_plant[m.plant.id] then out.paper_seeds=out.paper_seeds+i:getStackSize() end
end
-- Bookcases built, and the workshops of the paper trade.
out.bookcases=0
for _,b in ipairs(df.global.world.buildings.all) do
 if df.building_type[b:getType()]=='Bookcase' and b:getBuildStage()==b:getMaxBuildStage() then out.bookcases=out.bookcases+1 end
end
out.screw_press,out.quern=0,0
for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 local kind=df.workshop_type[w:getSubtype()]
 if w:getBuildStage()==w:getMaxBuildStage() then
  local d=kind=='Custom' and df.building_def.find(w:getCustomType()) or nil
  if d and d.code=='SCREW_PRESS' then out.screw_press=out.screw_press+1 elseif kind=='Quern' or kind=='Millstone' then out.quern=out.quern+1 end
 end
end
-- The libraries, their paper and their staff.
local staff={}
for _,o in ipairs(df.global.world.occupations.all) do
 if o.site_id==site_id and o.unit_id>=0 then
  staff[o.location_id]=staff[o.location_id] or {}
  local k=df.occupation_type[o.type]
  staff[o.location_id][k]=(staff[o.location_id][k] or 0)+1
 end
end
out.scholars=0
for _,b in ipairs(df.global.plotinfo.main.fortress_site.buildings) do
 if df.abstract_building_type[b:getType()]=='LIBRARY' then
  local c=b.contents
  local s=staff[b.id] or {}
  if p.act and p.paper and c.desired_paper~=p.paper then c.desired_paper=p.paper end
  out.scholars=out.scholars+(s.SCHOLAR or 0)
  table.insert(out.libraries,{id=b.id,name=dfhack.df2utf(dfhack.translation.translateName(b.name,true)),
   paper_wanted=c.desired_paper,paper_held=c.count_paper,scholars=s.SCHOLAR or 0,scribes=s.SCRIBE or 0,
   value=c.location_value})
 end
end
-- Pig tails for paper: autofarm keeps this many in store.
if p.act and p.pigtail then
 local ok,af=pcall(require,'plugins.autofarm')
 if ok and af and af.isEnabled() then
  dfhack.run_command_silent('autofarm','threshold',tostring(p.pigtail),'GRASS_TAIL_PIG')
  out.pigtail_set=p.pigtail
 end
end
-- Who may make paper and bind books: a few dwarves, not soldiers, nobles or miners.
local LABORS={'PAPERMAKING','BOOKBINDING'}
local SKILL={PAPERMAKING='PAPERMAKING',BOOKBINDING='BOOKBINDING'}
out.crew,out.added={},{}
local citizens=dfhack.units.getCitizens(true,true)
for _,labor in ipairs(LABORS) do
 local have,others=0,{}
 for _,u in ipairs(citizens) do
  if u.status.labors[labor] then have=have+1
  elseif dfhack.units.isAdult(u) and #(dfhack.units.getNoblePositions(u) or {})==0 and u.military.squad_id==-1
   and not u.status.labors.MINE then table.insert(others,u) end
 end
 local sk=df.job_skill[SKILL[labor]]
 table.sort(others,function(a,b)
  local sa,sb=sk and dfhack.units.getEffectiveSkill(a,sk) or 0,sk and dfhack.units.getEffectiveSkill(b,sk) or 0
  if sa~=sb then return sa>sb end
  return a.id<b.id
 end)
 local n=1
 while p.act and have<(p.crew or 0) and others[n] do
  others[n].status.labors[labor]=true
  table.insert(out.added,{labor=labor,name=dfhack.df2utf(dfhack.units.getReadableName(others[n]))})
  have=have+1;n=n+1
 end
 out.crew[labor]=have
end
print('BOOKS_RESULT:'..json.encode(out))
