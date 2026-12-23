-- A pretend fort for lua/war.lua: squads of dwarves with kit, one foe, and a clock that runs.
df={global={cur_year=1,cur_year_tick=0,world={units={active={}}}},inv_item_role_type={Worn=2,Weapon=1,Strapped=10},item_type={[1]='WEAPON',[2]='SHIELD',[3]='HELM',[4]='ARMOR',[5]='PANTS',[6]='GLOVES',[7]='SHOES'},tiletype_shape={FLOOR=1},tiletype={attrs={[1]={shape=1}}}}
local units,hfs,squadlist={}, {}, {}
df.unit={find=function(id) return units[id] end}
df.historical_figure={find=function(id) return hfs[id] end}
df.squad={find=function(id) return squadlist[id] end}
local function order(kind) return {is_instance=function(_,o) return o.kind==kind end,new=function() return {kind=kind,pos={},units={n=0,insert=function(s,_,v) s.n=s.n+1 s[s.n]=v end},delete=function() end} end} end
df.squad_order_movest=order('move') df.squad_order_kill_listst=order('kill')
local timers={}
dfhack={isMapLoaded=function() return true end,timeout=function(n,_,f) timers[#timers+1]=f end,
 units={isAlive=function(u) return u.alive end,isActive=function(u) return true end,isGreatDanger=function(u) return u.great end,isMegabeast=function() return false end,isTitan=function() return false end,isSemiMegabeast=function() return false end,
  getCitizens=function() local o={} for _,u in pairs(units) do if u.citizen then o[#o+1]=u end end return o end},
 maps={getWalkableGroup=function() return 1 end,getTileType=function() return 1 end,canWalkBetween=function() return true end},buildings={findAtTile=function() return nil end}}
function xyz2pos(x,y,z) return {x=x,y=y,z=z} end
local real=ipairs
function ipairs(t) if t and t.zero then local i=-1 return function() i=i+1 if t.zero[i]~=nil then return i,t.zero[i] end end end return real(t) end
local nid=100
local function man(squad,x,kit) nid=nid+1 local inv={} for t=1,7 do if t<=kit then inv[#inv+1]={mode=t==1 and 1 or 2,item={mat_type=0,getType=function() return t end}} end end
 if kit>=7 then inv[#inv+1]={mode=2,item={mat_type=0,getType=function() return 4 end}} end
 units[nid]={id=nid,alive=true,citizen=true,pos={x=x,y=x,z=0},inventory=inv,military={squad_id=squad}} hfs[nid]={unit_id=nid} return nid end
local function squad(id,n,kit) local pos={} for i=0,9 do pos[i]={occupant=i<n and man(id,200+i,kit) or -1} end
 local o={} squadlist[id]={id=id,positions=setmetatable({zero=pos},{__len=function() return 10 end}),orders=setmetatable({insert=function(_,_,v) o[#o+1]=v end,erase=function(_,i) table.remove(o,i+1) end},{__index=function(_,k) return o[k+1] end,__len=function() return #o end})} return squadlist[id] end
function tick(n) for _=1,n do df.global.cur_year_tick=df.global.cur_year_tick+50 local now=timers timers={} for _,f in real(now) do f() end end end
return {units=units,squads=squadlist,squad=squad,foe=function(id,size,great,x) units[id]={id=id,alive=true,great=great,pos={x=x,y=x,z=0},body={size_info={size_cur=size}},military={squad_id=-1}} end}
