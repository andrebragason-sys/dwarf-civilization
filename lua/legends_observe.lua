-- Fixed read-only observation of what the dwarves' own civilization remembers:
-- its name, its rulers, its settlements and the wars it fought. This is common
-- knowledge to the dwarves (history, not hidden map data), so reading it is fair
-- play. Every field is individually guarded: one unsupported structure cannot
-- hide the rest. `p` (save, site) is supplied by the Python wrapper.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function native(n) return dfhack.df2utf(dfhack.translation.translateName(n)) end
local function english(n) return dfhack.df2utf(dfhack.translation.translateName(n,true)) end
local out={status='observed',year=df.global.cur_year,failed_fields={}}
local function field(name,f,...)
 local ok,v=pcall(f,...)
 if ok then return v end
 out.failed_fields[name]=tostring(v);return nil
end
local civ_id=df.global.plotinfo.civ_id
local function people(id)
 local e=df.historical_entity.find(id)
 if not e then return nil end
 local who={name=english(e.name),native=native(e.name)}
 pcall(function() who.race=df.creature_raw.find(e.race).name[1] end)
 return who
end
local function people_name(id)
 local who=people(id)
 if who and who.name and who.name~='' then return who.name..(who.race and (' ('..who.race..')') or '') end
 return 'an unnamed people'
end
out.civilization=field('civilization',function() return people(civ_id) end)
out.world_name=field('world_name',function() return english(df.global.world.world_data.name) end)
out.site=field('site',function()
 local s=df.world_site.find(df.global.plotinfo.site_id)
 local site={name=english(s.name),native=native(s.name)}
 pcall(function() site.founded=s.created_year end)
 return site end)
out.rulers=field('rulers',function()
 local e=df.historical_entity.find(civ_id)
 local found={}
 for _,a in ipairs(e.positions.assignments) do
  if a.histfig~=-1 and #found<4 then
   local pos=nil
   for _,own in ipairs(e.positions.own) do if own.id==a.position_id then pos=own end end
   local hf=df.historical_figure.find(a.histfig)
   if pos and hf then
    table.insert(found,{title=pos.name[0],name=native(hf.name),name_english=english(hf.name)})
   end
  end
 end
 return found end)
out.settlements=field('settlements',function()
 local count,names=0,{}
 for _,s in ipairs(df.global.world.world_data.sites) do
  if s.civ_id==civ_id then
   count=count+1
   if #names<8 and s.id~=df.global.plotinfo.site_id then
    table.insert(names,{name=english(s.name),kind=string.lower(tostring(df.world_site_type[s.type]))})
   end
  end
 end
 return {count=count,some=names} end)
out.wars=field('wars',function()
 local wars={}
 for _,c in ipairs(df.global.world.history.event_collections.all) do
  if df.history_event_collection_warst:is_instance(c) then
   local side=nil
   local attackers,defenders={},{}
   for _,id in ipairs(c.attacker_civ) do
    if id==civ_id then side='attacker' end
    table.insert(attackers,people_name(id))
   end
   for _,id in ipairs(c.defender_civ) do
    if id==civ_id then side='defender' end
    table.insert(defenders,people_name(id))
   end
   if side then
    local war={name=english(c.name),started=c.start_year,our_side=side,attackers=attackers,defenders=defenders}
    if c.end_year>=0 then war.ended=c.end_year end
    pcall(function() war.battles=#c.collections end)
    table.insert(wars,war)
   end
  end
 end
 table.sort(wars,function(a,b) return a.started>b.started end)
 local recent={}
 for i=1,math.min(8,#wars) do recent[i]=wars[i] end
 return recent end)
print('LORE_RESULT:'..require('json').encode(out))
