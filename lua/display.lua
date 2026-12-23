-- Treasures on show (0.100.469). A promised guildhall or temple counts only once it is worth 2,000; the game shows its worth on the
-- location's own page. Hallcages had four built, smoothed and engraved, and worth 960 to 1,790, so the promises were counted as broken,
-- while legendary weapons and a statue of 3,600 lay in the stores beside twenty pedestals. `p`: save, site, act, goal, most, gardens
-- [{x,y,z,w,h}] (halls to show treasures in once every promise is kept). One thing at a time in a hall. Nothing in use is taken.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={poor={},placed={},shown=0,treasures=0,pedestals=0}
local text=function(i) return dfhack.df2utf(dfhack.items.getReadableDescription(i)) end
local home for _,b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do if not home and b:getBuildStage()>=b:getMaxBuildStage() then home=xyz2pos(b.centerx,b.centery,b.z) end end
if not home then print('DISPLAY_RESULT:'..json.encode(out)) return end
local shown={} for _,b in ipairs(df.global.world.buildings.other.DISPLAY_CASE) do for _,id in ipairs(b.displayed_items) do shown[id]=true out.shown=out.shown+1 end end
local function free(i) local f=i.flags
 if f.in_building or f.in_job or f.forbid or f.trader or f.dump or f.owned or f.construction or f.removed or f.garbage_collect or shown[i.id] then return false end
 if dfhack.items.getHolderUnit(i) then return false end
 local x,y,z=dfhack.items.getPosition(i) return x and dfhack.maps.canWalkBetween(home,xyz2pos(x,y,z)) end
-- Treasures: artifacts nobody uses. Books belong on shelves; bins, barrels and bags hold goods.
local NOT={BOOK=true,BIN=true,BARREL=true,BAG=true,BUCKET=true,CAGE=true,BOX=true,CORPSE=true,CORPSEPIECE=true}
local treasures={} 
for _,a in ipairs(df.global.world.artifacts.all) do local i=a.item and df.item.find(a.item.id)
 if i and i.flags.artifact and not NOT[df.item_type[i:getType()]] and free(i) and not (i:getType()==df.item_type.TOOL and dfhack.items.getValue(i)<1000) then treasures[#treasures+1]={i=i,v=dfhack.items.getValue(i)} end end
table.sort(treasures,function(a,b) return a.v>b.v end) out.treasures=#treasures
local pedestals={} for _,i in ipairs(df.global.world.items.other.TOOL) do if dfhack.items.getSubtypeDef(i:getType(),i:getSubtype()).id=='ITEM_TOOL_PEDESTAL' and not i.flags.artifact and free(i) then pedestals[#pedestals+1]=i end end
table.sort(pedestals,function(a,b) return dfhack.items.getValue(a)>dfhack.items.getValue(b) end) out.pedestals=#pedestals
local statues={} for _,i in ipairs(df.global.world.items.other.STATUE) do if not i.flags.artifact and free(i) then statues[#statues+1]=i end end
table.sort(statues,function(a,b) return dfhack.items.getValue(a)>dfhack.items.getValue(b) end)
-- A place by the wall of the hall, away from doors and with nothing beside it.
local function spot(h)
 local function open(x,y) local a=df.tiletype.attrs[dfhack.maps.getTileType(x,y,h.z)] return df.tiletype_shape[a.shape] end
 for loose=0,1 do for y=h.y,h.y+h.h-1 do for x=h.x,h.x+h.w-1 do
  if open(x,y)=='FLOOR' and not dfhack.buildings.findAtTile(x,y,h.z) and (x==h.x or x==h.x+h.w-1 or y==h.y or y==h.y+h.h-1) then
   local ok=true for dx=-1,1 do for dy=-1,1 do local b=dfhack.buildings.findAtTile(x+dx,y+dy,h.z) local t=b and df.building_type[b:getType()]
    if t=='Door' or t=='Hatch' or (t and loose==0 and (dx==0 or dy==0)) or (t=='Chair' and (dx==0 or dy==0)) then ok=false end end end
   if ok then return xyz2pos(x,y,h.z) end end end end end end
local function waiting(h)
 for y=h.y,h.y+h.h-1 do for x=h.x,h.x+h.w-1 do local b=dfhack.buildings.findAtTile(x,y,h.z) local t=b and df.building_type[b:getType()]
  if (t=='Statue' or t=='DisplayFurniture') and b:getBuildStage()<b:getMaxBuildStage() then return true end end end end
-- A pedestal that stands empty gets the best treasure left; its dwarves carry it there.
if p.act then for _,b in ipairs(df.global.world.buildings.other.DISPLAY_CASE) do
 if #b.displayed_items==0 and b:getBuildStage()>=b:getMaxBuildStage() then local k for n,t in ipairs(treasures) do if not k and t.i:getType()~=df.item_type.STATUE then k=n end end
  if k then local t=table.remove(treasures,k) b.displayed_items:insert('#',t.i.id) out.placed[#out.placed+1]={what=text(t.i),value=t.v,x=b.centerx,y=b.centery,z=b.z,on='pedestal'} end end end end
local empty=0 for _,b in ipairs(df.global.world.buildings.other.DISPLAY_CASE) do if #b.displayed_items==0 then empty=empty+1 end end
local function adorn(h,plain)
 if waiting(h) or #out.placed>=(p.most or 3) then return false end
 local at=spot(h) if not at then h.full=true return false end
 local item,kind=nil,df.building_type.Statue
 local first=treasures[1]
 if first and first.i:getType()==df.item_type.STATUE then item=first.i table.remove(treasures,1)
 elseif first and pedestals[1] and #treasures>empty then item=table.remove(pedestals,1) kind=df.building_type.DisplayFurniture empty=empty+1
 elseif plain and statues[1] then item=table.remove(statues,1) end
 if not item then return false end
 if p.act then local nb=dfhack.buildings.constructBuilding{type=kind,pos=at,items={item}} if not nb then return false end end
 out.placed[#out.placed+1]={what=text(item),value=dfhack.items.getValue(item),x=at.x,y=at.y,z=at.z,on='floor'} return true
end
local site=df.world_site.find(df.global.plotinfo.site_id) local halls={}
for _,l in ipairs(site.buildings) do local t=df.abstract_building_type[l:getType()]
 if t=='GUILDHALL' or t=='TEMPLE' then local z=#l.contents.building_ids>0 and df.building.find(l.contents.building_ids[0]) or nil
  if z and l.contents.location_value<p.goal then halls[#halls+1]={x=z.x1,y=z.y1,z=z.z,w=z.x2-z.x1+1,h=z.y2-z.y1+1,value=l.contents.location_value,id=l.id,kind=t} end end end
table.sort(halls,function(a,b) return a.value>b.value end)       -- the nearest to its goal first
for _,h in ipairs(halls) do adorn(h,true) out.poor[#out.poor+1]={id=h.id,kind=h.kind,value=h.value,z=h.z,full=h.full} end
if #halls==0 then for _,g in ipairs(p.gardens or {}) do adorn(g,false) end end
print('DISPLAY_RESULT:'..json.encode(out))
