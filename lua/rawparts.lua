-- What of an animal a craftsman can use (0.100.485): the loose bones, shells, horns, teeth a butcher leaves. A body not cut up, a limb
-- torn off in a fight, or a stew made of a creature with bones in it is none of these, though the game's own test of materials says so.
RAWPART={}
RAWPART.kinds={'bone','shell','horn','pearl','tooth','ivory'}
function RAWPART.is(i,kind)
 if not df.item_corpsepiecest:is_instance(i) then return false end
 local c=i.corpse_flags if c.unbutchered then return false end
 local ok,v=pcall(function() return c[kind=='ivory' and 'tooth' or kind] end) return ok and v==true
end
function RAWPART.free(i) local f=i.flags
 return not (f.in_job or f.trader or f.dump or f.garbage_collect or f.construction or f.owned or f.rotten or f.removed or f.hostile or f.on_fire or f.forbid) end
-- The kind a demand names, if it is one of these.
function RAWPART.wanted(ji)
 for _,k in ipairs(RAWPART.kinds) do for _,fl in ipairs({'flags1','flags2','flags3'}) do
  local ok,v=pcall(function() return ji[fl][k] end) if ok and v then return k end end end end
function RAWPART.count(kind) local n=0
 for _,i in ipairs(df.global.world.items.other.CORPSEPIECE) do if RAWPART.is(i,kind) and RAWPART.free(i) then n=n+1 end end return n end
