-- Read-only (Claude, 2026-12-08): who in the fort goes by a name that is not their own, and what the
-- fort sees: the true name, the name shown (the identity they wear), the identity's kind and job.
-- For fair play: the stories and the site must use the name the fort sees. Never changes the game.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local function try(f,...) local ok,v=pcall(f,...);if ok then return v end;return nil end
local function native(n) return n and dfhack.df2utf(dfhack.translation.translateName(n)) or nil end
local out={status='observed',year=df.global.cur_year,tick=df.global.cur_year_tick,masked={},present={}}
for _,u in ipairs(df.global.world.units.active) do
 if not u.flags1.inactive and not try(dfhack.units.isDead,u) then table.insert(out.present,u.id) end
 local hf=try(df.historical_figure.find,u.hist_figure_id)
 local idn=try(function() return hf.info.reputation.cur_identity end)
 local visible=try(function() return native(dfhack.units.getVisibleName(u)) end)
 local own=native(u.name)
 if (idn and idn>=0) or (visible and own and visible~=own) then
  local ident=idn and idn>=0 and try(df.identity.find,idn)
  table.insert(out.masked,{id=u.id,own=own,shown=visible,
   citizen=try(dfhack.units.isCitizen,u) and true or false,
   readable=try(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end),
   identity=ident and {id=ident.id,name=try(function() return native(ident.name) end),
    kind=try(function() return df.identity_type[ident.type] end),
    profession=try(function() return df.profession[ident.profession] end),
    impersonates=try(function() return ident.impersonated_hf end)} or nil})
 end
end
print('IDENTITY_RESULT:'..require('json').encode(out))
