-- What the fort's character is made from (read only). `p`: save, site.
-- The leaders (mayor or expedition leader, manager, militia commander, and any
-- noble of the site): personality facets, values, likes and the gods they hold
-- dear; the fort's worship (citizens per god, with each god's spheres); and the
-- land as the dwarves know it (revealed tiles only: ores and gems seen, trees,
-- caverns). All of it is on the game's own screens.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local function enum(e,v) if not e then return tostring(v) end local s=e[v];return s and tostring(s) or tostring(v) end
-- Preference kinds (the game's order: material, creature, food, hated creature, item, plant, tree...).
local PREF=df.unitpref_type or {[0]='LikeMaterial','LikeCreature','LikeFood','HateCreature','LikeItem','LikePlant','LikeTree'}
local function hfname(hf) return hf and dfhack.df2utf(dfhack.translation.translateName(hf.name,false)) or nil end
local out={leaders={},gods={},land={},citizens=0}
local LEADERS={MAYOR=1,EXPEDITION_LEADER=1,MANAGER=1,MILITIA_COMMANDER=1,BARON=1,COUNT=1,DUKE=1,
 BARONESS=1,COUNTESS=1,DUCHESS=1}

local function material(mt,mi)
 local m=dfhack.matinfo.decode(mt,mi)
 if not m then return nil end
 local kind='other'
 if m.inorganic then
  local f=m.inorganic.flags
  if m.material.flags.IS_STONE then kind='stone' end
  if m.material.flags.IS_METAL then kind='metal' end
  if m.material.flags.IS_GEM then kind='gem' end
 elseif m.plant and m.material.flags.WOOD then kind='wood' end
 return {kind=kind,token=m:getToken(),name=dfhack.df2utf(m:toString())}
end

local function gods_of(hf)
 local list={}
 for _,l in ipairs(hf.histfig_links) do
  if df.histfig_hf_link_deityst:is_instance(l) then
   table.insert(list,{id=l.target_hf,strength=l.link_strength})
  end
 end
 return list
end

local function person(u,code)
 local soul=u.status.current_soul
 if not soul then return nil end
 local per=soul.personality
 local rec={code=code,name=dfhack.df2utf(dfhack.units.getReadableName(u)),traits={},values={},likes={},gods={}}
 for k,v in pairs(per.traits) do if type(k)=='string' then rec.traits[k]=v end end
 for _,v in ipairs(per.values) do rec.values[enum(df.value_type,v.type)]=v.strength end
 for _,pr in ipairs(soul.preferences) do
  local t=enum(PREF,pr.type)
  if t=='LikeMaterial' then
   local m=material(pr.mattype,pr.matindex)
   if m then table.insert(rec.likes,{kind=m.kind,token=m.token,name=m.name}) end
  elseif t=='LikeCreature' then
   local c=df.creature_raw.find(pr.creature_id)
   if c then table.insert(rec.likes,{kind='creature',token=c.creature_id,name=dfhack.df2utf(c.name[0])}) end
  elseif t=='LikePlant' then
   local pl=df.plant_raw.find(pr.plant_id)
   if pl then table.insert(rec.likes,{kind='plant',token=pl.id,name=dfhack.df2utf(pl.name)}) end
  end
 end
 local hf=df.historical_figure.find(u.hist_figure_id)
 if hf then for _,g in ipairs(gods_of(hf)) do table.insert(rec.gods,g) end end
 return rec
end

-- Leaders.
local ent=df.historical_entity.find(df.global.plotinfo.group_id)
if ent then
 local codes={}
 for _,pos in ipairs(ent.positions.own) do codes[pos.id]=pos.code end
 for _,a in ipairs(ent.positions.assignments) do
  local code=codes[a.position_id]
  if code and LEADERS[code] and a.histfig>=0 then
   local hf=df.historical_figure.find(a.histfig)
   local u=hf and df.unit.find(hf.unit_id)
   if u and dfhack.units.isAlive(u) then
    local rec=person(u,code)
    if rec then table.insert(out.leaders,rec) end
   end
  end
 end
end

-- The fort's worship: citizens per god, and each god's spheres.
local worship={}
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 out.citizens=out.citizens+1
 local hf=df.historical_figure.find(u.hist_figure_id)
 if hf then
  for _,g in ipairs(gods_of(hf)) do
   local w=worship[g.id] or {n=0,strength=0}
   w.n=w.n+1;w.strength=w.strength+g.strength
   worship[g.id]=w
  end
 end
end
for id,w in pairs(worship) do
 local g=df.historical_figure.find(id)
 local spheres={}
 -- Where a god's spheres are kept differs between versions: try each place.
 for _,path in ipairs({function() return g.info.spheres.spheres end,function() return g.info.metaphysical.spheres end,
   function() return g.info.whereabouts and nil end}) do
  local ok,list=pcall(path)
  if ok and list and #spheres==0 then for _,s in ipairs(list) do table.insert(spheres,enum(df.sphere_type,s)) end end
 end
 table.insert(out.gods,{id=id,name=hfname(g),worshippers=w.n,strength=w.strength,spheres=spheres})
end
table.sort(out.gods,function(a,b) return a.worshippers>b.worshippers end)
while #out.gods>8 do table.remove(out.gods) end

-- The land as seen: living trees on revealed tiles. (Ores and caverns come from
-- the harness's own records; a scan of every map block took too long.)
local trees=0
for _,pl in ipairs(df.global.world.plants.all) do
 if pl.tree_info and not dfhack.maps.getTileFlags(pl.pos.x,pl.pos.y,pl.pos.z).hidden then trees=trees+1 end
end
out.land.trees=trees
print('CHARACTER_RESULT:'..json.encode(out))
