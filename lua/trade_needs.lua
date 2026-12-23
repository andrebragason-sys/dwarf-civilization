-- What the fort lacks and what it can spare (0.100.369): put before trade.lua, trade_screen.lua and liaison.lua.
-- `p.targets`: {kind={want=n, score=s}} (harness/fortress_trade.py). Read only.
local TN={}
local function reacts(mi,class)
 if not (mi and mi.material) then return false end
 for _,c in ipairs(mi.material.reaction_class) do if c.value==class then return true end end
 return false
end
local function shearable(item)
 for _,r in ipairs(item.general_refs) do
  if r:getType()==df.general_ref_type.CONTAINS_UNIT then
   local u=df.unit.find(r.unit_id) local raw=u and df.creature_raw.find(u.race) local c=raw and raw.caste[u.caste]
   if c and #c.shearable_tissue_layer>0 then return true end
  end
 end
 return false
end
-- One kind a thing counts as, or nil when the fort has no use for it.
function TN.kind(item)
 local t=df.item_type[item:getType()] local mi=dfhack.matinfo.decode(item) local tok=mi and mi:getToken() or ''
 local f=mi and mi.material and mi.material.flags
 local yarn=f and (f.YARN or tok:find(':HAIR$'))
 if (t=='BOULDER' or t=='BLOCKS') and t=='BOULDER' and reacts(mi,'FLUX') then return 'flux' end
 if t=='BOULDER' and reacts(mi,'GYPSUM') then return 'gypsum' end
 if t=='BOULDER' and (tok:find('CLAY') or tok:find('KAOLINITE')) then return 'clay' end
 if t=='BOULDER' then return 'stone' end
 if t=='BAR' then
  if tok=='INORGANIC:STEEL' then return 'steel' end
  if tok:find('^INORGANIC:') then return tok=='INORGANIC:IRON' and 'iron' or 'metal' end
  return nil
 end
 if t=='POWDER_MISC' then if tok:find('SAND') then return 'sand' end if tok:find('PLASTER') then return 'gypsum' end return nil end
 if t=='BOX' or t=='BAG' or t=='BARREL' then
  for _,c in ipairs(dfhack.items.getContainedItems(item)) do local k=TN.kind(c) if k then return k end end
  return nil
 end
 if t=='CAGE' and shearable(item) then return 'wool_animal' end
 if (t=='CLOTH' or t=='THREAD') and yarn then return 'yarn' end
 if (t=='CLOTH' or t=='THREAD') and f and f.SILK then return 'silk' end   -- 0.100.456
 if t=='ANVIL' then return 'anvil' end
 if t=='TRAPPARTS' then return 'mechanism' end
 if t=='SKIN_TANNED' then return 'leather' end
 if t=='SEEDS' then return 'seeds' end
 if t=='DRINK' then return 'drink' end
 if t=='MEAT' or t=='FISH' or t=='CHEESE' or t=='PLANT' or t=='FOOD' or t=='EGG' then return 'food' end
 if t=='WEAPON' then
  local d=dfhack.items.getSubtypeDef(item:getType(),item:getSubtype())
  if d and d.id and d.id:find('PICK') then return 'pick' end
 end
 if tok=='INORGANIC:STEEL' and (t=='WEAPON' or t=='ARMOR' or t=='HELM' or t=='SHIELD' or t=='GLOVES' or t=='SHOES' or t=='PANTS') then return 'steel_arms' end
 return nil
end
function TN.amount(item) local ok,n=pcall(function() return item:getStackSize() end) return ok and n or 1 end
local HELD={'BOULDER','BAR','POWDER_MISC','CLOTH','THREAD','ANVIL','TRAPPARTS','SKIN_TANNED','SEEDS','DRINK','MEAT','FISH','CHEESE','PLANT','FOOD','EGG','WEAPON','ARMOR','HELM','SHIELD','GLOVES','SHOES','PANTS'}
function TN.stock()
 local have={}
 for _,k in ipairs(HELD) do for _,i in ipairs(df.global.world.items.other[k]) do
  if not (i.flags.trader or i.flags.garbage_collect or i.flags.forbid) then
   local ok,kind=pcall(TN.kind,i) if ok and kind then have[kind]=(have[kind] or 0)+TN.amount(i) end
  end
 end end
 for _,u in ipairs(df.global.world.units.active) do
  if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and dfhack.units.isTame(u) then
   local r=df.creature_raw.find(u.race) local c=r and r.caste[u.caste] if c and #c.shearable_tissue_layer>0 then have.wool_animal=(have.wool_animal or 0)+1 end
  end
 end
 return have
end
-- What is still lacking: kind -> how many.
function TN.lack(targets,have)
 local out={} for k,t in pairs(targets or {}) do local n=t.want-(have[k] or 0) if n>0 then out[k]=n end
  if t.urgent and (have[k] or 0)<t.urgent then t.score=150 end end   -- real hunger or thirst comes before every metal
 return out
end
function TN.weight(item)
 if not item.flags.weight_computed then pcall(function() item:calculateWeight() end) end
 return item.weight.whole+item.weight.fraction/1000000
end
-- Light and valuable first: worth for each unit of weight.
function TN.density(value,weight) return value/math.max(weight,0.05) end
