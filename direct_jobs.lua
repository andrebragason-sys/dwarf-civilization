-- Jobs placed straight into a workshop's queue, the way "Add task" does in the
-- game, so survival work never waits for work orders and a manager.
-- `p`: save, site, want = {name = count, ...}. Returns what exists and what was added.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local W=df.workshop_type
local RECIPES={
 table={ws=W.Carpenters,job='ConstructTable',item='WOOD',category='wood'},
 bed={ws=W.Carpenters,job='ConstructBed',item='WOOD',category='wood'},
 chair={ws=W.Carpenters,job='ConstructThrone',item='WOOD',category='wood'},
 door={ws=W.Carpenters,job='ConstructDoor',item='WOOD',category='wood'},
 bucket={ws=W.Carpenters,job='MakeBucket',item='WOOD',category='wood'},
 barrel={ws=W.Carpenters,job='MakeBarrel',item='WOOD',category='wood'},
 wood_block={ws=W.Carpenters,job='ConstructBlocks',item='WOOD',category='wood'},
 mechanism={ws=W.Mechanics,job='ConstructMechanisms',item='BOULDER',hard=true},
 rope={ws=W.Clothiers,job='MakeChain',item='CLOTH',category='cloth'},
 brew_plants={ws=W.Still,reaction='BREW_DRINK_FROM_PLANT'},
 brew_growths={ws=W.Still,reaction='BREW_DRINK_FROM_PLANT_GROWTH'},
}
local function same(job,r)
 if r.reaction then return job.job_type==df.job_type.CustomReaction and job.reaction_name==r.reaction end
 return job.job_type==df.job_type[r.job]
end
local function workshop(kind)
 local best
 for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
  if w:getSubtype()==kind and w:getBuildStage()==w:getMaxBuildStage() then
   if not best or #w.jobs<#best.jobs then best=w end
  end
 end
 return best
end
local function reaction_named(name)
 for i,r in ipairs(df.global.world.raws.reactions.reactions) do if r.code==name then return r,i end end
end
local function job_items_from_reaction(job,reaction,index)
 for ri,rg in ipairs(reaction.reagents) do
  if df.reaction_reagent_itemst:is_instance(rg) then
   local ji=df.job_item:new()
   for _,f in ipairs({'item_type','item_subtype','mat_type','mat_index','quantity','metal_ore','min_dimension','has_tool_use'}) do
    ji[f]=rg[f]
   end
   ji.flags1:assign(rg.flags1);ji.flags2:assign(rg.flags2);ji.flags3:assign(rg.flags3)
   ji.has_material_reaction_product=rg.has_material_reaction_product
   ji.reaction_class=rg.reaction_class
   ji.reagent_index=ri;ji.reaction_id=index
   job.job_items.elements:insert('#',ji)
  end
 end
end
local out={jobs={},added={},missing={}}
for name,r in pairs(RECIPES) do
 local n=0
 for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
  if w:getSubtype()==r.ws then for _,j in ipairs(w.jobs) do if same(j,r) then n=n+1 end end end
 end
 out.jobs[name]=n
end
for name,count in pairs(p.want or {}) do
 local r=RECIPES[name]
 if not r then error('Unknown direct job '..tostring(name)) end
 local ws=workshop(r.ws)
 if not ws then table.insert(out.missing,name)
 else
  local add=math.max(0,math.min(5,count)-out.jobs[name])
  for _=1,add do
   local job=df.job:new()
   job.mat_type=-1;job.mat_index=-1
   job.pos:assign({x=ws.centerx,y=ws.centery,z=ws.z})
   if r.reaction then
    local reaction,index=reaction_named(r.reaction)
    if not reaction then job:delete();table.insert(out.missing,name);break end
    job.job_type=df.job_type.CustomReaction;job.reaction_name=r.reaction
    job_items_from_reaction(job,reaction,index)
   else
    job.job_type=df.job_type[r.job]
    if r.category then job.material_category[r.category]=true end
    local ji=df.job_item:new()
    ji.item_type=df.item_type[r.item];ji.item_subtype=-1;ji.mat_type=-1;ji.mat_index=-1;ji.quantity=1
    ji.vector_id=df.job_item_vector_id[r.item]
    if r.hard then ji.flags3.hard=true end
    job.job_items.elements:insert('#',ji)
   end
   dfhack.job.linkIntoWorld(job,true)
   dfhack.job.assignToWorkshop(job,ws)
   out.jobs[name]=out.jobs[name]+1
   out.added[name]=(out.added[name] or 0)+1
  end
 end
end
print('DIRECT_RESULT:'..json.encode(out))
