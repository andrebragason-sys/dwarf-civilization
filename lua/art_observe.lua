-- Fixed read-only observation of the engravings the dwarves have carved: who
-- carved each one and what it shows. Only engravings on tiles the dwarves have
-- uncovered are read (fair play). Every field is individually guarded.
-- `p` (save, site) is supplied by the Python wrapper.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local function native(n) return dfhack.df2utf(dfhack.translation.translateName(n)) end
local function english(n) return dfhack.df2utf(dfhack.translation.translateName(n,true)) end
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,engravings={},failed_fields={}}
local list=try(function() return df.global.world.event.engravings end)
 or try(function() return df.global.world.engravings end)
if not list then out.failed_fields.engravings='no engraving list found' end
local QUALITY={[0]='ordinary','well-crafted','finely-crafted','superior','exceptional','masterful'}
local function element(el)
 return try(function() if df.art_image_element_creaturest:is_instance(el) then
   return df.creature_raw.find(el.race).name[0] end end)
  or try(function() if df.art_image_element_plantst:is_instance(el) then
   return df.plant_raw.find(el.plant_id).name end end)
  or try(function() if df.art_image_element_treest:is_instance(el) then
   return df.plant_raw.find(el.plant_id).name end end)
  or try(function() if df.art_image_element_shapest:is_instance(el) then
   return df.descriptor_shape.find(el.shape_id).name end end)
  or try(function() if df.art_image_element_itemst:is_instance(el) then
   return string.lower(tostring(df.item_type[el.item_type])) end end)
end
if list then
 local total=#list
 out.total=total
 for i=total-1,math.max(0,total-600),-1 do
  local e=list[i]
  if #out.engravings>=12 then break end
  if try(function() return dfhack.maps.isTileVisible(e.pos.x,e.pos.y,e.pos.z) end) then
   local entry={quality=try(function() return QUALITY[e.quality] end)}
   entry.artist=try(function() return native(df.historical_figure.find(e.artist).name) end)
   entry.image=try(function()
    local image=df.art_image_chunk.find(e.art_id).images[e.art_subid]
    local shows={}
    for _,el in ipairs(image.elements) do
     local what=element(el)
     if what and #shows<6 then table.insert(shows,what) end
    end
    local title=try(function() return english(image.name) end)
    if (not title or title=='') and #shows==0 then return nil end
    return {title=title,shows=shows}
   end)
   table.insert(out.engravings,entry)
  end
 end
end
print('ART_RESULT:'..require('json').encode(out))
