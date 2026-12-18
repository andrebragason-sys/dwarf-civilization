-- Read-only: the whole fort map for the charts page's 3D view (fortress_stack, owner 2026-12-18:
-- "it seems like its not the whole fort though ... not the other axis"). The same reading as
-- map_snapshot.lua (unrevealed tiles stay '?'), over the whole embark: centre and radius from the
-- map's size, from p.z (or the top of the map) down p.depth levels. Generated from map_snapshot.lua.
if not dfhack.isMapLoaded() then error('No fortress loaded') end
local mx,my,mz=dfhack.maps.getTileSize()
p.x=math.floor(mx/2); p.y=math.floor(my/2); p.radius=math.ceil(math.max(mx,my)/2)
p.z=p.z or (mz-1); p.depth=p.depth or 30
-- Read-only map snapshot for the blog's map tab. Never changes the game.
-- Fair play: tiles the dwarves have not revealed are written as '?', so the
-- picture never shows hidden aquifers, caverns or ore.
-- `p`: save, site, and optionally x, y, z (centre), radius, depth.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end

local citizens=dfhack.units.getCitizens(true,true)
local cx,cy,cz=p.x,p.y,p.z
if not cx then
 -- Centre on where the dwarves are: the middle of their positions.
 local xs,ys,zs={}, {}, {}
 for _,u in ipairs(citizens) do table.insert(xs,u.pos.x) table.insert(ys,u.pos.y) table.insert(zs,u.pos.z) end
 if #xs==0 then error('No citizens to centre on') end
 table.sort(xs) table.sort(ys) table.sort(zs)
 local m=math.floor(#xs/2)+1
 cx,cy,cz=xs[m],ys[m],zs[#zs]
end
local r=p.radius or 40
local depth=p.depth or 16

local BUILD={Workshop='W',Furnace='F',Bed='b',Table='t',Chair='c',Door='d',Well='O',TradeDepot='D',
 FarmPlot='f',Stockpile='s',Hatch='h',Cabinet='k',Box='k',Coffin='C',Statue='S',Floodgate='g',
 Bridge='=',Civzone=nil,Construction=nil,Weaponrack='r',Armorstand='r',Bookcase='k',Trap='^'}
local TREE={TRUNK_BRANCH=true,BRANCH=true,TWIG=true}

local function cell(x,y,z)
 local tt=dfhack.maps.getTileType(x,y,z)
 if not tt then return '?' end
 local d,o=dfhack.maps.getTileFlags(x,y,z)
 if d.hidden then return '?' end
 if d.flow_size>0 then return d.liquid_type==df.tile_liquid.Magma and '!' or '~' end
 if o.building~=0 then
  local b=dfhack.buildings.findAtTile(x,y,z)
  if b then
   local c=BUILD[df.building_type[b:getType()]]
   if c then return c end
  end
 end
 local a=df.tiletype.attrs[tt]
 local shape=df.tiletype_shape[a.shape]
 local mat=df.tiletype_material[a.material]
 if mat=='TREE' or TREE[shape] then return 'T' end
 if shape=='EMPTY' or shape=='ENDLESS_PIT' or mat=='AIR' then return ' ' end
 if shape=='WALL' then return mat=='CONSTRUCTION' and '=' or (mat=='SOIL' and '%' or '#') end
 if shape=='FORTIFICATION' then return '|' end
 if shape=='STAIR_UP' then return '<' end
 if shape=='STAIR_DOWN' then return '>' end
 if shape=='STAIR_UPDOWN' then return 'X' end
 if shape=='RAMP' then return '^' end
 if shape=='RAMP_TOP' then return 'v' end
 if shape=='SAPLING' or shape=='SHRUB' then return '"' end
 if shape=='BROOK_BED' or shape=='BROOK_TOP' then return '~' end
 if mat=='GRASS_LIGHT' or mat=='GRASS_DARK' or mat=='GRASS_DRY' or mat=='GRASS_DEAD' then return ',' end
 if mat=='CONSTRUCTION' then return '+' end
 return '.'
end

local INTERESTING={['.']=true,['+']=true,['<']=true,['>']=true,['X']=true,['=']=true,['O']=true,['W']=true,
 ['F']=true,['b']=true,['t']=true,['c']=true,['d']=true,['D']=true,['f']=true,['s']=true,['~']=true}

local out={x=cx,y=cy,z=cz,radius=r,year=df.global.cur_year,tick=df.global.cur_year_tick,levels={}}
for z=cz+1,cz-depth,-1 do
 local rows,dug={},0
 for y=cy-r,cy+r do
  local row={}
  for x=cx-r,cx+r do
   local c=dfhack.maps.isValidTilePos(x,y,z) and cell(x,y,z) or '?'
   if INTERESTING[c] then dug=dug+1 end
   row[#row+1]=c
  end
  rows[#rows+1]=table.concat(row)
 end
 if dug>0 then
  local units={}
  for _,u in ipairs(citizens) do
   if u.pos.z==z and math.abs(u.pos.x-cx)<=r and math.abs(u.pos.y-cy)<=r then
    units[#units+1]={u.pos.x-cx+r,u.pos.y-cy+r}
   end
  end
  out.levels[#out.levels+1]={z=z,rows=rows,citizens=units}
 end
end
print('STACK_RESULT:'..require('json').encode(out))
