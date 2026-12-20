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
local function uname(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end
local citizens=nil
local function near(pos,text)
 citizens=citizens or dfhack.units.getCitizens(true,true)
 local rows={}
 for _,c in ipairs(citizens) do
  local dz=math.abs(c.pos.z-pos.z)
  if dz<=1 then
   local d=math.max(math.abs(c.pos.x-pos.x),math.abs(c.pos.y-pos.y))+dz*5
   local n=uname(c)
   if d<=15 and not text:find(n:match('^[^,]+'),1,true) then table.insert(rows,{d=d,name=n}) end
  end
 end
 table.sort(rows,function(a,b) return a.d<b.d end)
 local list={}
 for i=1,math.min(3,#rows) do list[i]=rows[i].name end
 return list
end
-- Fair play: only a creature in plain sight (not hidden, on a revealed tile) is named.
local function culprit(pos)
 local best,bd
 for _,u in ipairs(df.global.world.units.active) do
  if dfhack.units.isActive(u) and dfhack.units.isAlive(u) and not dfhack.units.isCitizen(u)
   and not dfhack.units.isFortControlled(u) and not dfhack.units.isHidden(u)
   and (dfhack.units.isInvader(u) or dfhack.units.isGreatDanger(u) or dfhack.units.isUndead(u)) then
   local f=dfhack.maps.getTileFlags(u.pos.x,u.pos.y,u.pos.z)
   local d=math.max(math.abs(u.pos.x-pos.x),math.abs(u.pos.y-pos.y))+math.abs(u.pos.z-pos.z)*5
   if f and not f.hidden and d<=12 and (not bd or d<bd) then best,bd=u,d end
  end
 end
 if not best then return nil end
 return {id=best.id,name=uname(best),race=dfhack.df2utf(dfhack.units.getRaceReadableName(best) or ''),
  profession=dfhack.units.getProfessionName(best)}
end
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
   local row={id=r.id,type=t,text=text,year=r.year,tick=r.time}
   -- Where a cry went up or a body was found, and who was there (0.99.4): the dwarves
   -- nearest the place now, and any hostile creature in plain sight beside it.
   if (t:match('^AMBUSH') or t=='CITIZEN_DEATH' or t:match('NIGHT_ATTACK')) and r.pos.z>=0 then
    row.pos={x=r.pos.x,y=r.pos.y,z=r.pos.z}
    row.near=near(r.pos,text)
    if t:match('^AMBUSH') or t:match('NIGHT_ATTACK') then row.culprit=culprit(r.pos) end
   end
   table.insert(out.reports,row)
  end
 end
end
print('REPORTS_RESULT:'..json.encode(out))
