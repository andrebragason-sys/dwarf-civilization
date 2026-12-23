-- Is a hatch here worth having? (0.100.460; the owner, 2026-12-23 09:52: "let's only build them at strategic choke points, not at
-- every point that was once the lowest point on the fort".) A choke point joins the fort to the surface or to the cavern: what lies
-- under the hatch is walked, no further than another hatch, and what it reaches decides. Only ground the dwarves have seen.
CHOKE={}
local function walk(x,y,z) local b=dfhack.maps.getTileBlock(x,y,z) if not b then return false end local d=b.designation[x%16][y%16] return b.walkable[x%16][y%16]>0 and not d.hidden,d end
local function shape(x,y,z) local t=dfhack.maps.getTileType(x,y,z) return t and df.tiletype_shape[df.tiletype.attrs[t].shape] or '' end
local function hatch(x,y,z) local b=dfhack.buildings.findAtTile(x,y,z) return b and b:getType()==df.building_type.Hatch end
local UPS={STAIR_UP=true,STAIR_UPDOWN=true} local DOWNS={STAIR_DOWN=true,STAIR_UPDOWN=true}
CHOKE.ENOUGH=400
-- Walks from the step under (x,y,z). Returns {fort tiles, cavern=bool, sky=bool}.
function CHOKE.below(x,y,z)
 local seen,todo,out={},{},{n=0,cavern=false,sky=false}
 local function put(a,b,c) local k=a..','..b..','..c if seen[k] then return end seen[k]=true
  if a==x and b==y and c==z then return end
  local ok,d=walk(a,b,c)
  local f=dfhack.maps.getTileFlags(a,b,c)
  if f and not f.hidden and f.feature_global then out.cavern=true return end      -- the cavern's own ground or air: far enough
  if not ok then return end
  if d.outside then out.sky=true return end
  todo[#todo+1]={a,b,c} end
 put(x,y,z-1)
 local i=1
 while i<=#todo and out.n<CHOKE.ENOUGH do
  local q=todo[i] i=i+1 out.n=out.n+1
  local a,b,c=q[1],q[2],q[3] local s=shape(a,b,c)
  for dx=-1,1 do for dy=-1,1 do if dx~=0 or dy~=0 then put(a+dx,b+dy,c) end end end
  if DOWNS[s] and not hatch(a,b,c) then put(a,b,c-1) end
  if UPS[s] and not hatch(a,b,c+1) and DOWNS[shape(a,b,c+1)] then put(a,b,c+1) end
  if s=='RAMP' then for dx=-1,1 do for dy=-1,1 do put(a+dx,b+dy,c+1) end end end
 end
 return out
end
-- 'the way in', 'the way to the depths', or nil and why not.
function CHOKE.worth(x,y,z)
 local f=dfhack.maps.getTileFlags(x,y,z)
 local under=CHOKE.below(x,y,z)
 if f.outside and (under.n>=CHOKE.ENOUGH) then return 'the way in',under end
 if under.cavern and under.n<CHOKE.ENOUGH then return 'the way to the depths',under end
 return nil,under,f.outside and 'a shaft that leads nowhere' or 'both sides are the fort'
end
