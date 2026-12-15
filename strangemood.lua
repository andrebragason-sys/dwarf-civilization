-- Strange moods watched (0.100.148; Brassvessels, year 262: Ducim Delethavuz, armorer, was taken by a mood at the forge;
-- it failed, he went stark raving mad and died of thirst). A player opens the moody dwarf's sheet, reads what the mood
-- demands, and makes sure the fort has it: here each demand of the mood's job is counted against the items in the fort
-- (the game's own test, dfhack.job.isSuitableItem / isSuitableMaterial), forbidden ones are allowed again (p.act), and
-- what the fort lacks is reported. `p`: save, site, act.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local STRANGE={Fey=true,Secretive=true,Possessed=true,Macabre=true,Fell=true}
local out={moods={}}
local function usable(i)
 local f=i.flags
 return not (f.in_job or f.trader or f.dump or f.garbage_collect or f.construction or f.in_building or f.owned or f.rotten
             or f.removed or f.spider_web or f.hostile or f.on_fire)
end
local function words(ji)
 local t=ji.item_type>=0 and df.item_type[ji.item_type] or 'any item'
 local mat=''
 if ji.mat_type>=0 then local m=dfhack.matinfo.decode(ji.mat_type,ji.mat_index) mat=m and (m:toString()..' ') or '' end
 local kinds={}
 for _,k in ipairs({'bone','shell','horn','pearl','tooth','ivory','silk','leather','yarn','metal','glass','gem','plant','wood','stone','any_cloth'}) do
  local ok,v=pcall(function() return ji.flags2[k] end)
  if ok and v then kinds[#kinds+1]=k end
  ok,v=pcall(function() return ji.flags1[k] end)
  if ok and v then kinds[#kinds+1]=k end
  ok,v=pcall(function() return ji.flags3[k] end)
  if ok and v then kinds[#kinds+1]=k end
 end
 return (mat..t..(#kinds>0 and (' ('..table.concat(kinds,', ')..')') or '')):lower()
end
for _,u in ipairs(dfhack.units.getCitizens(true)) do
 local m=u.mood>=0 and df.mood_type[u.mood]
 if m and STRANGE[m] then
  local j=u.job.current_job
  local rec={id=u.id,name=dfhack.units.getReadableName(u),mood=m,skill=df.job_skill[u.job.mood_skill],
             thirst=u.counters2.thirst_timer,hunger=u.counters2.hunger_timer,demands={},
             job=j and df.job_type[j.job_type],workshop=false}
  if j then
   local holder=dfhack.job.getHolder(j)
   rec.workshop=holder and df.building_type[holder:getType()] or false
   local held={}
   for _,ref in ipairs(j.items) do held[ref.job_item_idx]=(held[ref.job_item_idx] or 0)+1 end
   for idx,ji in ipairs(j.job_items.elements) do
    local d={what=words(ji),need=ji.quantity,held=held[idx] or 0,free=0,forbidden=0,freed=0}
    if d.held<ji.quantity then
     local list=ji.item_type>=0 and df.global.world.items.other[df.items_other_id[df.item_type[ji.item_type]] or 'IN_PLAY']
                or df.global.world.items.other.IN_PLAY
     local looked=0
     for _,i in ipairs(list or {}) do
      looked=looked+1
      if looked>150000 then break end
      local it=i:getType()
      if usable(i) and dfhack.job.isSuitableItem(ji,it,i:getSubtype())
        and dfhack.job.isSuitableMaterial(ji,i:getMaterial(),i:getMaterialIndex(),it) then
       if i.flags.forbid then
        d.forbidden=d.forbidden+1
        if p.act and d.freed<ji.quantity then i.flags.forbid=false;d.freed=d.freed+1 end
       else d.free=d.free+1 end
       if d.free+d.forbidden>=ji.quantity+5 then break end
      end
     end
    end
    rec.demands[#rec.demands+1]=d
   end
  end
  out.moods[#out.moods+1]=rec
 end
end
print('MOOD_RESULT:'..json.encode(out))
