-- Memorials for the restless dead (0.86.0). `p`: save, site, act, places (where
-- memorial slabs may stand: {x,y,z}, in order), most (engravings queued at once).
-- A ghost is laid to rest when a memorial slab for that dwarf is built anywhere
-- in the fort (Dwarf Fortress wiki, Slab); no body is needed. For each ghost of
-- our people without one: a blank slab (made at the mason's) is engraved for
-- them at the mason's, and the engraved slab is set up in the hall of the dead.
-- The engraving is tied to the dead by a historical-figure link on the job; the
-- receipt reports each memorial's subject, so a link that does not take is seen.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={unrested=0,ghosts={},queued=0,placed={},blank=0,memorials=0,built=0,engraving=0,nameless=0}
local civ=df.global.plotinfo.civ_id
local function name(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end
-- Memorial slabs: built (laid to rest) or lying ready; blank slabs.
local honoured,ready,blanks={},{},{}
for _,it in ipairs(df.global.world.items.other.SLAB) do
 if it.engraving_type==df.slab_engraving_type.Memorial then
  out.memorials=out.memorials+1
  if it.topic<0 then out.nameless=out.nameless+1 end
  if it.flags.in_building then honoured[it.topic]=true;out.built=out.built+1
  elseif it.topic>=0 and not (it.flags.forbid or it.flags.in_job or it.flags.trader) then table.insert(ready,it) end
 elseif it.engraving_type==df.slab_engraving_type.Slab and not (it.flags.in_building or it.flags.forbid or it.flags.in_job or it.flags.trader) then
  out.blank=out.blank+1;table.insert(blanks,it)
 end
end
-- 0.100.171: a second memorial to the same dead (48248 was carved six times, when masons re-carved finished slabs),
-- or one to a dead already honoured, is spare and never set up.
do local keep,taken={},{}
 for _,it in ipairs(ready) do
  if honoured[it.topic] or taken[it.topic] then out.spare=(out.spare or 0)+1 else taken[it.topic]=true;table.insert(keep,it) end
 end
 ready=keep
end
-- Engravings already queued, by the dead they honour.
local queued={}
for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 for _,j in ipairs(w.jobs) do
  if j.job_type==df.job_type.EngraveSlab then
   out.engraving=out.engraving+1
   local hf=-1
   pcall(function() hf=j.specdata.hist_figure_id end)
   if hf>=0 then queued[hf]=true end
  end
 end
end
-- 0.100.203: a memorial already carved and waiting to be set up counts as queued: with no free place left, the masons
-- carved Feb Duralsibrek's memorial fifteen times over and none was ever set up.
for _,it in ipairs(ready) do queued[it.topic]=true end
-- The restless: ghosts of our people.
local ghosts={}
for _,u in ipairs(df.global.world.units.all) do
 if u.flags3.ghostly and u.civ_id==civ and u.hist_figure_id>=0 and not honoured[u.hist_figure_id] then
  table.insert(ghosts,u)
  table.insert(out.ghosts,{id=u.id,hf=u.hist_figure_id,name=name(u),queued=queued[u.hist_figure_id] or false})
 end
end
-- 0.100.170: the unrested dead, before they rise. Brassvessels lost some fifty dwarves in a day, many burned to
-- nothing by a fire titan; one rose as a ghost and battered a dyer to death before its slab was carved. A dead dwarf
-- of ours with no memorial and no body in a coffin gets a slab too, after the ghosts. (The dead and their bodies are
-- what a player sees in the fort's lists and on the floor.)
local unrested={}
for _,u in ipairs(df.global.world.units.all) do
 if dfhack.units.isDead(u) and not u.flags3.ghostly and u.civ_id==civ and u.hist_figure_id>=0
   and dfhack.units.isDwarf(u) and not honoured[u.hist_figure_id] then
  local buried=false
  for _,id in ipairs(u.corpse_parts) do local it=df.item.find(id)
   if it and it.flags.in_building then buried=true end end
  if not buried then table.insert(unrested,u) end
 end
end
out.unrested=#unrested
for _,u in ipairs(unrested) do table.insert(ghosts,u) end
-- Engrave: one blank slab for each ghost (then each unrested dead) not yet being honoured.
local mason
for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 if w:getSubtype()==df.workshop_type.Masons and w:getBuildStage()==w:getMaxBuildStage() then
  if not mason or #w.jobs<#mason.jobs then mason=w end
 end
end
local slabs=out.blank
for _,u in ipairs(ghosts) do
 if p.act and mason and #blanks>0 and not queued[u.hist_figure_id] and out.queued+out.engraving<(p.most or 3) then
  local job=df.job:new()
  job.job_type=df.job_type.EngraveSlab
  job.mat_type=-1;job.mat_index=-1
  job.pos:assign({x=mason.centerx,y=mason.centery,z=mason.z})
  local ji=df.job_item:new()
  ji.item_type=df.item_type.SLAB;ji.item_subtype=-1;ji.mat_type=-1;ji.mat_index=-1;ji.quantity=1
  ji.vector_id=df.job_item_vector_id.SLAB
  job.job_items.elements:insert('#',ji)
  -- 0.100.171: the job brings its own blank slab. Left to choose, a mason took a slab already carved and carved it
  -- again: in an hour 40 engravings were done and not one new memorial came of them.
  local blank=table.remove(blanks)
  -- The subject is the job's own historical-figure field (0.86.1): a general
  -- reference to the figure was ignored, and twenty memorials to no one were carved.
  job.specdata.hist_figure_id=u.hist_figure_id
  dfhack.job.linkIntoWorld(job,true)
  dfhack.job.assignToWorkshop(job,mason)
  if blank then dfhack.job.attachJobItem(job,blank,df.job_role_type.Reagent,0,-1) end
  queued[u.hist_figure_id]=true;slabs=slabs-1;out.queued=out.queued+1
 end
end
-- Set up the engraved slabs: each on the first free place in the hall of the dead.
local function free(pl)
 if dfhack.buildings.findAtTile(pl.x,pl.y,pl.z) then return false end
 for _,d in ipairs({{1,0},{-1,0},{0,1},{0,-1}}) do   -- never in front of a door (0.100.171)
  local b=dfhack.buildings.findAtTile(pl.x+d[1],pl.y+d[2],pl.z)
  if b and (b:getType()==df.building_type.Door or b:getType()==df.building_type.Hatch) then return false end
 end
 local tt=dfhack.maps.getTileType(pl.x,pl.y,pl.z)
 return tt and df.tiletype_shape[df.tiletype.attrs[tt].shape]=='FLOOR'
end
local i=1
for _,it in ipairs(ready) do
 local placed=false
 while p.act and not placed and p.places and p.places[i] do
  local pl=p.places[i];i=i+1
  if free(pl) then
   local ok,b=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Slab,pos={x=pl.x,y=pl.y,z=pl.z},items={it}})
   if ok and b then
    placed=true
    local hf=df.historical_figure.find(it.topic)
    table.insert(out.placed,{topic=it.topic,name=hf and dfhack.df2utf(dfhack.translation.translateName(hf.name,false)) or nil})
   end
  end
 end
end
out.ready=#ready
-- 0.100.309: free places left (the rooms pass lays the next memorial hall before they run out).
out.free_places=0
for k=i,#(p.places or {}) do if free(p.places[k]) then out.free_places=out.free_places+1 end end
print('MEMORIAL_RESULT:'..json.encode(out))
