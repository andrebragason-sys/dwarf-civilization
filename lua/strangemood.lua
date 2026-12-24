-- Strange moods watched (0.100.148; Brassvessels, year 262: Ducim Delethavuz, armorer, was taken by a mood at the forge;
-- it failed, he went stark raving mad and died of thirst). A player opens the moody dwarf's sheet, reads what the mood
-- demands, and makes sure the fort has it: here each demand of the mood's job is counted against the items in the fort
-- (the game's own test, dfhack.job.isSuitableItem / isSuitableMaterial), forbidden ones are allowed again (p.act), and
-- what the fort lacks is reported. `p`: save, site, act.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local STRANGE={Fey=true,Secretive=true,Possessed=true,Macabre=true,Fell=true}
local out={moods={}}
local function usable(i)
 local f=i.flags
 return not (f.in_job or f.trader or f.dump or f.garbage_collect or f.construction or f.in_building or f.owned or f.rotten
             or f.removed or f.spider_web or f.hostile or f.on_fire)
end
-- 0.100.315: the game's suitability test refuses every cloth and thread for a mood's cloth demands (checked on Olin
-- Udaruzol's possessed mood: 0 of 187 silk cloths 'suitable'), so cloth and thread are matched by their material as the
-- demand names it (silk, yarn or plant), and their size.
local function cloth_ok(ji,i,it)
 if it~=ji.item_type or (it~=df.item_type.CLOTH and it~=df.item_type.THREAD) then return false end
 if (ji.min_dimension or -1)>0 and (i.dimension or 0)<ji.min_dimension then return false end
 local m=dfhack.matinfo.decode(i)
 if not m or not m.material then return false end
 local fl=m.material.flags
 if ji.flags2.silk then return fl.SILK==true end
 if ji.flags2.yarn then return fl.YARN==true or (m:getToken() or ''):find(':HAIR$')~=nil end
 if ji.flags2.plant then return m.plant~=nil and not fl.SILK end
 return true
end
local function words(ji)
 local t=ji.item_type>=0 and df.item_type[ji.item_type] or 'any item'
 local mat=''
 if ji.mat_type>=0 then local m=dfhack.matinfo.decode(ji.mat_type,ji.mat_index) mat=m and (m:toString()..' ') or '' end
 local kinds={}
 for _,k in ipairs({'bone','shell','horn','pearl','tooth','ivory','silk','leather','yarn','metal','glass','gem','plant','wood','stone','any_cloth'}) do
  local ok,v=pcall(function() return ji.flags2[k] end)
  if ok and v then kinds[#kinds+1]=k end
  ok,v=pcall(function() return ji.flags1[k] end)
  if ok and v then kinds[#kinds+1]=k end
  ok,v=pcall(function() return ji.flags3[k] end)
  if ok and v then kinds[#kinds+1]=k end
 end
 return (mat..t..(#kinds>0 and (' ('..table.concat(kinds,', ')..')') or '')):lower()
end
-- 0.100.438: what lies where the moody dwarf cannot walk is not at hand (`away`), and says so.
local function at_hand(u,i) local x,y,z=dfhack.items.getPosition(i) return x~=nil and dfhack.maps.canWalkBetween(u.pos,xyz2pos(x,y,z)) end
for _,u in ipairs(dfhack.units.getCitizens(true)) do
 local m=u.mood>=0 and df.mood_type[u.mood]
 if m and STRANGE[m] then
  local j=u.job.current_job
  local rec={id=u.id,name=dfhack.units.getReadableName(u),mood=m,skill=df.job_skill[u.job.mood_skill],
             thirst=u.counters2.thirst_timer,hunger=u.counters2.hunger_timer,demands={},
             job=j and df.job_type[j.job_type],workshop=false}
  if j then
   local holder=dfhack.job.getHolder(j)
   rec.workshop=holder and df.building_type[holder:getType()] or false
   local held={}
   for _,ref in ipairs(j.items) do held[ref.job_item_idx]=(held[ref.job_item_idx] or 0)+1 end
   for idx,ji in ipairs(j.job_items.elements) do
    local d={what=words(ji),need=ji.quantity,held=held[idx] or 0,free=0,forbidden=0,freed=0}
    d._ji=ji   -- Kept for the trade screen while the job lasts (0.100.164).
    if d.held<ji.quantity then
     local list=ji.item_type>=0 and df.global.world.items.other[df.items_other_id[df.item_type[ji.item_type]] or 'IN_PLAY']
                or df.global.world.items.other.IN_PLAY
     local raw=RAWPART.wanted(ji)     -- 0.100.485: two dwarves went mad waiting for a bone while corpses and meals counted as bones at hand
     local looked=0
     for _,i in ipairs(list or {}) do
      looked=looked+1
      if looked>150000 then break end
      local it=i:getType()
      if usable(i) and (not raw or RAWPART.is(i,raw)) and (raw or (dfhack.job.isSuitableItem(ji,it,i:getSubtype())
        and dfhack.job.isSuitableMaterial(ji,i:getMaterial(),i:getMaterialIndex(),it)) or cloth_ok(ji,i,it)) then
       if not at_hand(u,i) then d.away=(d.away or 0)+1
       elseif i.flags.forbid then
        d.forbidden=d.forbidden+1
        if p.act and d.freed<ji.quantity then i.flags.forbid=false;d.freed=d.freed+1 end
       else d.free=d.free+1 end
       if d.free+d.forbidden>=ji.quantity+5 then break end
      end
     end
    end
    rec.demands[#rec.demands+1]=d
    -- 0.100.229: while a mood still waits for cloth (or thread), the fort makes nothing of it: Fikod Avedasmel's fey mood
    -- wanted two silk or yarn cloths, and the clothiers used some 70 pieces while it gathered; it ended raving.
    if d.held<ji.quantity and (ji.item_type==df.item_type.CLOTH or ji.item_type==df.item_type.THREAD) then
     out.mood_cloth=true
    end
   end
  end
  out.moods[#out.moods+1]=rec
  -- 0.100.438: no jeweller cuts a rough gem while a mood waits for one: fifteen were cut at Hallcages while Bim Eshtanaran waited
  -- for his third; he went mad, set on a child, and the child killed him.
  for _,d in ipairs(rec.demands) do if d.what:find('rough') and d.held<d.need then out.mood_gems=true end end
 end
end
-- 0.100.163: a workshop for a mood that has claimed none. A moody dwarf claims only a workshop of its craft that is not in
-- use, and the harness keeps every workshop's queue full: Thûkut Aludfikod's fey mood (glassmaker) found both glass
-- furnaces busy, never began, and ended in melancholy and death by thirst. One workshop of the craft is cleared of its
-- waiting jobs and kept free (claude_mood_reserved, read by direct_jobs.lua) until no mood waits.
local WS=df.workshop_type
local CRAFT={CARPENTRY={'w',WS.Carpenters},WOODCRAFT={'w',WS.Craftsdwarfs},STONECRAFT={'w',WS.Craftsdwarfs},
 BONECARVE={'w',WS.Craftsdwarfs},MASONRY={'w',WS.Masons},FORGE_WEAPON={'w',WS.MetalsmithsForge},
 FORGE_ARMOR={'w',WS.MetalsmithsForge},METALCRAFT={'w',WS.MetalsmithsForge},CUTGEM={'w',WS.Jewelers},
 ENCRUSTGEM={'w',WS.Jewelers},WEAVING={'w',WS.Loom},CLOTHESMAKING={'w',WS.Clothiers},LEATHERWORK={'w',WS.Leatherworks},
 BOWYER={'w',WS.Bowyers},MECHANICS={'w',WS.Mechanics},TANNER={'w',WS.Tanners},GLASSMAKER={'f',df.furnace_type.GlassFurnace}}
local reserved={}
out.reserved={}
for _,m in ipairs(out.moods) do
 if not m.job then
  local c=CRAFT[m.skill] or {'w',WS.Craftsdwarfs}
  local list=c[1]=='f' and df.global.world.buildings.other.FURNACE_ANY or df.global.world.buildings.other.WORKSHOP_ANY
  local free,best
  for _,b in ipairs(list) do
   if b.type==c[2] and b:getBuildStage()==b:getMaxBuildStage() then
    if #b.jobs==0 then free=b end
    if not best or #b.jobs<#best.jobs then best=b end
   end
  end
  local pick=free or best
  if pick then
   reserved[pick.id]=true
   local cleared=0
   if p.act and not free then
    for i=#pick.jobs-1,0,-1 do
     local j=pick.jobs[i]
     if j and not dfhack.job.getWorker(j) then if dfhack.job.removeJob(j) then cleared=cleared+1 end end
    end
   end
   out.reserved[#out.reserved+1]={id=pick.id,kind=c[1]=='f' and df.furnace_type[c[2]] or df.workshop_type[c[2]],cleared=cleared,
                                  for_unit=m.id,x=pick.centerx,y=pick.centery,z=pick.z}
  else
   out.reserved[#out.reserved+1]={none=true,kind=c[1]=='f' and df.furnace_type[c[2]] or df.workshop_type[c[2]],for_unit=m.id}
  end
 end
end
if p.act then _G.claude_mood_reserved=reserved end
if out.mood_gems and p.act then
 for _,w in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do for i=#w.jobs-1,0,-1 do local j=w.jobs[i]
  if j.job_type==df.job_type.CutGems and dfhack.job.removeJob(j) then out.cutting_stopped=(out.cutting_stopped or 0)+1 end end end
end
if p.act then _G.claude_mood_cloth=out.mood_cloth and df.global.cur_year_tick or nil end  -- 0.100.229, read by direct_jobs.lua
-- 0.100.164: the demands no item in the fort can meet, for the trade screen to buy first.
local needs={}
for _,m in ipairs(out.moods) do for _,d in ipairs(m.demands) do
 if d._ji and d.held<d.need and d.free+d.freed==0 then needs[#needs+1]=d._ji end
 d._ji=nil
end end
if p.act then _G.claude_mood_needs=needs end
out.needs_for_trade=#needs

-- 0.100.150: a mood that demands a rough gem the fort does not have: the nearest gem clusters the miners have already
-- uncovered (a gem tile always gives its stone), beside ground the moody dwarf can walk to and dry, are marked for
-- digging, three at most. Fair play: only tiles shown on the map are looked at.
local function need_rough()
 for _,m in ipairs(out.moods) do
  for _,d in ipairs(m.demands) do
   if d.what:find('rough') and d.held<d.need and d.free+d.freed==0 then return m end
  end
 end
end
local m=need_rough()
if m then
 local u=df.unit.find(m.id)
 local grp=u and dfhack.maps.getWalkableGroup(u.pos)
 local cands={}
 for _,b in ipairs(df.global.world.map.map_blocks) do
  -- Near the dwarf only (eight levels, 48 tiles): the whole map is too much for one look.
  if u and math.abs(b.map_pos.z-u.pos.z)<=8 and math.abs(b.map_pos.x+8-u.pos.x)<=48 and math.abs(b.map_pos.y+8-u.pos.y)<=48 then
  for _,ev in ipairs(b.block_events) do
   if df.block_square_event_mineralst:is_instance(ev) then
    local inorg=df.inorganic_raw.find(ev.inorganic_mat)
    if inorg and inorg.material.flags.IS_GEM then
     local bits=ev.tile_bitmask.bits
     for y=0,15 do local row=bits[y] if row~=0 then for x=0,15 do
      if ((row>>x)&1)==1 then
       local px,py,pz=b.map_pos.x+x,b.map_pos.y+y,b.map_pos.z
       local f=dfhack.maps.getTileFlags(px,py,pz)
       local a=df.tiletype.attrs[dfhack.maps.getTileType(px,py,pz)]
       if f and not f.hidden and f.dig==df.tile_dig_designation.No and df.tiletype_shape[a.shape]=='WALL'
         and df.tiletype_material[a.material]=='MINERAL' then
        local reach,wet=false,false
        for ox=-1,1 do for oy=-1,1 do
         local g=dfhack.maps.getTileFlags(px+ox,py+oy,pz)
         if g and g.flow_size>0 then wet=true end
         if g and grp and grp>0 and dfhack.maps.getWalkableGroup(xyz2pos(px+ox,py+oy,pz))==grp then reach=true end
        end end
        if reach and not wet then
         local dist=math.abs(px-u.pos.x)+math.abs(py-u.pos.y)+3*math.abs(pz-u.pos.z)
         cands[#cands+1]={px,py,pz,dist,inorg.id}
        end
       end
      end
     end end end
    end
   end
  end
  end
 end
 table.sort(cands,function(a,b) return a[4]<b[4] end)
 out.gems_marked={}
 for i=1,math.min(3,#cands) do
  local c=cands[i]
  if p.act then
   local f=dfhack.maps.getTileFlags(c[1],c[2],c[3])
   f.dig=df.tile_dig_designation.Default;dfhack.maps.getTileBlock(c[1],c[2],c[3]).flags.designated=true
  end
  out.gems_marked[#out.gems_marked+1]={x=c[1],y=c[2],z=c[3],gem=c[5]:lower()}
 end
end
-- 0.100.190: a mood that demands plant cloth or thread the fort lacks (Brassvessels, Logem Oddomum, a weaver, year 268:
-- no plant thread, no thread plants, no seeds). Thread plants growing where the dwarves can see and walk (rope reed
-- and pig tail) are marked for gathering, twenty at most; the farmers' workshop makes thread of them and the loom weaves
-- it (direct_jobs process_thread and weave_plant, asked for by fortress_strangemood.wants while the mood lasts).
local function need_plant()
 for _,m in ipairs(out.moods) do
  for _,d in ipairs(m.demands) do
   if (d.what:find('cloth') or d.what:find('thread')) and d.what:find('plant') and d.held<d.need and d.free+d.freed==0 then return m end
  end
 end
end
-- 0.100.194: a gathering mark as the game's own screen makes it (DFHack quickfort does the same): the plant marked,
-- the tile given priority 4 in its block's designation_priority event, and the block flagged. markPlant alone left
-- priority 0 (20 thread plants and 11 forage shrubs waited for hours with no gatherer).
local function mark_gather(pl)
 dfhack.designations.markPlant(pl)
 local b=dfhack.maps.getTileBlock(pl.pos)
 local ev
 for _,e in ipairs(b.block_events) do if e:getType()==df.block_square_event_type.designation_priority then ev=e end end
 if not ev then b.block_events:insert('#',{new=df.block_square_event_designation_priorityst});ev=b.block_events[#b.block_events-1] end
 if ev.priority[pl.pos.x%16][pl.pos.y%16]<=0 then ev.priority[pl.pos.x%16][pl.pos.y%16]=4000 end
 b.flags.designated=true
end
-- 0.100.194: a dead (picked or withered) shrub cannot be gathered; every one of the 31 marks waiting at Brassvessels
-- stood on a dead shrub, so no dwarf ever came. Dead shrubs are never marked, and old marks on them are taken off.
local function dead_shrub(pl)
 if pl.damage_flags.dead then return true end
 local tt=dfhack.maps.getTileType(pl.pos)
 return tt and df.tiletype.attrs[tt].special==df.tiletype_special.DEAD
end
local function plant_of(it) local mi=dfhack.matinfo.decode(it) return mi and mi.plant end
out.thread_plants=0;out.plant_thread=0
for _,it in ipairs(df.global.world.items.other.PLANT) do
 local pl=plant_of(it) if pl and pl.flags.THREAD and not it.flags.forbid and not it.flags.rotten then out.thread_plants=out.thread_plants+it:getStackSize() end end
for _,it in ipairs(df.global.world.items.other.THREAD) do
 local h=dfhack.items.getHolderBuilding(it)   -- 0.100.424: not the hospital's own
 local pl=plant_of(it) if pl and not it.flags.forbid and not it.flags.in_job and not (h and h:getType()==df.building_type.Box) then out.plant_thread=out.plant_thread+1 end end
local pm=need_plant()
-- 0.100.192 (owner, 2026-12-17: "keep 10 plant and silk cloth on hand"): thread plants are gathered too while the plant
-- cloth reserve is short (p.keep_plant), walked to from where an ordinary dwarf stands, before any mood asks.
local keeper
if not pm and p.keep_plant then
 for _,c in ipairs(dfhack.units.getCitizens(true)) do if c.military.squad_id<0 then keeper=c break end end
end
-- 0.100.193: plants marked for gathering before (here or by forage) whose map block was never flagged were never
-- gathered (20 thread plants waited two hours; no gather job was ever made): those blocks are flagged now.
if p.act then
 for _,pl in ipairs(df.global.world.plants.all) do
  if dfhack.designations.isPlantMarked(pl) and not dead_shrub(pl) then
   local b=dfhack.maps.getTileBlock(pl.pos)
   if b and not b.flags.designated then out.blocks_flagged=(out.blocks_flagged or 0)+1 end
   mark_gather(pl)  -- 0.100.194: and its priority
  end
 end
end
if pm or keeper then
 local u=keeper or df.unit.find(pm.id)
 local grp=u and dfhack.maps.getWalkableGroup(u.pos)
 local cands,marked={},0
 for _,pl in ipairs(df.global.world.plants.all) do
  if pl.type==df.plant_type.DRY_PLANT or pl.type==df.plant_type.WET_PLANT then
   local raw=df.plant_raw.find(pl.material)
   local f=dfhack.maps.getTileFlags(pl.pos)
   if raw and raw.flags.THREAD and f and not f.hidden then
    if dead_shrub(pl) then
     if dfhack.designations.isPlantMarked(pl) and p.act then dfhack.designations.unmarkPlant(pl);out.unmarked_dead=(out.unmarked_dead or 0)+1 end
    elseif dfhack.designations.isPlantMarked(pl) then marked=marked+1
    elseif grp and grp>0 and dfhack.maps.getWalkableGroup(pl.pos)==grp and dfhack.designations.canMarkPlant(pl) then
     cands[#cands+1]={pl=pl,d=math.abs(pl.pos.x-u.pos.x)+math.abs(pl.pos.y-u.pos.y)+3*math.abs(pl.pos.z-u.pos.z),id=raw.id}
    end
   end
  end
 end
 table.sort(cands,function(a,b) return a.d<b.d end)
 out.thread_marked={}
 for i=1,math.min(math.max(0,20-marked),#cands) do
  if p.act then mark_gather(cands[i].pl) end
  out.thread_marked[cands[i].id]=(out.thread_marked[cands[i].id] or 0)+1
 end
 out.thread_already=marked
end
print('MOOD_RESULT:'..json.encode(out))
