-- Fixed iron profile for previously empty local militia positions.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode()
 or df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Fortress changed') end
local json=require('json')
local function emit(o)print('UNIFORM_RESULT:'..json.encode(o))end
local definitions={
 {'body','ARMOR','ITEM_ARMOR_BREASTPLATE','armor'}, {'head','HELM','ITEM_HELM_HELM','helm'},
 {'pants','PANTS','ITEM_PANTS_GREAVES','pants'}, {'gloves','GLOVES','ITEM_GLOVES_GAUNTLETS','gloves'},
 {'shoes','SHOES','ITEM_SHOES_BOOTS','shoes'}, {'shield','SHIELD','ITEM_SHIELD_SHIELD','shield'},
 {'weapon','WEAPON','ITEM_WEAPON_AXE_BATTLE','weapon'}}
local iron=dfhack.matinfo.find('INORGANIC:IRON')
local resolved={}
for _,d in ipairs(definitions) do
 local subtype
 for _,raw in ipairs(df['itemdef_'..d[2]:lower()..'st'].get_vector()) do if raw.id==d[3] then subtype=raw.subtype;break end end
 if subtype~=nil and df.uniform_category[d[1]]~=nil then
  table.insert(resolved,{category=df.uniform_category[d[1]],kind=df.item_type[d[2]],subtype=subtype,update=d[4]})
 end
end
local function matches(spec,d)
 return spec.item==-1 and spec.item_type==d.kind and spec.item_subtype==d.subtype
  and spec.mattype==iron.type and spec.matindex==iron.index and spec.material_class==-1
  and spec.color==-1 and spec.indiv_choice.whole==0
end
local function observe()
 local out={supported=iron~=nil and #resolved==7,positions={}}
 local locals={};for _,u in ipairs(dfhack.units.getCitizens(true,true)) do locals[u.id]=u end
 local signature={}
 for _,s in ipairs(df.global.world.squads.all) do if s.entity_id==df.global.plotinfo.group_id then
  for index,pos in ipairs(s.positions) do
   local hf=pos.occupant~=-1 and df.historical_figure.find(pos.occupant)
   local u=hf and locals[hf.unit_id]
   local valid=u and u.military.squad_id==s.id and u.military.squad_position==index
   local e=pos.equipment
   local row={squad_id=s.id,position=index,unit_id=valid and u.id or -1,
    empty=e.nickname=='' and e.flags.whole==0 and #e.assigned_items==0 and e.quiver==-1 and e.backpack==-1 and e.flask==-1,
    configured=out.supported and e.nickname=='Dwarf Civilization: iron axes' and e.flags.replace_clothing and e.flags.exact_matches}
   local sig={s.id,index,row.unit_id,e.nickname,e.flags.whole,e.quiver,e.backpack,e.flask}
   for category,specs in ipairs(e.uniform) do
    if #specs>0 then row.empty=false end
    local expected
    for _,d in ipairs(resolved) do if d.category==category then expected=d end end
    if not expected or #specs~=1 or not matches(specs[0],expected) then row.configured=false end
    for _,spec in ipairs(specs) do
     local assigned={};for _,id in ipairs(spec.assigned) do table.insert(assigned,id)end
     table.insert(sig,{category,spec.item,spec.item_type,spec.item_subtype,spec.material_class,spec.mattype,spec.matindex,spec.color,spec.indiv_choice.whole,assigned})
    end
   end
   for _,id in ipairs(e.assigned_items) do table.insert(sig,id)end
   table.insert(out.positions,row);table.insert(signature,sig)
  end
 end end
 out.signature=json.encode(signature)
 return out
end
local before=observe()
if p.mode=='inspect_return' then return before end
if p.mode=='inspect' then emit(before);return end
if p.mode~='configure' then error('Unsupported uniform action')end
local function blocked(reason)emit({status='blocked',reason=reason})end
if not p.allow_changes or not df.global.pause_state or not before.supported or before.signature~=p.signature then blocked('Uniform context changed');return end
-- The host wrapper obtains fresh supply and military signatures in this same command.
if not p.context_verified then blocked('Fresh military and kit context required');return end
local row
for _,r in ipairs(before.positions) do if r.squad_id==p.squad_id and r.position==p.position and r.unit_id==p.unit_id then row=r end end
if not row or not row.empty then blocked('Preserving existing or unresolved uniform');return end
local squad=df.squad.find(p.squad_id);local unit=df.unit.find(p.unit_id)
local e=squad.positions[p.position].equipment
local prepared={}
local ok,err=pcall(function()
 for _,d in ipairs(resolved) do
  local spec=df.squad_uniform_spec:new();table.insert(prepared,{spec=spec,category=d.category,attached=false})
  spec.item=-1;spec.item_type=d.kind;spec.item_subtype=d.subtype;spec.material_class=-1
  spec.mattype=iron.type;spec.matindex=iron.index;spec.color=-1;spec.indiv_choice.whole=0
  assert(matches(spec,d) and #spec.assigned==0)
 end
 for _,entry in ipairs(prepared) do e.uniform[entry.category]:insert('#',entry.spec);entry.attached=true end
 e.nickname='Dwarf Civilization: iron axes';e.flags.replace_clothing=true;e.flags.exact_matches=true
 for _,d in ipairs(resolved) do squad.ammo.update[d.update]=true;df.global.plotinfo.equipment.update[d.update]=true end
 unit.uniform.pickup_flags.update=true
end)
if not ok then
 for _,entry in ipairs(prepared) do if not entry.attached then entry.spec:delete() end end
 error(err)
end
emit({status='submitted'})
