-- What holds the fort back (0.100.393; the owner, 2026-12-22 16:32: "this sounds more like you playing the game than teaching
-- the harness to be smart about playing the game"). One quick look, as a player glances over the screens: who has nothing to
-- do, how many hold a pick and use it, how many tiles are marked, and how full each kind of workshop is. Reads only.
-- `p`: save, site.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={adults=0,idle=0,miners=0,mining=0,picks=0,spare_picks=0,marked=0,miners_at={},shops={}}
local DIG={Dig=true,CarveUpwardStaircase=true,CarveDownwardStaircase=true,CarveUpDownStaircase=true,CarveRamp=true,DigChannel=true}
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 if dfhack.units.isAdult(u) then
  out.adults=out.adults+1
  local j=u.job.current_job
  if not j and #u.social_activities==0 and #u.individual_drills==0 then out.idle=out.idle+1 end
  if u.status.labors.MINE then out.miners=out.miners+1
   if j and DIG[df.job_type[j.job_type]] then out.mining=out.mining+1
   elseif j then local k=df.job_type[j.job_type] out.miners_at[k]=(out.miners_at[k] or 0)+1 end end
 end
end
for _,i in ipairs(df.global.world.items.other.WEAPON) do
 local d=dfhack.items.getSubtypeDef(i:getType(),i:getSubtype()) local f=i.flags
 if d and d.skill_melee==df.job_skill.MINING and not (f.trader or f.removed or f.garbage_collect or f.forbid) then
  out.picks=out.picks+1
  if not dfhack.items.getHolderUnit(i) and not f.in_job then out.spare_picks=out.spare_picks+1 end end
end
for _,b in ipairs(df.global.world.map.map_blocks) do if b.flags.designated then
 for x=0,15 do for y=0,15 do if b.designation[x][y].dig~=df.tile_dig_designation.No then out.marked=out.marked+1 end end end end end
-- What work was called off for want of, since the last look: the game says so itself ("cancels Make door: Needs ...").
local KIND={{'boulder','stone','BOULDER'},{'iron bar','iron','BAR'},{'steel bar','steel','BAR'},{'coal','fuel','BAR'},{'charcoal','fuel','BAR'},{'hide','leather','SKIN_TANNED'},
 {'leather','leather','SKIN_TANNED'},{'cloth','cloth','CLOTH'},{'thread','thread','THREAD'},{'log','wood','WOOD'},{'wood','wood','WOOD'},{'empty box','chest','BOX'},{'bag','bag','BAG'},
 {'bucket','bucket','BUCKET'},{'barrel','barrel','BARREL'},{'empty food storage','barrel','BARREL'},{'cookable','cooking goods','ANY_COOKABLE'},{'fermentable','brewing plants','PLANT'}}
out.needs={} out.report=p.report or -1
local vec={}
for _,r in ipairs(df.global.world.status.reports) do if r.id>(p.report or -1) then
 if r.id>out.report then out.report=r.id end
 if p.report and df.announcement_type[r.type]=='CANCEL_JOB' then
  local need=r.text:match('Needs (.+)')
  if need then for _,k in ipairs(KIND) do if need:find(k[1],1,true) then out.needs[k[2]]=(out.needs[k[2]] or 0)+1 vec[k[2]]=k[3] break end end end
 end end end
-- And why: where the things of that kind are, as the stocks screen shows them.
out.why={}
local function coffer(i) local h=dfhack.items.getHolderBuilding(i) return h~=nil and h:getType()==df.building_type.Box end
-- 0.100.408: the game's list of cookables holds the barrels and bags too, so an empty larder read as hundreds.
-- What a cook can really use (0.100.411): fit to be cooked, and not forbidden on the kitchen's own page. (That page forbids every
-- plant that brews: 105 'raw' stacks held two that could go into a pot.)
local RAW={MEAT=true,FISH=true,EGG=true,CHEESE=true,PLANT=true,PLANT_GROWTH=true}
local no_cook={} do local k=df.global.plotinfo.kitchen for x=0,#k.item_types-1 do if k.exc_types[x].Cook then no_cook[k.item_types[x]..':'..k.mat_types[x]..':'..k.mat_indices[x]]=true end end end
local function raw_food(i)
 if not RAW[df.item_type[i:getType()]] or i.flags.rotten then return false end
 local m=dfhack.matinfo.decode(i)
 -- A plant that brews is kept from the pot by the game itself again and again, whatever the page is told (0.100.412).
 if i:getType()==df.item_type.PLANT and m and m.plant and m.plant.material_defs.type.drink>=0 then return false end
 return m~=nil and m.material.flags.EDIBLE_COOKED==true and not no_cook[i:getType()..':'..i:getMaterial()..':'..i:getMaterialIndex()]
