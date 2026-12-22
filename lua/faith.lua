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
  -- 0.100.419: a temple given to a religion is no longer open to all; counted as open, the last open one was given away beside it.
  local given=b.deity_type~=-1 and b.deity_data.Deity>=0
  if god>=0 then has_temple[god]=true elseif not given then table.insert(general,b) end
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
-- Statues for the temples (0.100.28; owner, 2026-12-09 18:01: "temples need to have a certain
-- amount of value inside them and shrines, look up and improve"). The DF wiki: a temple under
-- 2,000 in value is only a shrine and answers no petition; at 10,000 it is a temple complex, the
-- one place a high priesthood can be recognised. The fort's temples stood at 2,476, 4,806 and
-- 5,432, two of them furnished with a box or two. A temple under 10,000 is given statues on its
-- floor, two at a time, while no more than two wait to be made, on tiles off the walls and off
-- every other row, so the way through stays open; the masons make them (fortress_stocks).
out.adorned=0;out.statues_waiting=0;out.temple_values={}
if p.act and p.adorn then
 local TARGET=10000
 for _,b in ipairs(df.global.plotinfo.main.fortress_site.buildings) do
  if df.abstract_building_type[b:getType()]=='TEMPLE' then
   local value=b.contents.location_value
   table.insert(out.temple_values,{name=dfhack.df2utf(dfhack.translation.translateName(b.name,true)),value=value})
   for _,zid in ipairs(b.contents.building_ids) do
    local z=df.building.find(zid)
    if z and value<TARGET then
     local waiting,statues=0,0
     for _,cb in ipairs(z.contained_buildings) do
      if cb:getType()==df.building_type.Statue then
       statues=statues+1
       if cb:getBuildStage()<cb:getMaxBuildStage() then waiting=waiting+1 end
      end
     end
     out.statues_waiting=out.statues_waiting+waiting
     local placed=0
     for y=z.y1+1,z.y2-1,2 do for x=z.x1+1,z.x2-1,2 do
      if waiting+placed<2 and placed<2 then
       local tt=dfhack.maps.getTileType(x,y,z.z)
       local shape=tt and df.tiletype_shape[df.tiletype.attrs[tt].shape]
       local f=dfhack.maps.getTileFlags(x,y,z.z)
       local clear=true
       for dx=-1,1 do for dy=-1,1 do
        local t2=dfhack.maps.getTileType(x+dx,y+dy,z.z)
        local s2=t2 and df.tiletype_shape[df.tiletype.attrs[t2].shape]
        if s2~='FLOOR' or dfhack.buildings.findAtTile(x+dx,y+dy,z.z) and (dx~=0 or dy~=0) and not df.building_civzonest:is_instance(dfhack.buildings.findAtTile(x+dx,y+dy,z.z)) then clear=false end
       end end
       local here=dfhack.buildings.findAtTile(x,y,z.z)
       if shape=='FLOOR' and f and not f.hidden and f.flow_size==0 and clear and (not here or df.building_civzonest:is_instance(here)) then
        local ok,nb=pcall(dfhack.buildings.constructBuilding,{type=df.building_type.Statue,pos=xyz2pos(x,y,z.z)})
        if ok and nb then
         pcall(function() require('plugins.buildingplan').addPlannedBuilding(nb) end)
         placed=placed+1
        end
       end
      end
     end end
     out.adorned=out.adorned+placed
     out.statues_waiting=out.statues_waiting+placed
    end
   end
  end
 end
end
print('FAITH_RESULT:'..json.encode(out))
