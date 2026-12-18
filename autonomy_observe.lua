-- v50 items have no isBag(): a box of cloth or leather is a bag.
local function claude_is_bag(x) local ok,r=pcall(function() return x:isBag() end) if ok then return r end local mi=dfhack.matinfo.decode(x) local m=mi and mi.material return not (m and (m.flags.WOOD or m.flags.IS_STONE or m.flags.IS_METAL or m.flags.IS_GLASS)) end
-- Fixed read-only diagnostics. Model text is never evaluated here.
local function snapshot()
    local s = {loaded=dfhack.isMapLoaded(), fort=dfhack.world.isFortressMode()}
    if not s.loaded or not s.fort then return s end
    s.save=df.global.world.cur_savegame.save_dir
    s.site=df.global.plotinfo.site_id
    s.year=df.global.cur_year
    s.tick=df.global.cur_year_tick
    s.versions={df=dfhack.getDFVersion(),dfhack=dfhack.getDFHackVersion()}
    s.world_identity={world=dfhack.df2utf(dfhack.translation.translateName(df.global.world.world_data.name)),
                      civ=df.global.plotinfo.civ_id,site=df.global.plotinfo.site_id}
    s.paused=df.global.pause_state
    s.citizens=#dfhack.units.getCitizens(true,true)
    -- Everyone who lives in the hold, residents too (0.100.95): the game's list showed 92 where the
    -- harness counted 38 citizens, and beds, food and drink were sized for 38.
    s.dwellers=#dfhack.units.getCitizens(false,true)
    s.manager_count=#dfhack.units.getUnitsByNobleRole('MANAGER')
    s.administrator_roles={MANAGER={},BOOKKEEPER={}}
    for role,ids in pairs(s.administrator_roles) do
        for _,u in ipairs(dfhack.units.getUnitsByNobleRole(role)) do table.insert(ids,u.id) end
    end
    -- Every citizen holding a post, for their office (0.100.85).
    s.officers={}
    for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
        for _,np in ipairs(dfhack.units.getNoblePositions(u) or {}) do
            local P=np.position   -- 0.100.230: what the post asks of its rooms (the nobles screen)
            table.insert(s.officers,{id=u.id,code=P.code,office=P.required_office,bedroom=P.required_bedroom,
                dining=P.required_dining,tomb=P.required_tomb,boxes=P.required_boxes,cabinets=P.required_cabinets,
                racks=P.required_racks,stands=P.required_stands})
        end
    end
    -- Ownership only: an existing office is not proof of room value or job execution.
    s.owned_offices={}
    s.military_squads={}
    local living={};for _,u in ipairs(dfhack.units.getCitizens(true,true)) do living[u.id]=u end
    for _,squad in ipairs(df.global.world.squads.all) do
        if squad.entity_id==df.global.plotinfo.group_id then
            local members=0;local leader=false
            for i,pos in ipairs(squad.positions) do if pos.occupant~=-1 then
                local hf=df.historical_figure.find(pos.occupant);local u=hf and living[hf.unit_id]
                if u and u.military.squad_id==squad.id and u.military.squad_position==i then members=members+1;if i==0 then leader=true end end
            end end
            local assigned=false
            for _,room in ipairs(squad.rooms) do if room.mode.train then assigned=true end end
            table.insert(s.military_squads,{id=squad.id,members=members,leader_present=leader,training_room_assigned=assigned})
        end
    end
    for _,b in ipairs(df.global.world.buildings.all) do
        if b:getType()==df.building_type.Civzone and b:getSubtype()==df.civzone_type.Office then
            local owner=dfhack.buildings.getOwner(b)
            if owner then table.insert(s.owned_offices,{unit_id=owner.id,zone_id=b.id}) end
        end
    end
    s.focus=dfhack.gui.getCurFocus()
    local labor=require('plugins.autolabor')
    s.labor_automation={enabled=labor.isEnabled(),mode=labor.autolabor_getMode()}
    s.people={}; s.reports={}; s.work_details={}
    for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
        local soul=u.status.current_soul
        table.insert(s.people,{id=u.id,name=dfhack.df2utf(dfhack.translation.translateName(u.name)),
            profession=dfhack.units.getProfessionName(u,true),mood=df.mood_type[u.mood],
            stress=soul and soul.personality.stress or nil})
    end
    for _,r in ipairs(df.global.world.status.reports) do
        table.insert(s.reports,{id=r.id,year=r.year,tick=r.time,text=dfhack.df2utf(r.text)})
    end
    for i,d in ipairs(df.global.plotinfo.labor_info.work_details) do
        table.insert(s.work_details,{index=i,name=dfhack.df2utf(d.name),mode=d.flags.mode})
    end
    s.inventory={}; s.installed={}; s.workshops={}; s.orders={}; s.professions={}
    s.supplies={}; s.supply_caveat='Counts of non-forbidden stock, including containers; not verified edible or reachable. Raw plants/fish require appropriate processing.'
    for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
        local p=dfhack.units.getProfessionName(u,true)
        s.professions[p]=(s.professions[p] or 0)+1
    end
    local wanted={WOOD=true,BED=true,BOX=true,CABINET=true,TABLE=true,CHAIR=true,DOOR=true}
    for _,it in ipairs(df.global.world.items.all) do
        local t=df.item_type[it:getType()]
        if t=='DRINK' or t=='FOOD' or t=='MEAT' or t=='FISH' or t=='FISH_RAW' or t=='PLANT' or t=='PLANT_GROWTH' or t=='SEEDS' then
            local f=it.flags
            if not (f.forbid or f.dump or f.garbage_collect or f.removed or f.trader or f.hostile or f.on_fire or f.rotten) then
                s.supplies[t]=(s.supplies[t] or 0)+it:getStackSize()
            end
        end
        if wanted[t] then
            local f=it.flags
            if not (f.in_job or f.in_building or f.forbid or f.dump or f.garbage_collect
                or f.removed or f.trader or f.owned or f.hostile or f.on_fire or f.artifact) then
                -- BOX includes bags: only furniture boxes count as bedroom chests.
                if t ~= 'BOX' or not claude_is_bag(it) then
                    s.inventory[t]=(s.inventory[t] or 0)+1
                end
            end
        end
    end
    for _,b in ipairs(df.global.world.buildings.all) do
        if b:getBuildStage() == b:getMaxBuildStage() then
            local t=df.building_type[b:getType()]
            s.installed[t]=(s.installed[t] or 0)+1
            if t == 'Workshop' then
                local w=df.workshop_type[b:getSubtype()]
                s.workshops[w]=(s.workshops[w] or 0)+1
            end
        end
    end
    for _,o in ipairs(df.global.world.manager_orders.all) do
        table.insert(s.orders,{id=o.id,job=df.job_type[o.job_type],left=o.amount_left,total=o.amount_total})
    end
    return s
end
