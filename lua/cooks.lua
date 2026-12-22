-- Chosen cooks (0.100.404). A dwarf's longing for a good meal is stilled by one worth more than twenty, and Hallcages kept 664
-- meals worth three to nine: whoever stood near the kitchen cooked, and nobody ever learned the trade. As a player does on a
-- workshop's own page: only the best cook works the kitchens, so one dwarf grows into a master. `p`: save, site, act, want.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={kitchens=0,set=0,cooks={},meals=0,good=0}
local list={}
for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
 if dfhack.units.isAdult(u) and not u.status.labors.MINE and u.military.squad_id==-1 then
  local plain=#(dfhack.units.getNoblePositions(u) or {})==0
  list[#list+1]={u=u,s=dfhack.units.getEffectiveSkill(u,df.job_skill.COOK)*10+(plain and 5 or 0),x=dfhack.units.getExperience(u,df.job_skill.COOK,true)}
 end
end
table.sort(list,function(a,b) if a.s~=b.s then return a.s>b.s end if a.x~=b.x then return a.x>b.x end return a.u.id<b.u.id end)
local keep={}
for n=1,math.min(p.want or 1,#list) do keep[#keep+1]=list[n].u.id out.cooks[n]=dfhack.df2utf(dfhack.units.getReadableName(list[n].u)) end
for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_KITCHEN) do
 out.kitchens=out.kitchens+1
 local v=w.profile.permitted_workers
 local same=#v==#keep for i,id in ipairs(keep) do if not same or v[i-1]~=id then same=false end end
 if p.act and not same and #keep>0 then v:resize(0) for _,id in ipairs(keep) do v:insert('#',id) end out.set=out.set+1 end
end
for _,i in ipairs(df.global.world.items.other.FOOD) do if not i.flags.trader then local n=math.max(1,i:getStackSize()) out.meals=out.meals+n if dfhack.items.getValue(i)/n>20 then out.good=out.good+n end end end
print('COOKS_RESULT:'..json.encode(out))
