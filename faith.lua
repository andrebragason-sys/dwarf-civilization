-- Temples for the gods the dwarves pray to (0.90.0). `p`: save, site, act, least
-- (worshippers left unanswered before a god gets a temple of its own).
-- A temple to no particular deity answers prayers to the gods of the fort's own
-- civilization; a god from beyond it needs a temple of its own, and a god's own
-- temple pleases its worshippers more (Dwarf Fortress wiki, Pray). In 261, 66
-- dwarves could not pray as they needed, 25 of them to one god, though both
-- temples stood open to all. While at least one temple stays open to every god,
-- one more is dedicated to the god most left unanswered.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local function hfname(id)
 local hf=df.historical_figure.find(id)
 return hf and dfhack.df2utf(dfhack.translation.translateName(hf.name,true)) or nil
end
local out={unmet={},temples={},dedicated=nil}
local counts={}
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local soul=u.status.current_soul
 if soul then for _,n in ipairs(soul.personality.needs) do
  if df.need_type[n.id]=='PrayOrMeditate' and n.focus_level<0 and n.deity_id>=0 then
   counts[n.deity_id]=(counts[n.deity_id] or 0)+1
  end
 end end
end
for id,c in pairs(counts) do table.insert(out.unmet,{id=id,name=hfname(id),count=c}) end
table.sort(out.unmet,function(a,b) return a.count>b.count end)
local general,has_temple={},{}
for _,b in ipairs(df.global.plotinfo.main.fortress_site.buildings) do
 if df.abstract_building_type[b:getType()]=='TEMPLE' then
  local god=(b.deity_type==df.religious_practice_type.WORSHIP_HFID) and b.deity_data.Deity or -1
  if god>=0 then has_temple[god]=true else table.insert(general,b) end
  table.insert(out.temples,{id=b.id,name=dfhack.df2utf(dfhack.translation.translateName(b.name,true)),god=god>=0 and hfname(god) or nil,
   value=b.contents.location_value})
 end
end
for _,g in ipairs(out.unmet) do
 if p.act and g.count>=(p.least or 10) and not has_temple[g.id] and #general>=2 then
  -- The least valuable open temple is given to the god; the finest stays open to all.
  table.sort(general,function(a,b) return a.contents.location_value>b.contents.location_value end)
  local t=table.remove(general)
  t.deity_type=df.religious_practice_type.WORSHIP_HFID
  t.deity_data.Deity=g.id
  out.dedicated={temple=dfhack.df2utf(dfhack.translation.translateName(t.name,true)),god=g.name,worshippers=g.count}
  break
 end
end
print('FAITH_RESULT:'..json.encode(out))