end
for name,v in pairs(vec) do
 local w={all=0,free=0,marked_for_dump=0,forbidden=0,in_use=0,reserved=0} out.why[name]=w
 for _,i in ipairs(df.global.world.items.other[v]) do local f=i.flags if v~='ANY_COOKABLE' or raw_food(i) then
  local mi=(v=='BAR' or v=='BOULDER') and dfhack.matinfo.decode(i) or nil
  local mine=not f.trader and not f.removed and not f.garbage_collect and not f.spider_web   -- a web nobody has gathered is no thread in store
  if mine then local x,y,z=dfhack.items.getPosition(i) local tf=x and dfhack.maps.getTileFlags(x,y,z) if tf and tf.hidden then mine=false end end   -- 0.100.417: nor is what no dwarf has seen
  if v=='BAR' then local id=mi and mi:getToken() or '' mine=mine and ((name=='iron' and id=='INORGANIC:IRON') or (name=='steel' and id=='INORGANIC:STEEL') or (name=='fuel' and id:find('COAL')~=nil)) end
  if mine then w.all=w.all+1
   if f.dump then w.marked_for_dump=w.marked_for_dump+1 elseif f.forbid then w.forbidden=w.forbidden+1
   elseif f.in_job or f.in_building or f.construction then w.in_use=w.in_use+1
   elseif (v=='THREAD' or v=='CLOTH') and coffer(i) then w.kept_by_hospital=(w.kept_by_hospital or 0)+1   -- 0.100.424
   elseif v=='BOULDER' and i:getMaterial()==0 and df.global.plotinfo.economic_stone[i:getMaterialIndex()]==1 then w.reserved=w.reserved+1
   else w.free=w.free+1 end end
 end end
end
local function shop(name,w)
 local s=out.shops[name] or {built=0,busy=0,queued=0} out.shops[name]=s
 if w:getBuildStage()<w:getMaxBuildStage() then s.building=(s.building or 0)+1 return end
 s.built=s.built+1
 for _,j in ipairs(w.jobs) do if not j.flags.suspend then s.queued=s.queued+1 if dfhack.job.getWorker(j) then s.busy=s.busy+1 end end end
end
for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do shop(df.workshop_type[w:getSubtype()],w) end
for _,w in ipairs(df.global.world.buildings.other.FURNACE_ANY) do shop(df.furnace_type[w:getSubtype()],w) end
-- The table: how many meals there are, how many of them are worth calling good (over twenty each), and the best cook's skill.
out.meals,out.good_meals,out.best_cook=0,0,0
for _,i in ipairs(df.global.world.items.other.FOOD) do if not i.flags.trader then local n=math.max(1,i:getStackSize()) out.meals=out.meals+n if dfhack.items.getValue(i)/n>20 then out.good_meals=out.good_meals+n end end end
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do local k=dfhack.units.getEffectiveSkill(u,df.job_skill.COOK) if k>out.best_cook then out.best_cook=k end end
-- What the home country hears of the fort: its wealth, and what it has sent out.
pcall(function() local w=df.global.plotinfo.tasks.wealth out.wealth={made=w.total,exported=w.exported,imported=w.imported} out.dead=df.global.plotinfo.tasks.total_deaths end)
print('BOTTLENECK_RESULT:'..json.encode(out))
