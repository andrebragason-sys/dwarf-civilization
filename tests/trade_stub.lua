-- A pretend merchant for lua/trade_screen.lua (0.100.369). arg[1]: the lua folder, arg[2]: a rich or poor fort.
local dir=arg[1] local rich=arg[2]=='rich'
local types={} local n=0
local function T(k) if not types[k] then n=n+1 types[k]=n types[n]=k end return types[k] end
local function vec(t) t=t or {} local v={} for i,x in ipairs(t) do v[i-1]=x end
 return setmetatable({},{__index=v,__len=function() return #t end,__ipairs=function() local i=-1 return function() i=i+1 if i<#t then return i,v[i] end end end}) end
local real=ipairs function ipairs(x) local m=getmetatable(x) if m and m.__ipairs then return m.__ipairs(x) end return real(x) end
local function item(t,tok,v,o) o=o or {} local it={t=t,tok=tok,v=v,name=o.name or t,inside=o.inside or {},n=o.n or 1,
 flags=setmetatable(o.flags or {weight_computed=true},{__index=function() return false end}),general_refs=vec{},weight={whole=o.w or 1,fraction=0},classes=o.classes or {}}
 function it:getType() return T(self.t) end function it:getStackSize() return self.n end function it:getSubtype() return 0 end
 function it:isAnimalProduct() return false end function it:getMaterial() return 0 end function it:getMaterialIndex() return 0 end return it end
local ours,theirs={},{}
local store={DRINK=rich and {item('DRINK','PLANT:X:DRINK',5,{n=5000})} or {},SMALLGEM={},BAR={}}
if rich then for i=1,50 do ours[#ours+1]=item('SMALLGEM','INORGANIC:RUBY',400,{name='ruby',w=0}) end end
for i=1,30 do ours[#ours+1]=item('GOBLET','INORGANIC:SLATE',10,{name='goblet',w=5}) end
ours[#ours+1]=item('BIN','PLANT:OAK:WOOD',9000,{name='our bin',inside={ours[1]}})
ours[#ours+1]=item('CROWN','INORGANIC:GOLD',90000,{name='artifact',flags={artifact=true,weight_computed=true}})
for i=1,40 do theirs[#theirs+1]=item('FISH','X',10,{name='cave fish',n=5}) end
for i=1,60 do theirs[#theirs+1]=item('BAR','INORGANIC:STEEL',150,{name='steel bar'}) end
for i=1,30 do theirs[#theirs+1]=item('BOULDER','INORGANIC:LIMESTONE',6,{name='limestone',classes={'FLUX'}}) end
theirs[#theirs+1]=item('BARREL','PLANT:OAK:WOOD',60,{name='beer barrel',inside={item('DRINK','PLANT:X:DRINK',5,{n=25})}})
theirs[#theirs+1]=item('INSTRUMENT','X',5,{name='flute'})
local function flags(t) local v={} for i=0,#t-1 do v[i]={selected=false} end return v end
local trade={open=true,choosing_merchant=false,mer={},good={[0]=vec(theirs),[1]=vec(ours)},goodflag={[0]=flags(theirs),[1]=flags(ours)},talkline=0}
local none=setmetatable({},{__index=function() return vec{} end})
df={global={world={cur_savegame={save_dir='s'},items={other=setmetatable({},{__index=function(_,k) return vec(store[k] or {}) end})},units={active=vec{}},buildings={other=none}},
 plotinfo={site_id=1},game={main_interface={trade=trade}},gps={}},item_type=setmetatable({},{__index=function(_,k) if type(k)=='number' then return types[k] end return T(k) end}),
 talk_line_type={},general_ref_type={}}
dfhack={isMapLoaded=function() return true end,world={isFortressMode=function() return true end},gui={getCurFocus=function() return {} end},
 matinfo={decode=function(i) local r={} for k,c in real(i.classes) do r[k]={value=c} end
  return {getToken=function() return i.tok end,material={flags=setmetatable({},{__index=function() return false end}),reaction_class=vec(r)}} end},
 items={getContainedItems=function(i) return i.inside end,getReadableDescription=function(i) return i.name end,getSubtypeDef=function() end},job={isSuitableItem=function() end}}
local function enc(v) if type(v)=='table' then if #v>0 then local t={} for _,x in real(v) do t[#t+1]=enc(x) end return '['..table.concat(t,',')..']' end
 local t={} for k,x in pairs(v) do t[#t+1]=string.format('%q:%s',tostring(k),enc(x)) end return '{'..table.concat(t,',')..'}' end
 if type(v)=='string' then return string.format('%q',v) end return tostring(v) end
package.loaded.json={encode=enc} package.loaded.gui={}
function reqscript() return {is_tree_lover_caravan=function() return false end,is_animal_lover_caravan=function() return false end,get_perceived_value=function(i) return i.v end} end
p={save='s',site=1,mode='select',margin=tonumber(arg[3] or '1.15'),targets={steel={want=40,score=98},flux={want=20,score=96},drink={want=1770,score=76,urgent=500},food={want=100,score=74}}}
local function read(f) local h=assert(io.open(dir..'/'..f)) local s=h:read('a') h:close() return s end
local load_=loadstring or load
assert(load_(read('trade_needs.lua')..'\n'..read('trade_screen.lua')))()
