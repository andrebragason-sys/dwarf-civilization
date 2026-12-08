-- The game's own reports, for the chronicle (0.97.0). `p`: save, site, after (the
-- last report id already read; -1 for none), first (how many to take back on the
-- first reading). Returns the reports after `after` that are not fight spam or
-- bookkeeping: strikes of ore and gems, masterpieces, visitors, petitions, moods,
-- ghosts, beasts, crimes, the military's comings and goings, merchants, seasons...
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local SKIP={CANCEL_JOB=true,STAND_UP=true,NOT_STUNNED=true,EXHAUSTION=true,LOSE_EMOTION=true,
 CONSTRUCTION_SUSPENDED=true,JOB_OVERWRITTEN=true,DEMAND_FORGOTTEN=false,MOOD_BUILDING_CLAIMED=false,
 UNCONSCIOUS=true,PASSES_OUT=true,REGAIN_CONSCIOUSNESS=true,NAUSEA=true,VOMIT=true,DIZZINESS=true,
 WAKE_UP=true,FALL_OVER=true,DODGE_FLYING_OBJECT=true,SKIP_ON_LIQUID=true,FEEL_GHOST=false,
 RESEARCH_BREAKTHROUGH=false,NIGHT_ATTACK_STARTS=false,AMBUSH_DEFENDER=false}
local out={reports={},last=p.after or -1,skipped=0}
local rs=df.global.world.status.reports
local start=0
if (p.after or -1)<0 then start=math.max(0,#rs-(tonumber(p.first) or 200)) end
for i=start,#rs-1 do
 local r=rs[i]
 if r.id>(p.after or -1) then
  out.last=math.max(out.last,r.id)
  local t=df.announcement_type[r.type] or tostring(r.type)
  if SKIP[t] or t:match('^COMBAT_') or r.flags.continuation then
   out.skipped=out.skipped+1
  elseif #out.reports<400 then
   -- A report too long for one line goes on in the next ones (continuation).
   local text=dfhack.df2utf(r.text)
   local k=i+1
   while k<#rs and rs[k].flags.continuation do text=text..' '..dfhack.df2utf(rs[k].text);k=k+1 end
   table.insert(out.reports,{id=r.id,type=t,text=text,year=r.year,tick=r.time})
  end
 end
end
print('REPORTS_RESULT:'..json.encode(out))
