-- Read-only: the hold's place in the world, for the site's world, peoples, artifacts and dwarf pages
-- (owner, 2026-12-11: "implement your plan, 1-8", ideas borrowed from BenLubar/weblegends, built our own way).
-- Never changes the game. Fair play is applied in Python (fortress_legends): this only reads what the
-- fortress plainly has: the world map and its age, the peoples and their holds, the hold's artifacts,
-- and each dwarf's posts, squads, gods, masters, pets, places and kills.
-- `p` (save, site) is supplied by the Python wrapper.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local function native(n) return try(function() return dfhack.df2utf(dfhack.translation.translateName(n)) end) or '' end
local function english(n) return try(function() return dfhack.df2utf(dfhack.translation.translateName(n,true)) end) or '' end
local function enum(e,v) return try(function() return e[v] end) end
local W=df.global.world
local wd=W.world_data
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,failed={}}
local seenfail={}
local function step(name,f) local ok,err=pcall(f)
 if not ok and not seenfail[name] then seenfail[name]=true;table.insert(out.failed,name..': '..tostring(err)) end end
local site_id=df.global.plotinfo.site_id
local civ_id=try(function() return df.global.plotinfo.civ_id end)
local group_id=try(function() return df.global.plotinfo.group_id end)
out.site_id,out.civ_id,out.group_id=site_id,civ_id,group_id

-- The world's age: the last era in the world's history.
step('era',function()
 out.eras={}
 for _,e in ipairs(W.history.eras) do
  table.insert(out.eras,{name=try(function() return dfhack.df2utf(e.title.name) end) or native(e.title.name),start_year=e.year})
 end
end)

