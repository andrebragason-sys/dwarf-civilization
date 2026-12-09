-- Brawls among our own (0.100.26; owner, 2026-12-09 17:17: "A lot of dwarves died of
-- suffocation, read up on what we can do about it and improve"). Since 263, 51 of our dwarves
-- suffocated, almost all in fist fights with their own: punches and grips to the neck. The game
-- keeps a fight as a Conflict activity; bystanders join it ("This is my fight too"), friends on
-- either side, until it is a melee. DFHack's fix/loyaltycascade halts every fight that involves
-- our citizens (real enemies take it up again after a moment) and mends any dwarf who has come
-- to count his own civilisation as the enemy. `p`: save, site, act, sweep (bool: run the fix
-- even with no brawl, for a cascade that has not yet come to blows).
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={brawls={},fights=0,stopped=false}
local function units_of(obj,acc)
 -- Every unit id named in an activity event's sides (their layout differs between versions).
 pcall(function()
  for k,v in pairs(obj) do
   if k=='unit_ids' or k=='units' then for _,id in ipairs(v) do acc[id]=true end
   elseif type(v)=='userdata' and (k=='sides' or tostring(k):find('side')) then
    for _,side in ipairs(v) do units_of(side,acc) end
   end
  end
 end)
end
for _,a in ipairs(df.global.world.activities.all) do
 if a.type==df.activity_entry_type.Conflict then
  out.fights=out.fights+1
  local ids={}
  for _,ev in ipairs(a.events) do units_of(ev,ids) end
  local ours,foe,names=0,false,{}
  for id,_ in pairs(ids) do
   local u=df.unit.find(id)
   if u and not dfhack.units.isDead(u) then
    if dfhack.units.isDanger(u) or dfhack.units.isInvader(u) then foe=true end
    if dfhack.units.isCitizen(u) then ours=ours+1 end
    if #names<8 then table.insert(names,dfhack.df2utf(dfhack.units.getReadableName(u))) end
   end
  end
  if ours>=1 and not foe and next(ids)~=nil then
   local where=nil
   for id,_ in pairs(ids) do local u=df.unit.find(id) if u then where={x=u.pos.x,y=u.pos.y,z=u.pos.z} break end end
   table.insert(out.brawls,{id=a.id,citizens=ours,people=names,where=where})
  end
 end
end
if p.act and (#out.brawls>0 or p.sweep) then
 local ok,text=pcall(dfhack.run_command_silent,'fix/loyaltycascade')
 out.stopped=ok and #out.brawls>0
 out.fix=ok and tostring(text):sub(1,400) or tostring(text):sub(1,200)
end
print('BRAWL_RESULT:'..json.encode(out))
