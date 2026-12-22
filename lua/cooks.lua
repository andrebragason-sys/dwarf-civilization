-- Chosen cooks (0.100.404). A dwarf's longing for a good meal is stilled by one worth more than twenty, and Hallcages kept 664
-- meals worth three to nine: whoever stood near the kitchen cooked, and nobody ever learned the trade. As a player does on a
-- workshop's own page: only the best cook works the kitchens, so one dwarf grows into a master. `p`: save, site, act, want.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={kitchens=0,set=0,cooks={},meals=0,good=0,raw=0}
local cook_now={}
for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_KITCHEN) do for _,id in ipairs(w.profile.permitted_workers) do cook_now[id]=true end end
-- Nor one who has a post in a hall already (one dwarf, one calling).
local posted={} for _,o in ipairs(df.global.world.occupations.all) do if o.unit_id>=0 then posted[o.unit_id]=true end end
local list={}
local all=dfhack.units.getCitizens(true,true)
for _,u in ipairs(all) do
 -- 0.100.408: the kitchen's own cook keeps the place: learning needs years, and with the best chosen afresh each day, by a skill
 -- that tiredness lowers, two dwarves took turns and neither learned. Another takes over only when three levels better.
 local own=cook_now[u.id]
 if dfhack.units.isAdult(u) and not u.status.labors.MINE and (own or (u.military.squad_id==-1 and not posted[u.id])) then
  local plain=#(dfhack.units.getNoblePositions(u) or {})==0
  if plain or #all<=25 then list[#list+1]={u=u,s=dfhack.units.getNominalSkill(u,df.job_skill.COOK,false)*10+(plain and 25 or 0)+(own and 30 or 0),x=dfhack.units.getExperience(u,df.job_skill.COOK,true)} end   -- officers do no other work in a larger fort
 end
end
table.sort(list,function(a,b) if a.s~=b.s then return a.s>b.s end if a.x~=b.x then return a.x>b.x end return a.u.id<b.u.id end)
local keep={}
for n=1,math.min(p.want or 1,#list) do keep[#keep+1]=list[n].u.id out.cooks[n]=dfhack.df2utf(dfhack.units.getReadableName(list[n].u)) end
for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_KITCHEN) do
 out.kitchens=out.kitchens+1
 local v=w.profile.permitted_workers
 local same=#v==#keep for i,id in ipairs(keep) do if not same or v[i-1]~=id then same=false end end
  if p.act then for _,j in ipairs(w.jobs) do if j.job_type==df.job_type.PrepareMeal and not j.flags.do_now and not dfhack.job.getWorker(j) then j.flags.do_now=true out.now=(out.now or 0)+1 end end end
 if p.act and not same and #keep>0 then v:resize(0) for _,id in ipairs(keep) do v:insert('#',id) end out.set=out.set+1 end
end
for _,i in ipairs(df.global.world.items.other.FOOD) do if not i.flags.trader then local n=math.max(1,i:getStackSize()) out.meals=out.meals+n if dfhack.items.getValue(i)/n>20 then out.good=out.good+n end end end
-- Stacks a cook could use now: solid, sound, in reach of nobody else's work, and not cooked already.
-- (The game's list of cookables holds barrels, bags and cages too, for what might lie in them.)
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
for _,i in ipairs(df.global.world.items.other.ANY_COOKABLE) do
 local f=i.flags
 if raw_food(i) and not (f.trader or f.forbid or f.rotten or f.in_job or f.dump) then
  out.raw=out.raw+1
 end
end
print('COOKS_RESULT:'..json.encode(out))
