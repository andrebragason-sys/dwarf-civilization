-- Synthetic-only environment for the native read-only observer.
-- Locals shadow real game APIs; no mutable real-world objects are exposed.
local function fixture(case)
 local unit={id=11,race=0,pos={x=1,y=1,z=1},military={squad_id=7,squad_position=1}}
 local other={id=12,race=0,pos={x=1,y=1,z=1},military={squad_id=-1,squad_position=-1}}
 local slots={'ARMOR','HELM','PANTS','GLOVES','SHOES','SHIELD','WEAPON'}
 local jobs={'MakeArmor','MakeHelm','MakePants','MakeGloves','MakeShoes','MakeShield','MakeWeapon'}
 local tokens={'ITEM_ARMOR_BREASTPLATE','ITEM_HELM_HELM','ITEM_PANTS_GREAVES','ITEM_GLOVES_GAUNTLETS','ITEM_SHOES_BOOTS','ITEM_SHIELD_SHIELD','ITEM_WEAPON_AXE_BATTLE'}
 local item={id=50,flags={},owner=nil,holder=nil}
 function item:getType()return 1 end
 function item:getSubtype()return 0 end
 function item:getMaterial()return 0 end
 function item:getMaterialIndex()return 1 end
 function item:getMakerRace()return 0 end
 function item:getWear()return 0 end
 function item:getStackSize()return 1 end
 local position={occupant=100,equipment={uniform={{{assigned={}}}},assigned_items={}}}
 local squad={id=7,entity_id=9,positions={position}}
 local df={item_type={DRINK=8,BAR=9},job_type={},building_type={Workshop=1},workshop_type={MetalsmithsForge=1},
  historical_figure={find=function()return {unit_id=11}end},
  global={pause_state=true,cur_year=250,cur_year_tick=1,plotinfo={site_id=1,group_id=9,race_id=0},
   world={cur_savegame={save_dir='fixture'},items={all={item}},buildings={all={}},manager_orders={all={}},squads={all={squad}}}}}
 for index,kind in ipairs(slots) do
  df.item_type[kind]=index;df.job_type[jobs[index]]=index
  local token=tokens[index]
  df['itemdef_'..kind:lower()..'st']={get_vector=function()return {{id=token,subtype=0}}end}
 end
 local dfhack={isMapLoaded=function()return true end,world={isFortressMode=function()return true end},
  units={getCitizens=function()return {unit,other}end,getUnitsByNobleRole=function()return {other}end},
  matinfo={find=function(token)return {type=0,index=token=='INORGANIC:IRON' and 1 or 2}end},
  maps={canWalkBetween=function()return case~='inaccessible' end},
  items={getPosition=function()return 1,1,1 end,getOwner=function(i)return i.owner end,getHolderUnit=function(i)return i.holder end}}
 if case~='loose' and case~='civilian' then
  position.equipment.uniform[1][1].assigned={50};position.equipment.assigned_items={50}
 end
 if case=='worn' then item.holder=unit;item.flags.in_inventory=true end
 if case=='civilian' or case=='conflict' then item.owner=other;item.flags.owned=true end
 if case=='duplicate_claim' then
  other.military={squad_id=8,squad_position=1}
  table.insert(df.global.world.squads.all,{id=8,entity_id=9,positions={{occupant=101,equipment={uniform={{{assigned={50}}}},assigned_items={50}}}}})
  df.historical_figure.find=function(id)return {unit_id=id==100 and 11 or 12}end
 end
 return df,dfhack
end
local results={}
for _,case in ipairs({'loose','reserved','worn','civilian','conflict','inaccessible','duplicate_claim'}) do
 local df,dfhack=fixture(case)
 local p={save='fixture',site=1,mode='inspect_return'}
 local o=(function()
 -- OBSERVER_INSERT
 end)()
 if case=='loose' then assert(o.stock.armor==1 and #o.allocated_items==0 and not o.inventory_ambiguous)
 elseif case=='reserved' or case=='worn' then
  assert(o.stock.armor==0 and #o.allocated_items==1 and o.allocated_items[1].unit_id==11 and not o.inventory_ambiguous)
 elseif case=='civilian' then assert(o.stock.armor==0 and #o.allocated_items==0 and #o.excluded_items==1 and not o.inventory_ambiguous)
 else assert(o.inventory_ambiguous and o.stock.armor==0 and #o.allocated_items==0) end
 table.insert(results,{case=case,passed=true})
end
print('ALLOCATION_FIXTURE_RESULT:'..require('json').encode(results))
