-- More production chains by standing manager orders (0.100.307; owner 2026-12-20 22:38: "continue on ... the remaining
-- production chains"). As a player does with the work-order screen, one order is kept for each product while its
-- ingredients lie in store and fewer than `keep` of the product do:
--   bone, horn and shell crafts at the craftsdwarf's (the butchers' bones were piling up: 183 at Brassvessels);
--   green glass vials and goblets at the glass furnace (glass so far made only windows), from bags of sand;
--   milled plants at the quern or millstone (flour, dye and sugar from the plants that mill).
-- `p`: save, site, act, keep.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local keep=p.keep or 10
local out={have={},queued={},orders={}}
local function usable(i)
 local f=i.flags
 return not (f.forbid or f.in_job or f.owned or f.trader or f.removed or f.dump or f.in_building or f.construction or f.rotten
  or f.garbage_collect)
end
local function token(i) local m=dfhack.matinfo.decode(i) return m and m:getToken() or '' end
local function count(list,test) local n=0 for _,i in ipairs(list) do if usable(i) and test(i) then n=n+1 end end return n end
local items=df.global.world.items.other
-- Orders already waiting, by what they make.
local function key_of(o)
 local jt=df.job_type[o.job_type] or '?'
 local mc={} for k,v in pairs(o.material_category) do if v==true then mc[#mc+1]=k end end
 return jt..':'..table.concat(mc,',')..':'..tostring(o.mat_type)
end
for _,o in ipairs(df.global.world.manager_orders.all) do
 if o.amount_left>0 then local k=key_of(o) out.orders[k]=(out.orders[k] or 0)+o.amount_left end
end
local function waiting(job,cat,mat_type)
 for k,n in pairs(out.orders) do
  if k:find('^'..job..':') and (not cat or k:find(cat,1,true)) and (not mat_type or k:find(':'..mat_type..'$')) then return true end
 end
 return false
end
local function queue(kind,spec)
 if not p.act then table.insert(out.queued,kind..' (look only)') return end
 if pcall(dfhack.run_command,'workorder',json.encode(spec)) then table.insert(out.queued,kind) end
end
-- Workshops there are.
local shops={}
for _,b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
 if b:getBuildStage()>=b:getMaxBuildStage() then shops[df.workshop_type[b:getSubtype()] or '?']=true end
end
for _,b in ipairs(df.global.world.buildings.other.FURNACE_ANY) do
 if b:getBuildStage()>=b:getMaxBuildStage() then shops[df.furnace_type[b:getSubtype()] or '?']=true end
end
-- 1. Bone, horn and shell crafts.
local crafts=0
for _,k in ipairs({'FIGURINE','AMULET','SCEPTER','CROWN','RING','EARRING','BRACELET','TOTEM'}) do
 if items[k] then crafts=crafts+count(items[k],function(i) local t=token(i) return t:find(':BONE$') or t:find(':HORN$') or t:find(':SHELL$') end) end
end
out.have.bone_crafts=crafts
for _,m in ipairs({'BONE','HORN','SHELL'}) do
 local n=count(items.CORPSEPIECE,function(i) return token(i):find(':'..m..'$')~=nil end)
 out.have[m:lower()]=n
 local cat=m:lower()
 if shops.Craftsdwarfs and n>=5 and crafts<keep*2 and not waiting('MakeCrafts',cat) then
  queue(cat..' crafts',{job='MakeCrafts',material_category={cat},amount_total=math.min(5,n//5)})
 end
end
-- 2. Green glass vials and goblets.
local sand=count(items.BOX,function(i)
 for _,c in ipairs(dfhack.items.getContainedItems(i)) do if df.item_type[c:getType()]=='POWDER_MISC' and token(c):find('SAND') then return true end end
 return false end)
out.have.sand_bags=sand
local glass=df.builtin_mats.GLASS_GREEN
local vials=count(items.FLASK,function(i) return i.mat_type==glass end)
local goblets=count(items.GOBLET,function(i) return i.mat_type==glass end)
out.have.glass_vials,out.have.glass_goblets=vials,goblets
if shops.GlassFurnace and sand>=4 then
 if vials<keep and not waiting('MakeFlask',nil,glass) then queue('glass vials',{job='MakeFlask',material='GLASS_GREEN',amount_total=2}) end
 if goblets<keep and not waiting('MakeGoblet',nil,glass) then queue('glass goblets',{job='MakeGoblet',material='GLASS_GREEN',amount_total=2}) end
end
-- 3. Milling.
local mill=count(items.PLANT,function(i) local m=dfhack.matinfo.decode(i) return m and m.plant and m.plant.flags.MILL end)
out.have.millable=mill
local empty_bags=count(items.BOX,function(i) return #dfhack.items.getContainedItems(i)==0 end)
out.have.empty_bags=empty_bags
if (shops.Quern or shops.Millstone) and mill>=5 and empty_bags>=3 and not waiting('MillPlants') then
 queue('milling',{job='MillPlants',amount_total=math.min(5,mill//5)})
end
print('CHAINS_RESULT:'..json.encode(out))
