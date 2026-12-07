-- How the fort feels. `p`: save, site, recent (ticks: thoughts newer than this count).
-- Read only. For every citizen: stress (the game's own number; higher is worse),
-- the needs left unmet (focus badly down), and the strongest recent feelings with
-- the thought behind each. The same bands as the live page: miserable at 90000
-- or in a bad mood, unhappy at 50000, content at -25000 or below.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local BAD={Berserk=true,Melancholy=true,Insane=true,Fell=true,Macabre=true,Traumatized=true}
local now=df.global.cur_year*403200+df.global.cur_year_tick
local recent=p.recent or 33600
local out={bands={miserable=0,unhappy=0,getting_by=0,content=0},people={},needs={},thoughts={},
 total=0,stress_sum=0,moody={}}
local function name(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end
local function enum(e,v) local s=e[v];return s and tostring(s) or tostring(v) end
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 local soul=u.status.current_soul
 if soul and not dfhack.units.isBaby(u) then
  local per=soul.personality
  local stress=per.stress
  local mood=u.mood>=0 and enum(df.mood_type,u.mood) or nil
  local band
  if (mood and BAD[mood]) or stress>=90000 then band='miserable'
  elseif stress>=50000 then band='unhappy'
  elseif stress<=-25000 then band='content'
  else band='getting_by' end
  out.bands[band]=out.bands[band]+1
  out.total=out.total+1;out.stress_sum=out.stress_sum+stress
  if mood then table.insert(out.moody,{name=name(u),mood=mood}) end
  -- Needs: focus below -999 is the game's "distracted" and worse.
  local unmet={}
  for _,n in ipairs(per.needs) do
   if n.focus_level< -999 then
    local k=enum(df.need_type,n.id)
    table.insert(unmet,k);out.needs[k]=(out.needs[k] or 0)+1
   end
  end
  -- Feelings in the recent past: the emotion, its thought and how strong.
  local felt={}
  for _,e in ipairs(per.emotions) do
   local at=e.year*403200+e.year_tick
   if now-at<=recent and e.thought>=0 then
    local div=0
    pcall(function() div=df.emotion_type.attrs[e.type].divider end)
    local th=enum(df.unit_thought_type,e.thought)
    local key=(div>0 and '-' or (div<0 and '+' or '='))..th
    out.thoughts[key]=(out.thoughts[key] or 0)+1
    table.insert(felt,{emotion=enum(df.emotion_type,e.type),thought=th,strength=e.strength,bad=div>0})
   end
  end
  table.sort(felt,function(a,b) return a.strength>b.strength end)
  local top={}
  for i=1,math.min(4,#felt) do top[i]=felt[i] end
  table.insert(out.people,{id=u.id,name=name(u),stress=stress,band=band,mood=mood,
   soldier=u.military.squad_id>=0,unmet=unmet,felt=top,
   stress_vulnerability=per.traits.STRESS_VULNERABILITY})
 end
end
print('MOODS_RESULT:'..json.encode(out))
