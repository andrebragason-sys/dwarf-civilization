-- Staff for the fort's halls (0.73.0): tavern keepers and performers for the
-- taverns, scholars and a scribe for the libraries, doctors for the hospitals.
-- `p`: save, site, act, want = {INN_TAVERN={TAVERN_KEEPER=1,PERFORMER=2}, ...}.
-- The game keeps a location's staff as occupations (world.occupations.all, each
-- with its location and site); one is added the way the location screen does,
-- naming the dwarf. Candidates: adult citizens, not soldiers, not nobles, not
-- miners, not unhappy (stress under 50000), holding no other occupation; the
-- most skilled at the work first. A holder who is gone (dead, left) is replaced.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local site_id=df.global.plotinfo.site_id
local SKILLS={
 TAVERN_KEEPER={'CONVERSATION','PERSUASION','COMEDY','FLATTERY'},
 PERFORMER={'SING_MUSIC','PLAY_STRINGED_INSTRUMENT','PLAY_WIND_INSTRUMENT','PLAY_KEYBOARD_INSTRUMENT',
  'PLAY_PERCUSSION_INSTRUMENT','DANCE','POETRY','SPEAKING'},
 SCHOLAR={'LOGIC','MATHEMATICS','CRITICAL_THINKING','ASTRONOMY','CHEMISTRY','GEOGRAPHY','OPTICS_ENGINEER','FLUID_ENGINEER'},
 SCRIBE={'WRITING','PROSE','RECORD_KEEPING'},
 DOCTOR={'DIAGNOSE','SURGERY','SET_BONE','SUTURE','DRESS_WOUNDS'},
}
local function skill(u,list)
 local n=0
 for _,s in ipairs(list) do
  local ok,v=pcall(function() return dfhack.units.getEffectiveSkill(u,df.job_skill[s]) end)
  if ok and v then n=n+v end
 end
 return n
end
local function name(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end
-- Everything else a dwarf is good at: with no one skilled at the work, the
-- place goes to whoever the workshops miss least (no smith leaves the forge).
local function others(u)
 local n=0
 local s=u.status.current_soul
 if s then for _,sk in ipairs(s.skills) do n=n+sk.rating end end
 return n
end
local citizens={}
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do citizens[u.id]=u end
-- Who holds what here already; gone holders are let go.
local held,busy,out={},{},{staffed={},added={},released={}}
for i=#df.global.world.occupations.all-1,0,-1 do
 local o=df.global.world.occupations.all[i]
 if o.site_id==site_id and o.location_id>=0 then
  local u=o.unit_id>=0 and df.unit.find(o.unit_id)
  if o.histfig_id>=0 and (not u or dfhack.units.isDead(u) or not dfhack.units.isActive(u)) then
   if p.act then o.histfig_id=-1;o.unit_id=-1 end
   table.insert(out.released,o.id)
  end
  local key=o.location_id..':'..df.occupation_type[o.type]
  if o.histfig_id>=0 and o.unit_id>=0 then held[key]=(held[key] or 0)+1;busy[o.unit_id]=true end
  held['vacant:'..key]=held['vacant:'..key] or {}
  if o.histfig_id<0 then table.insert(held['vacant:'..key],o) end
 end
end
-- 0.100.174: a place made here must also be listed in its hall's own roll (the location's occupations), as the
-- location screen does; places only in the world's list were never seen by the game, and eight of nine halls showed
-- no staff at all. Places already made are listed now.
local function listed(b,o) for _,x in ipairs(b.occupations) do if x==o or x.id==o.id then return true end end return false end
out.relisted=0
for _,b in ipairs(df.global.plotinfo.main.fortress_site.buildings) do
 local ok=pcall(function() return b.occupations end)
 if ok then
  for _,o in ipairs(df.global.world.occupations.all) do
   if o.site_id==site_id and o.location_id==b.id and not listed(b,o) then
    if p.act then b.occupations:insert('#',o) end
    out.relisted=out.relisted+1
   end
  end
 end
end
local miners={}
for _,d in ipairs(df.global.plotinfo.labor_info.work_details) do
 if d.allowed_labors.MINE then for _,id in ipairs(d.assigned_units) do miners[id]=true end end
end
local cook_of={} for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_KITCHEN) do for _,id in ipairs(w.profile.permitted_workers) do cook_of[id]=true end end
local function eligible(u)
 local s=u.status.current_soul
 return dfhack.units.isAdult(u) and u.military.squad_id<0 and #(dfhack.units.getNoblePositions(u) or {})==0
  and not cook_of[u.id] and not miners[u.id] and not busy[u.id] and s and s.personality.stress<50000
  -- Never the brewers or the smiths: drink and the squads' iron come first. 0.100.174: a brewer is one skilled at
  -- it, not one merely allowed to brew; with work details nearly every civilian may, and all nine halls had stood
  -- empty of staff (43 of the 43 free citizens were 'brewers').
  and skill(u,{'BREWING'})<3 and skill(u,{'FORGE_WEAPON','FORGE_ARMOR','FORGE_FURNITURE','SMELT'})<3
end
for _,b in ipairs(df.global.plotinfo.main.fortress_site.buildings) do
 local kind=df.abstract_building_type[b:getType()]
 local wants=(p.want or {})[kind]
 if wants then
  for occ,count in pairs(wants) do
   local key=b.id..':'..occ
   local have=held[key] or 0
   out.staffed[key]=have
   while have<count do
    local best,score,spare
    for _,u in pairs(citizens) do
     if eligible(u) then
      local v=skill(u,SKILLS[occ] or {})
      local rest=others(u)-v
      if not best or v>score or (v==score and rest<spare) or (v==score and rest==spare and u.id<best.id) then
       best,score,spare=u,v,rest
      end
     end
    end
    if not best then break end
    if p.act then
     local o=table.remove(held['vacant:'..key] or {})
     if not o then
      o=df.occupation:new()
      o.id=df.global.occupation_next_id;df.global.occupation_next_id=o.id+1
      o.type=df.occupation_type[occ];o.location_id=b.id;o.site_id=site_id;o.group_id=-1
      df.global.world.occupations.all:insert('#',o)
      pcall(function() b.occupations:insert('#',o) end)
     end
     o.histfig_id=best.hist_figure_id;o.unit_id=best.id
    end
    busy[best.id]=true
    have=have+1
    out.staffed[key]=have
    table.insert(out.added,{hall=dfhack.df2utf(dfhack.translation.translateName(b.name,true)),kind=kind,occupation=occ,
     name=name(best),skill=score})
   end
  end
 end
end
print('STAFF_RESULT:'..json.encode(out))
