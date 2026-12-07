-- Answering petitions (0.74.0; owner, 2026-12-07: accept residency up to the
-- allowed share; immigrants always welcome). `p`: save, site, act,
-- room (performers and monster slayers that may still be admitted),
-- reasons (residency reasons that count against that share).
-- A petition is answered the way the game records an answer: the agreement's
-- "not accepted" mark is cleared and it leaves the list of petitions waiting; a
-- visitor admitted to live here is marked resident. Location petitions (a
-- guildhall, a temple) are accepted and reported, so a hall can be built.
-- Nothing is done while the petitions screen is open in the game.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local out={accepted={},waiting=0,skipped=0,ui_open=false}
-- The screen on view (the interface flag can stay set after the screen is closed).
local open=false
pcall(function()
 for _,f in ipairs(dfhack.gui.getCurFocus(true)) do if tostring(f):find('Petitions') then open=true end end
end)
if open then out.ui_open=true;print('PETITIONS_RESULT:'..json.encode(out));return end
local counts={}
for _,r in ipairs(p.reasons or {}) do counts[r]=true end
local room=p.room or 0
local list=df.global.plotinfo.petitions
for i=#list-1,0,-1 do
 local id=list[i]
 local a=df.agreement.find(id)
 local d=a and a.details[0]
 local kind=d and df.agreement_details_type[d.type]
 out.waiting=out.waiting+1
 local accept,rec=false,{id=id,kind=kind}
 if kind=='Residency' then
  local reason=df.history_event_reason[d.data.Residency.reason]
  rec.reason=reason
  local hf
  for _,pt in ipairs(a.parties) do if #pt.histfig_ids>0 then hf=df.historical_figure.find(pt.histfig_ids[0]) end end
  rec.name=hf and dfhack.df2utf(dfhack.translation.translateName(hf.name,false)) or nil
  if counts[reason] then
   if room>0 then accept=true;room=room-1 end
  else
   accept=true  -- Not a performer or monster slayer (a scholar, say): welcome, like any immigrant.
  end
  if accept and p.act then
   local u=hf and df.unit.find(hf.unit_id)
   if u then pcall(function() u.flags2.resident=true end) end
   rec.unit=u and u.id or nil
  end
 elseif kind=='Location' then
  local l=d.data.Location
  rec.location=df.abstract_building_type[l.type]
  rec.profession=df.profession[l.profession]
  rec.tier=l.tier
  accept=true
 end
 if accept then
  if p.act then
   a.flags.petition_not_accepted=false
   list:erase(i)
  end
  table.insert(out.accepted,rec)
 else
  out.skipped=out.skipped+1
 end
end
print('PETITIONS_RESULT:'..json.encode(out))
