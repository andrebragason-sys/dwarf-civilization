-- Read-only: what the land around the fort really looks like, for the pictures.
-- Never changes the game. Fair play: only tiles the dwarves have revealed are read;
-- a hidden column, cavern or vein counts for nothing.
-- `p` (save, site) is supplied by the Python wrapper.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,
 surface={},trees={},fungus={},stone={},below={},failed={}}
local function field(name,f) local ok,e=pcall(f);if not ok then out.failed[name]=tostring(e) end end

local citizens=dfhack.units.getCitizens(true,true)
local xs,ys,zs={},{},{}
for _,u in ipairs(citizens) do table.insert(xs,u.pos.x) table.insert(ys,u.pos.y) table.insert(zs,u.pos.z) end
if #xs==0 then error('No citizens') end
table.sort(xs) table.sort(ys) table.sort(zs)
local m=math.floor(#xs/2)+1
local cx,cy,cz=xs[m],ys[m],zs[m]
local mx,my,mz=dfhack.maps.getTileSize()
local R=p.radius or 40

local function attrs(x,y,z)
 local tt=dfhack.maps.getTileType(x,y,z)
 if not tt then return nil end
 local a=df.tiletype.attrs[tt]
 return df.tiletype_shape[a.shape],df.tiletype_material[a.material]
end
local function bump(t,k,n) if k then t[k]=(t[k] or 0)+(n or 1) end end

-- The surface: for each column, the first revealed solid tile from the sky down.
local heights={}
field('surface',function()
 for x=math.max(0,cx-R),math.min(mx-1,cx+R),2 do
  for y=math.max(0,cy-R),math.min(my-1,cy+R),2 do
   for z=mz-1,0,-1 do
    local d=dfhack.maps.getTileFlags(x,y,z)
    if d then
     if d.hidden then break end
     if d.flow_size>0 then
      bump(out.surface,d.liquid_type==df.tile_liquid.Magma and 'LAVA' or 'WATER')
      table.insert(heights,z) break
     end
     local shape,mat=attrs(x,y,z)
     if shape and shape~='EMPTY' and shape~='NONE' and shape~='RAMP_TOP' then
      if shape=='TREE' or shape=='TRUNK_BRANCH' or shape=='BRANCH' or shape=='TWIG' then bump(out.surface,'TREE')
      elseif shape=='SHRUB' or shape=='SAPLING' then bump(out.surface,'SHRUB')
      elseif shape=='WALL' then bump(out.surface,'CLIFF_'..tostring(mat))
      else bump(out.surface,tostring(mat)) end
      table.insert(heights,z)
      break
     end
    end
   end
  end
 end
end)
table.sort(heights)
if #heights>0 then
 out.surface_z={low=heights[math.max(1,math.floor(#heights*0.1))],mid=heights[math.floor(#heights/2)+1],
  high=heights[math.max(1,math.floor(#heights*0.9))],columns=#heights}
end
out.fort_z=cz

-- The biome and the climate of the land the fort stands on.
field('biome',function()
 local z=(out.surface_z and out.surface_z.mid) or cz
 local rx,ry=dfhack.maps.getTileBiomeRgn(xyz2pos(cx,cy,z))
 out.biome=df.biome_type[dfhack.maps.getBiomeType(rx,ry)]
 local r=dfhack.maps.getRegionBiome(rx,ry)
 out.region={rainfall=r.rainfall,temperature=r.temperature,vegetation=r.vegetation,savagery=r.savagery,
  evilness=r.evilness,elevation=r.elevation,drainage=r.drainage}
end)
field('weather',function()
 local w=df.global.current_weather[2][2]
 out.weather=df.weather_type[w]
end)

-- Trees and cavern fungus the dwarves can see, by kind.
field('plants',function()
 for _,pl in ipairs(df.global.world.plants.all) do
  local pos=pl.pos
  if math.abs(pos.x-cx)<=R and math.abs(pos.y-cy)<=R then
   local d=dfhack.maps.getTileFlags(pos.x,pos.y,pos.z)
   if d and not d.hidden then
    local raw=df.plant_raw.find(pl.material)
    local name=raw and raw.id or '?'
    if pl.tree_info then
     -- A tree's base tile is not always marked "outside": go by depth instead. Below the
     -- surface and away from the light, it is cavern growth.
     local low=(out.surface_z and out.surface_z.low) or cz
     if d.outside or pos.z>=low-2 then bump(out.trees,name) else bump(out.fungus,name) end
    end
   end
  end
 end
end)

-- The stone the dwarves dig: boulders by material, with the game's own colour for it.
field('stone',function()
 local seen={}
 for _,it in ipairs(df.global.world.items.other.BOULDER) do
  local mi=dfhack.matinfo.decode(it)
  if mi and mi.inorganic then
   local id=mi.inorganic.id
   local s=seen[id]
   if not s then
    local c=mi.material.basic_color
    s={id=id,name=mi.material.state_name.Solid,count=0,colour=c[0]+((c[1] or 0)>0 and 8 or 0)}
    seen[id]=s
   end
   s.count=s.count+1
  end
 end
 local list={}
 for _,s in pairs(seen) do table.insert(list,s) end
 table.sort(list,function(a,b) return a.count>b.count end)
 for i=1,math.min(5,#list) do out.stone[i]=list[i] end
end)

-- Below the surface around the fort: rock or soil, water or magma found, caverns opened.
field('below',function()
 local top=(out.surface_z and out.surface_z.low) or cz
 for x=math.max(0,cx-R),math.min(mx-1,cx+R),3 do
  for y=math.max(0,cy-R),math.min(my-1,cy+R),3 do
   for z=0,top-1,2 do
    local d=dfhack.maps.getTileFlags(x,y,z)
    if d and not d.hidden then
     if d.flow_size>0 then bump(out.below,d.liquid_type==df.tile_liquid.Magma and 'MAGMA' or 'WATER') end
     local shape,mat=attrs(x,y,z)
     if mat=='MUSHROOM' or ((shape=='TREE' or shape=='TRUNK_BRANCH') and not d.outside) then bump(out.below,'CAVERN_GROWTH') end
     if shape=='FLOOR' and mat=='SOIL' then bump(out.below,'CAVERN_FLOOR_SOIL') end
     if mat=='STONE' or mat=='MINERAL' or mat=='LAVA_STONE' or mat=='SOIL' then bump(out.below,'ROCK_'..mat) end
     if mat=='CONSTRUCTION' then bump(out.below,'BUILT') end
    end
   end
  end
 end
end)
print('LAND_RESULT:'..require('json').encode(out))