-- The map: one letter per world region tile, by the kind of land.
local LETTER={Forest='f',Grassland='r',Swamp='s',Desert='d',Jungle='j',Mountains='m',Ocean='o',Lake='l',Glacier='g',Tundra='t',Steppe='p',Hills='h'}
step('map',function()
 local w,h=wd.world_width,wd.world_height
 out.world={name=native(wd.name),english=english(wd.name),width=w,height=h}
 local rows={}
 for y=0,h-1 do
  local row={}
  for x=0,w-1 do
   local letter='?'
   local rid=try(function() return wd.region_map[x]:_displace(y).region_id end)
   if rid and rid>=0 then
    local r=wd.regions[rid]
    local t=r and enum(df.world_region_type,r.type)
    letter=(t and LETTER[t]) or '?'
    if try(function() return r.evil end) then letter=letter:upper() end
   end
   table.insert(row,letter)
  end
  table.insert(rows,table.concat(row))
 end
 out.world.rows=rows
 -- The regions by name, with one tile each, so the page can say what the land is called.
 local names={}
 for i,r in ipairs(wd.regions) do
  if r.region_coords and #r.region_coords.x>0 then
   table.insert(names,{id=r.index,name=english(r.name),native=native(r.name),kind=enum(df.world_region_type,r.type),
    tiles=#r.region_coords.x,x=r.region_coords.x[0],y=r.region_coords.y[0]})
  end
 end
 out.world.regions=names
 step('here_region',function()
  local s=df.world_site.find(site_id)
  local rid=wd.region_map[s.pos.x]:_displace(s.pos.y).region_id
  local r=wd.regions[rid]
  out.here_region={name=english(r.name),native=native(r.name),kind=enum(df.world_region_type,r.type)}
 end)
end)

-- Holds and towns: every site with its owner and kind.
step('sites',function()
 local sites={}
 for _,s in ipairs(wd.sites) do
  table.insert(sites,{id=s.id,name=english(s.name),native=native(s.name),kind=enum(df.world_site_type,s.type),
   civ=s.civ_id,owner=s.cur_owner_id,x=s.pos.x,y=s.pos.y})
 end
 out.sites=sites
end)

-- The peoples: civilizations, their race, and how they stand with ours.
step('civs',function()
 local ours=civ_id and df.historical_entity.find(civ_id)
 local stance={}
 step('diplomacy',function()
  for _,d in ipairs(ours.relations.diplomacy.state) do
   stance[d.group_id]=(d.relation==1) and 'war' or 'peace'
  end
 end)
 local civs={}
 for _,e in ipairs(W.entities.all) do
  if e.type==df.historical_entity_type.Civilization then
   local race=try(function() return df.creature_raw.find(e.race).name[1] end)
   table.insert(civs,{id=e.id,name=english(e.name),native=native(e.name),race=race,
    sites=try(function() return #e.site_links end) or 0,stance=stance[e.id],ours=(e.id==civ_id) or nil})
  end
 end
 out.civs=civs
end)

-- A historical figure's name, and the unit that is them in this hold if there is one.
local unit_of={}
for _,u in ipairs(W.units.all) do if u.hist_figure_id>=0 then unit_of[u.hist_figure_id]=u.id end end
local function figure(id)
 local hf=id and id>=0 and df.historical_figure.find(id)
 if not hf then return nil end
 local race=try(function() return df.creature_raw.find(hf.race).name[0] end)
 return {name=native(hf.name),english=english(hf.name),unit_id=unit_of[id],race=race,
  deity=try(function() return hf.flags.deity end) or nil}
end

-- The hold's artifacts: made here, or lying in the hold now.
step('artifacts',function()
 local made={}
 step('made',function() -- The world's record of artifacts made at this site, newest first.
  local ev=W.history.events
  local founded=try(function() return df.world_site.find(site_id).created_year end) or 0
  for i=#ev-1,0,-1 do
   local e=ev[i]
   if e.year<founded then break end
   if df.history_event_artifact_createdst:is_instance(e) and e.site==site_id then
    made[e.artifact_id]={year=e.year,tick=e.seconds,maker=e.creator_hfid}
   end
  end
 end)
 local arts={}
 for _,a in ipairs(W.artifacts.all) do
  local it=a.item
  local px,py,pz=nil,nil,nil
  if it then pcall(function() px,py,pz=dfhack.items.getPosition(it) end) end
  local seen=made[a.id]
  local onmap=it and px~=nil and not try(function() return it.flags.removed end)
  if seen or onmap then
   local row={id=a.id,name=native(a.name),english=english(a.name),
    item=try(function() return dfhack.df2utf(dfhack.items.getDescription(it,0,true)) end),
    kind=try(function() return df.item_type[it:getType()] end),
    value=try(function() return dfhack.items.getValue(it) end),
    here=onmap or false,made_here=seen and true or false}
   if seen then row.year=seen.year;row.tick=seen.tick;row.maker=figure(seen.maker) end
   if not row.maker then row.maker=figure(try(function() return it.maker end)) end
   local holder=try(function() return dfhack.items.getHolderUnit(it) end)
   if holder then row.held_by=holder.id end
   row.decorations=try(function() local n=0;for _,imp in ipairs(it.improvements) do n=n+1 end;return n end)
   if pz then row.z=pz end
   table.insert(arts,row)
  end
 end
 out.artifacts=arts
end)

-- Each dwarf of the hold (alive or dead): posts, squads, gods, master and apprentices, pets, places, kills.
local POS={}
step('positions',function()
 for _,e in ipairs({df.historical_entity.find(civ_id),df.historical_entity.find(group_id)}) do
  if e then
   for _,a in ipairs(e.positions.assignments) do
    for _,pp in ipairs(e.positions.own) do
     if pp.id==a.position_id then POS[e.id..':'..a.id]=dfhack.df2utf(pp.name[0]) end
    end
   end
  end
 end
end)
local pets={}
step('pets',function()
 for _,u in ipairs(W.units.active) do
  local owner=try(function() return u.relationship_ids[df.unit_relationship_type.PetOwner] end)
  if owner and owner>=0 then
   pets[owner]=pets[owner] or {}
   table.insert(pets[owner],{name=native(u.name),race=try(function() return df.creature_raw.find(u.race).name[0] end),
    alive=not dfhack.units.isDead(u)})
  end
 end
end)
local people={}
for _,u in ipairs(W.units.all) do
 if u.civ_id==civ_id and u.hist_figure_id>=0 and dfhack.units.isDwarf(u) then
  local hf=df.historical_figure.find(u.hist_figure_id)
  if hf then
   local row={born=hf.born_year,posts={},squads={},gods={},masters={},apprentices={},places={},pets=pets[u.id]}
   step('entity_links',function()
    for _,l in ipairs(hf.entity_links) do
     if df.histfig_entity_link_positionst:is_instance(l) then
      table.insert(row.posts,{post=POS[l.entity_id..':'..l.assignment_id],from=l.start_year,ours=(l.entity_id==civ_id or l.entity_id==group_id)})
     elseif df.histfig_entity_link_former_positionst:is_instance(l) then
      table.insert(row.posts,{post=POS[l.entity_id..':'..l.assignment_id],from=l.start_year,to=l.end_year,ours=(l.entity_id==civ_id or l.entity_id==group_id)})
     elseif df.histfig_entity_link_squadst:is_instance(l) then
      local sq=df.squad.find(l.squad_id)
      table.insert(row.squads,{name=sq and (sq.alias~='' and sq.alias or english(sq.name)) or nil,from=l.start_year})
     elseif df.histfig_entity_link_former_squadst:is_instance(l) then
      local sq=df.squad.find(l.squad_id)
      table.insert(row.squads,{name=sq and (sq.alias~='' and sq.alias or english(sq.name)) or nil,from=l.start_year,to=l.end_year})
     end
    end
   end)
   step('hf_links',function()
    for _,l in ipairs(hf.histfig_links) do
     local f=figure(l.target_hf)
     if f then
      if df.histfig_hf_link_deityst:is_instance(l) then f.strength=l.link_strength;table.insert(row.gods,f)
      elseif df.histfig_hf_link_masterst:is_instance(l) then table.insert(row.masters,f)
      elseif df.histfig_hf_link_former_masterst:is_instance(l) then f.former=true;table.insert(row.masters,f)
      elseif df.histfig_hf_link_apprenticest:is_instance(l) then table.insert(row.apprentices,f)
      elseif df.histfig_hf_link_former_apprenticest:is_instance(l) then f.former=true;table.insert(row.apprentices,f)
      end
     end
    end
   end)
   step('site_links',function()
    for _,l in ipairs(hf.site_links) do
     local s=df.world_site.find(l.site)
     table.insert(row.places,{site=s and english(s.name) or nil,here=(l.site==site_id),
      kind=try(function() return enum(df.histfig_site_link_type,l:getType()) end)})
    end
   end)
   step('kills',function()
    local k=hf.info.kills
    if k then
     local n=try(function() return #k.events end) or 0
     for _,c in ipairs(k.killed_count) do n=n+c end
     row.kills=n
    end
   end)
   people[tostring(u.id)]=row
  end
 end
end
out.people=people
print('WORLD_RESULT:'..require('json').encode(out))
