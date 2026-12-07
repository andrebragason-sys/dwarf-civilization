-- The dwarf whose temperament shapes the grand city: the expedition leader,
-- or the mayor who followed. Read once per fortress. `p`: save, site.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local out={}
local function holder(code)
 for _,u in ipairs(dfhack.units.getCitizens(true,true)) do
  for _,np in ipairs(dfhack.units.getNoblePositions(u) or {}) do
   if np.position.code==code then return u end
  end
 end
end
local u=holder('EXPEDITION_LEADER') or holder('MAYOR')
if u and u.status.current_soul then
 out.name=dfhack.units.getReadableName(u);out.id=u.id
 out.traits={}
 for k,v in pairs(u.status.current_soul.personality.traits) do if type(k)=='string' then out.traits[k]=v end end
end
print('CITY_RESULT:'..require('json').encode(out))
