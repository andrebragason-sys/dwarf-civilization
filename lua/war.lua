-- War by the owner's rule (2026-12-23 09:18; 0.100.459), put before defence.lua. "If we have 4 full squads at least 75% kitted out,
-- keep access to the depths open and send squads to kill any threat (how many based on the threat, for example troglodytes 1 squad is
-- enough, great beasts and titans send all squads (ideally have the harness gather the squads at a muster point ... then once they are
-- there move to attack together in force."
WAR={}
local function unit_of(pos) local hf=pos.occupant>=0 and df.historical_figure.find(pos.occupant) return hf and df.unit.find(hf.unit_id) or nil end
WAR.unit_of=unit_of
-- How much of his kit a soldier wears: weapon, shield, helm, two for the body, legs, hands, feet; metal only.
function WAR.kit(u)
 local n,body,seen=0,0,{}
 for _,inv in ipairs(u.inventory) do
  local it=inv.item local t=df.item_type[it:getType()]
  if it.mat_type==0 and (inv.mode==df.inv_item_role_type.Worn or inv.mode==df.inv_item_role_type.Weapon or inv.mode==df.inv_item_role_type.Strapped) then
   if t=='ARMOR' then body=math.min(2,body+1)
   elseif (t=='WEAPON' or t=='SHIELD' or t=='HELM' or t=='PANTS' or t=='GLOVES' or t=='SHOES') and not seen[t] then seen[t]=true;n=n+1 end
  end
 end
 return (n+body)/8
end
function WAR.muster_roll(squads)
 local out={}
 for _,sq in ipairs(squads) do
  local n,kit=0,0
  for _,pos in ipairs(sq.positions) do local u=unit_of(pos) if u and dfhack.units.isAlive(u) then n=n+1;kit=kit+WAR.kit(u) end end
  table.insert(out,{id=sq.id,members=n,places=#sq.positions,kit=n>0 and math.floor(100*kit/n+0.5) or 0})
 end
 return out
end
-- Squads that are full and wear `share` percent of their kit; once the depths are open, a little less keeps them open.
function WAR.ready(roll,share)
 local n=0 for _,s in ipairs(roll) do if s.members>=s.places and s.kit>=share then n=n+1 end end return n
end
-- How many squads a threat asks for: all of them for a great beast, else one for every ten dwarves' worth of foe.
function WAR.need(ids,most)
 local power=0
 for _,id in ipairs(ids) do local u=df.unit.find(id)
  if u then
   if dfhack.units.isGreatDanger(u) or dfhack.units.isMegabeast(u) or dfhack.units.isTitan(u) or dfhack.units.isSemiMegabeast(u) then return most,'a great beast' end
   local size=70000 pcall(function() size=u.body.size_info.size_cur end)
   power=power+math.max(1,size/70000)
  end
 end
 return math.max(1,math.min(most,math.ceil(power/10))),string.format('foes worth %d dwarves',math.ceil(power))
end
-- Where to gather: open floor of ours nearest the way the threat would come (the hatch over the depths, or the gate).
function WAR.muster_point(foe,ways,home)
 local way for _,w in ipairs(ways) do local d=math.abs(w.x-foe.x)+math.abs(w.y-foe.y)+8*math.abs(w.z-foe.z) if not way or d<way.d then way={x=w.x,y=w.y,z=w.z,d=d} end end
 if not way then return nil end
 local best
 for dz=0,3 do for dx=-14,14 do for dy=-14,14 do
  local x,y,z=way.x+dx,way.y+dy,way.z+dz
  if dfhack.maps.getWalkableGroup(xyz2pos(x,y,z))==home and not dfhack.buildings.findAtTile(x,y,z) then
   local open=0
   for ax=-2,2 do for ay=-2,2 do local t=dfhack.maps.getTileType(x+ax,y+ay,z) if t and df.tiletype.attrs[t].shape==df.tiletype_shape.FLOOR then open=open+1 end end end
   local d=math.abs(dx)+math.abs(dy)+6*dz-(open>=20 and 12 or 0)
   if open>=9 and (not best or d<best.d) then best={x=x,y=y,z=z,d=d} end
  end
 end end end
 return best
end
local function near(a,b,r,dz) return math.abs(a.x-b.x)<=r and math.abs(a.y-b.y)<=r and math.abs(a.z-b.z)<=dz end
function WAR.pressing(ids,squads)     -- a foe upon dwarves who are not soldiers sent at it: no time to gather
 local sent={} for _,s in ipairs(squads or {}) do sent[s]=true end
 for _,c in ipairs(dfhack.units.getCitizens(true)) do if not sent[c.military.squad_id] then
  for _,id in ipairs(ids) do local u=df.unit.find(id) if u and dfhack.units.isAlive(u) and near(c.pos,u.pos,15,1) and dfhack.maps.canWalkBetween(c.pos,u.pos) then return true end end
 end end
 return false
end
local function drop(sq,w)             -- take back our own orders
 for i=#sq.orders-1,0,-1 do local o=sq.orders[i]
  if (df.squad_order_movest:is_instance(o) and w.muster and o.pos.x==w.muster.x and o.pos.y==w.muster.y and o.pos.z==w.muster.z)
   or (df.squad_order_kill_listst:is_instance(o) and o.title=='Overseer: defend the fortress') then sq.orders:erase(i);o:delete() end end
end
local function living(ids) local out={} for _,id in ipairs(ids) do local u=df.unit.find(id) if u and dfhack.units.isActive(u) and dfhack.units.isAlive(u) then table.insert(out,id) end end return out end
function WAR.order(sq,w)              -- the order that fits the state the war is in
 drop(sq,w)
 local o
 if w.state=='attack' then
  local ids=living(w.targets) if #ids==0 then return false end
  o=df.squad_order_kill_listst:new() o.title='Overseer: defend the fortress'
  for _,id in ipairs(ids) do o.units:insert('#',id) end
 else o=df.squad_order_movest:new() o.pos.x=w.muster.x;o.pos.y=w.muster.y;o.pos.z=w.muster.z;o.point_id=-1 end
 o.year=df.global.cur_year;o.year_tick=df.global.cur_year_tick
 sq.orders:insert('#',o)
 return true
end
local function clock() return df.global.cur_year*403200+df.global.cur_year_tick end
function WAR.gathered(w)
 local all,here=0,0
 for _,id in ipairs(w.squads) do local sq=df.squad.find(id) if sq then for _,pos in ipairs(sq.positions) do local u=unit_of(pos)
  if u and dfhack.units.isActive(u) and dfhack.units.isAlive(u) then all=all+1 if w.muster and near(u.pos,w.muster,9,1) then here=here+1 end end end end end
 return here,all
end
-- The watch runs in the game itself, every fifty ticks: the harness looks only once in some days, far too seldom to lead a charge.
function WAR.watch()
 local w=rawget(_G,'claude_war')
 if not w or not dfhack.isMapLoaded() then rawset(_G,'claude_war_on',nil) return end
 if #living(w.targets)==0 then
  for _,id in ipairs(w.squads) do local sq=df.squad.find(id) if sq then drop(sq,w) end end
  w.over=clock();rawset(_G,'claude_war_past',w);rawset(_G,'claude_war',nil);rawset(_G,'claude_war_on',nil) return
 end
 if w.state=='muster' then
  local here,all=WAR.gathered(w) w.here,w.all=here,all
  local why=(here>=0.7*all and 'gathered') or (WAR.pressing(w.targets,w.squads) and 'the foe is upon our people') or (clock()-w.since>2*1200 and 'waited two days') or nil
  if why then
   w.state='attack';w.why=why;w.charged=clock()
   for _,id in ipairs(w.squads) do local sq=df.squad.find(id) if sq then WAR.order(sq,w) end end
  end
 end
 dfhack.timeout(50,'ticks',WAR.watch)
end
-- Begin a war or go on with it. Returns {squad id=true} for the squads that are sent.
function WAR.lead(ids,squads,roll,ways,home,inside)
 local w=rawget(_G,'claude_war')
 local need,why=WAR.need(ids,#squads)
 if w then
  local same=false local old={} for _,id in ipairs(w.targets) do old[id]=true end for _,id in ipairs(ids) do if old[id] then same=true end end
  if not same then for _,id in ipairs(w.squads) do local sq=df.squad.find(id) if sq then drop(sq,w) end end w=nil end
 end
 local kit={} for _,s in ipairs(roll) do kit[s.id]=s end
 local order={} for _,sq in ipairs(squads) do table.insert(order,sq.id) end
 table.sort(order,function(a,b) local x,y=kit[a],kit[b] if x.members*x.kit~=y.members*y.kit then return x.members*x.kit>y.members*y.kit end return a<b end)
 local chosen={} for i=1,math.min(need,#order) do chosen[i]=order[i] end
 if not w then
  local foe=df.unit.find(ids[1])
  local at=not inside and foe and not WAR.pressing(ids,chosen) and WAR.muster_point(foe.pos,ways,home) or nil
  w={state=at and 'muster' or 'attack',muster=at,since=clock(),why=(not at) and (inside and 'the foe is inside' or 'no time or no place to gather') or nil}
 elseif #chosen<#w.squads then chosen=w.squads end        -- nobody is called back while it lasts
 w.targets=ids;w.squads=chosen;w.need=need;w.threat=why
 rawset(_G,'claude_war',w)
 local sent={} for _,id in ipairs(chosen) do sent[id]=true end
 if not rawget(_G,'claude_war_on') then rawset(_G,'claude_war_on',true) dfhack.timeout(50,'ticks',WAR.watch) end
 return sent,w
end
function WAR.stand_down()
 local w=rawget(_G,'claude_war') if not w then return end
 for _,id in ipairs(w.squads) do local sq=df.squad.find(id) if sq then drop(sq,w) end end
 rawset(_G,'claude_war',nil)
end
