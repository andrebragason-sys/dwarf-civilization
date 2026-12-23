-- The stall detector's eyes and hands (0.100.370; owner 2026-12-22 10:09: "implement the stall detector, give ollama the
-- tools it needs to deal with issues or how to work around them"). `p`: save, site, mode:
--   'scan' : everything that could be standing still: work orders, jobs nobody has taken or that are suspended, buildings
--            planned and not built. Only read; fortress_stalls.py watches which of them do not change.
--   'why'  : p.kind ('order','job','building'), p.id: what it needs, how much of that a worker can reach, the workshops that
--            could do it, who may work there, and what the game said when such a job was called off.
--   'look' : p.what ('stock','cancels','shops'), p.word: a question of the local model's own.
--   'act'  : p.act, p.id: one thing a player could do on the screen (see ACTS below).
-- What no dwarf has seen is never told: only the fort's own jobs, goods it owns and its own announcements are read.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={mode=p.mode}
-- 0.100.383: the game stands still while this runs. One look held it for 62 seconds, weighing every item of a kind by its full
-- description. Counting now stops at the time allowed and says so ("at least").
local T0,ALLOWED=os.clock(),p.allowed or 0.4
local function late() if os.clock()-T0>ALLOWED then out.counted_only_partly=true return true end return false end
local function done() print('STALLS_RESULT:'..json.encode(out)) end
local orders=df.global.world.manager_orders.all or df.global.world.manager_orders
local function jobs() local link=df.global.world.jobs.list.next return function() while link do local j=link.item link=link.next if j then return j end end end end
local function job_name(j) local ok,n=pcall(dfhack.job.getName,j) return ok and n or df.job_type[j.job_type] end
local function holder(j) return dfhack.job.getHolder(j) end
local HAUL={} for _,k in ipairs({'StoreItemInStockpile','StoreItemInBag','StoreItemInBarrel','StoreItemInBin','StoreItemInChest','StoreItemInCabinet','StoreWeapon','StoreArmor','StoreItemInVehicle','StoreItemInHospital','BringItemToDepot','DumpItem','Sleep','Eat','Drink','Rest','AttendParty','CleanSelf','PickupEquipment'}) do local v=df.job_type[k] if v then HAUL[v]=true end end
if p.mode=='scan' then
 local from={} out.orders={} out.jobs={} out.buildings={} out.idle=0
 for j in jobs() do
  if j.order_id~=-1 then from[j.order_id]=(from[j.order_id] or 0)+1 end
  if not HAUL[j.job_type] and #out.jobs<400 then
   local h=holder(j) local w=dfhack.job.getWorker(j)
   -- 0.100.444: a job behind another that is being worked at in the same shop waits its turn. Hallcages' council was asked about
   -- iron shields, steel and hematite again and again, one smith having ten pieces before them.
   local turn=false
   if h and not w and not j.flags.suspend then for _,o in ipairs(h.jobs) do if dfhack.job.getWorker(o) then turn=true break end end end
   if (h or j.flags.suspend) and not w and not turn then
    out.jobs[#out.jobs+1]={id=j.id,name=job_name(j),suspended=j.flags.suspend or nil,building=h and h.id or nil,order=j.order_id~=-1 and j.order_id or nil,z=j.pos.z,x=j.pos.x,y=j.pos.y}
   end
  end
 end
 for _,o in ipairs(orders) do
  local name=o.reaction_name~='' and o.reaction_name or df.job_type[o.job_type]
  out.orders[#out.orders+1]={id=o.id,name=name,left=o.amount_left,total=o.amount_total,active=o.status.active,every=o.frequency,jobs=from[o.id] or 0}
 end
 for _,b in ipairs(df.global.world.buildings.all) do
  if b:getBuildStage()<b:getMaxBuildStage() and b:getType()~=df.building_type.Civzone and #out.buildings<300 then
   out.buildings[#out.buildings+1]={id=b.id,type=df.building_type[b:getType()],x=b.centerx,y=b.centery,z=b.z,stage=b:getBuildStage(),jobs=#b.jobs,suspended=(#b.jobs>0 and b.jobs[0].flags.suspend) or nil}
  end
 end
 for _,u in ipairs(dfhack.units.getCitizens(true)) do if not u.job.current_job and dfhack.units.isAdult(u) then out.idle=out.idle+1 end end
 return done()
end
-- What the game said when jobs were called off, newest first.
local function cancels(word,most)
 local seen,list={},{} local r=df.global.world.status.reports
 for i=#r-1,math.max(0,#r-4000),-1 do
  if i%100==0 and late() then break end
  local t=dfhack.df2utf(r[i].text) local a=t:find(' cancels ',1,true)
  if a then
   local what=t:sub(a+9)
   if not word or word=='' or what:lower():find(word:lower(),1,true) then
    if not seen[what] then seen[what]={what=what,times=0} list[#list+1]=seen[what] end
    seen[what].times=seen[what].times+1
   end
  end
 end
 table.sort(list,function(a,b) return a.times>b.times end)
 local cut={} for i=1,math.min(most or 6,#list) do cut[i]=list[i] end return cut
end
local function free(i) local f=i.flags return not (f.forbid or f.dump or f.garbage_collect or f.trader or f.owned or f.construction or f.in_building or f.in_job or f.hostile or f.rotten) end
-- A place the fort's dwarves walk from: where most of them stand. The first citizen may be shut in or up a tree, and then
-- nothing at all looked reachable to the model (0.100.375).
local home local function start()
 if not home then local many,at,best={},{},0
  for _,u in ipairs(dfhack.units.getCitizens(true)) do local g=dfhack.maps.getWalkableGroup(u.pos)
   if g~=0 then many[g]=(many[g] or 0)+1 at[g]=at[g] or xyz2pos(u.pos.x,u.pos.y,u.pos.z) if many[g]>best then best=many[g] home=at[g] end end end end
 return home end
local function reach(i) local x,y,z=dfhack.items.getPosition(i) return x and start() and dfhack.maps.canWalkBetween(start(),xyz2pos(x,y,z)) end
local function stock(kind,word)
 -- 0.100.372: a kind the game does not know throws; that lost the model's whole answer three times.
 local ok,list=pcall(function() return df.global.world.items.other[kind] end) if not ok or not list then return nil end
 local n,r,tied=0,0,0
 local said={}   -- the words of a kind and material, asked for once
 for k,i in ipairs(list) do
  if k%50==0 and late() then break end
  local key=i:getType()..':'..i:getSubtype()..':'..i:getMaterial()..':'..i:getMaterialIndex()
  if word and word~='' and said[key]==nil then local mi=dfhack.matinfo.decode(i) said[key]=(dfhack.items.getReadableDescription(i)..' '..(mi and mi:toString() or '')):lower():find(word:lower(),1,true)~=nil end
  local ok=not word or word=='' or said[key]
  if ok and not i.flags.trader then n=n+1 if not free(i) then tied=tied+1 elseif reach(i) then r=r+1 end end
 end
 return {kind=kind,word=word,owned=n,free_and_reachable=r,in_use_or_forbidden=tied}
end
local function shop_rec(b)
 local waiting,suspended=0,0 for _,j in ipairs(b.jobs) do if j.flags.suspend then suspended=suspended+1 end if not dfhack.job.getWorker(j) then waiting=waiting+1 end end
 return {id=b.id,kind=dfhack.df2utf(dfhack.buildings.getName(b)),z=b.z,jobs=#b.jobs,waiting=waiting,suspended=suspended,only_these_workers=b.profile and #b.profile.permitted_workers or 0,
  built=b:getBuildStage()==b:getMaxBuildStage(),reachable=start() and dfhack.maps.canWalkBetween(start(),xyz2pos(b.centerx,b.centery,b.z)) or false}
end
local function shops(word)
 local list={}
 for _,k in ipairs({'WORKSHOP_ANY','FURNACE_ANY'}) do for _,b in ipairs(df.global.world.buildings.other[k]) do
  if (not word or word=='' or dfhack.buildings.getName(b):lower():find(word:lower(),1,true)) and #list<12 then list[#list+1]=shop_rec(b) end end end
 return list
end
-- What the job already holds, and whether a dwarf can fetch it: a block built into another wall never comes (0.100.374).
local function holds(j)
 local list={} for _,r in ipairs(j.items) do local i=r.item if i and #list<4 then
  list[#list+1]={name=dfhack.items.getReadableDescription(i),built_into_something=i.flags.construction or i.flags.in_building or nil,can_be_fetched=not i.flags.construction and reach(i) or false} end end
 return list
end
local function needs(items)
 local list={}
 for _,ji in ipairs(items) do
  local kind=df.item_type[ji.item_type] local r={kind=kind,quantity=ji.quantity}
  if ji.mat_type~=-1 then local m=dfhack.matinfo.decode(ji.mat_type,ji.mat_index) r.material=m and m:toString() end
  if ji.reaction_class and ji.reaction_class~='' then r.class=ji.reaction_class end
  if ji.has_material_reaction_product and ji.has_material_reaction_product~='' then r.must_yield=ji.has_material_reaction_product end
  if kind and kind~='NONE' then
   local list2=df.global.world.items.other[kind] local n=0
   local fits={}
   if list2 then for k,i in ipairs(list2) do if k%50==0 and late() then break end if free(i) then
    local key=i:getSubtype()..':'..i:getMaterial()..':'..i:getMaterialIndex()
    if fits[key]==nil then local ok,fit=pcall(function() return dfhack.job.isSuitableItem(ji,i:getType(),i:getSubtype()) and dfhack.job.isSuitableMaterial(ji,i:getMaterial(),i:getMaterialIndex(),i:getType()) end) fits[key]=ok and fit or false end
    if fits[key] and reach(i) then n=n+1 if n>=50 then break end end end end end
   r.fitting_and_reachable=n
  end
  list[#list+1]=r
 end
 return list
end
if p.mode=='why' then
 if p.kind=='order' then
  local o for _,x in ipairs(orders) do if x.id==p.id then o=x end end
  if not o then out.gone=true return done() end
  local name=o.reaction_name~='' and o.reaction_name or df.job_type[o.job_type]
  out.name=name out.left=o.amount_left out.total=o.amount_total out.active=o.status.active out.conditions=#o.item_conditions
  out.jobs={} for j in jobs() do if j.order_id==o.id and #out.jobs<4 then local h=holder(j) out.jobs[#out.jobs+1]={id=j.id,name=job_name(j),suspended=j.flags.suspend or nil,has_worker=dfhack.job.getWorker(j)~=nil,needs=needs(j.job_items.elements or j.job_items),shop=h and shop_rec(h) or nil} end end
  out.called_off=cancels(#out.jobs>0 and out.jobs[1].name or name:gsub('(%l)(%u)','%1 %2'),5)
 elseif p.kind=='job' then
  for j in jobs() do if j.id==p.id then local h=holder(j)
   out.name=job_name(j) out.suspended=j.flags.suspend or false out.has_worker=dfhack.job.getWorker(j)~=nil out.needs=needs(j.job_items.elements or j.job_items)
   out.holds=holds(j) out.shop=h and (h:getType()==df.building_type.Workshop or h:getType()==df.building_type.Furnace) and shop_rec(h) or nil
   out.place_reachable=start() and dfhack.maps.canWalkBetween(start(),xyz2pos(j.pos.x,j.pos.y,j.pos.z)) or false
   out.called_off=cancels(out.name,5) end end
  if not out.name then out.gone=true end
 else
  local b=df.building.find(p.id) if not b then out.gone=true return done() end
  out.name=df.building_type[b:getType()] out.z=b.z out.stage=b:getBuildStage() out.jobs={}
  for _,j in ipairs(b.jobs) do out.jobs[#out.jobs+1]={id=j.id,name=job_name(j),suspended=j.flags.suspend or nil,has_worker=dfhack.job.getWorker(j)~=nil,needs=needs(j.job_items.elements or j.job_items),holds=holds(j)} end
  local ok=false for dx=-1,1 do for dy=-1,1 do if start() and dfhack.maps.canWalkBetween(start(),xyz2pos(b.centerx+dx,b.centery+dy,b.z)) then ok=true end end end
  out.place_reachable=ok
 end
 return done()
end
if p.mode=='look' then
 if p.what=='cancels' then out.answer=cancels(p.word,8)
 elseif p.what=='shops' then out.answer=shops(p.word)
 elseif p.what=='stock' then
  local kind=(p.word or ''):upper():gsub('[^A-Z_]','')
  out.answer=stock(kind,p.also) or {error='no such kind of goods',kinds='WOOD BOULDER BAR BLOCKS THREAD CLOTH SKIN_TANNED SMALLGEM POWDER_MISC SEEDS PLANT DRINK FOOD BARREL BIN BUCKET BOX BED TABLE CHAIR DOOR COFFIN SLAB TOOL TRAPPARTS CORPSEPIECE GLOB'}
 else out.answer={error='unknown question'} end
 return done()
end
-- ACTS: each is one click of a player's.
if p.mode=='act' then
 local a,id=p.act,p.id
 if a=='unsuspend' or a=='cancel_job' then
  for j in jobs() do if j.id==id then out.name=job_name(j)
   if a=='unsuspend' then j.flags.suspend=false out.ok=true else out.ok=dfhack.job.removeJob(j) end break end end
 elseif a=='cancel_order' then
  for i=#orders-1,0,-1 do if orders[i].id==id then out.name=df.job_type[orders[i].job_type] local o=orders[i]
   for j in jobs() do if j.order_id==id then j.order_id=-1 end end
   orders:erase(i) o:delete() out.ok=true end end
 elseif a=='open_shop' then
  local b=df.building.find(id) if b and b.profile then b.profile.permitted_workers:resize(0) out.ok=true out.name=dfhack.buildings.getName(b) end
 elseif a=='remove_plan' then
  local b=df.building.find(id) if b and b:getBuildStage()<b:getMaxBuildStage() then out.name=df.building_type[b:getType()] out.ok=dfhack.buildings.deconstruct(b) end
 end
 if out.ok==nil then out.ok=false out.why='it is no longer there' end
 return done()
end
out.error='unknown mode' done()
