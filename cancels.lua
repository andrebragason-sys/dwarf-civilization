-- What the game's reports say went wrong (0.100.215; owner 2026-12-17 "make those fixes"): every "X cancels JOB:
-- REASON." and every breakdown ("slipped into depression", a tantrum, melancholy, raving, berserk) since the last
-- report read. `p`: save, site, since (report id). The alerts service routes them to the rule that can answer them.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local reps=df.global.world.status.reports
local out={last=p.since or -1,cancels={},breaks={}}
local BREAKS={{'slipped into depression','depression'},{'tantrum','tantrum'},{'melancholy','melancholy'},
 {'stark raving','raving'},{'berserk','berserk'},{'oblivious','oblivious'}}
local seen={}
local first=math.max(0,#reps-3000)
for i=first,#reps-1 do
 local r=reps[i]
 if r.id>(p.since or -1) then
  out.last=math.max(out.last,r.id)
  local text=dfhack.df2utf(r.text)
  local who,job,why=text:match('^(.-) cancels (.-): (.-)%.?$')
  if who then
   local key=job..'|'..why
   local e=seen[key]
   if not e then e={job=job,reason=why,n=0,who=who};seen[key]=e;table.insert(out.cancels,e) end
   e.n=e.n+1
  else
   local low=text:lower()
   for _,b in ipairs(BREAKS) do
    if low:find(b[1],1,true) then
     local name=text:match('^(.-) has ') or text:match('^(.-) is ') or text
     if #out.breaks<20 then table.insert(out.breaks,{name=name,kind=b[2],text=text}) end
     break
    end
   end
  end
 end
end
if #reps>0 and (p.since or -1)<0 then out.last=reps[#reps-1].id end
print('CANCELS_RESULT:'..require('json').encode(out))
