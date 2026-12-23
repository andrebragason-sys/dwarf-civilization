-- The fort and the world around it (0.100.255; owner, 2026-12-19 15:24: squads beyond one or two kept home go on
-- missions of every kind; the council decides holdings, diplomacy and trade). Read only. What the fort knows:
-- its civilization's known sites and the peoples it has dealings with, its own holdings, its squads.
-- p: {save, site, near (world tiles, default 150), most (default 40)}
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json')
local out={civs={},sites={},holdings={},squads={},away={},leader=nil}
local civ=df.historical_entity.find(df.global.plotinfo.civ_id)
local grp=df.historical_entity.find(df.global.plotinfo.group_id)
local here=df.world_site.find(df.global.plotinfo.site_id)
out.here={x=here.pos.x,y=here.pos.y}
local function tname(n) local ok,s=pcall(dfhack.translation.translateName,n,true) return ok and dfhack.df2utf(s) or '?' end
local function race(e) if e and e.race>=0 then local r=df.creature_raw.find(e.race) return r and r.creature_id:lower() end end
-- Peoples (diplomacy as the civilization holds it: 0 peace, 1 war)
local rel={}
for _,s in ipairs(civ.relations.diplomacy.state) do
 local e=df.historical_entity.find(s.group_id)
 if e and e.type==df.historical_entity_type.Civilization then
  rel[e.id]=s.relation
  table.insert(out.civs,{id=e.id,name=tname(e.name),race=race(e),relation=(s.relation==1 and 'war' or 'peace')})
 end
end
-- Holdings: sites linked to the fort's government, other than the fort itself
for _,l in ipairs(grp.site_links) do
 if l.target~=here.id then local s=df.world_site.find(l.target) if s then table.insert(out.holdings,{id=s.id,name=tname(s.name),type=df.world_site_type[s.type]}) end end
end
for _,s in ipairs(df.global.world.world_data.sites) do
 if s.cur_owner_id==grp.id and s.id~=here.id then table.insert(out.holdings,{id=s.id,name=tname(s.name),type=df.world_site_type[s.type],ruled=true}) end
end
-- Sites the civilization knows of, nearest first
local near=tonumber(p.near) or 150
local cand={}
out.here.name=tname(here.name)
for _,sid in ipairs(civ.relations.known_sites) do
 local s=df.world_site.find(sid)
 if s and s.id~=here.id then
  local dx,dy=math.abs(s.pos.x-here.pos.x),math.abs(s.pos.y-here.pos.y)
  local d=math.max(dx,dy)
  if d<=near then
   local owner=s.civ_id>=0 and df.historical_entity.find(s.civ_id)
   local kind
   if s.civ_id==civ.id then kind='ours'
   elseif s.civ_id<0 and s.cur_owner_id<0 then kind='unoccupied'
   elseif owner and rel[owner.id]==1 then kind='enemy'
   elseif owner and rel[owner.id]==0 then kind='peace'
   else kind='no_contact' end
   -- 0.100.472: how many live there, as the site's own panel says; and goblins are foes though no word was ever passed with them.
   local people=0 pcall(function() for _,i in ipairs(s.populace.inhabitants) do people=people+i.count end end)
   if s.cur_owner_id<0 then people=0 end      -- 0.100.473: outcasts in a place nobody rules: its panel says "No civilized population"
   if kind=='no_contact' and race(owner)=='goblin' then kind='enemy' end
   table.insert(cand,{id=s.id,people=people,name=tname(s.name),type=df.world_site_type[s.type],distance=d,kind=kind,
                      civ=owner and tname(owner.name) or nil,race=race(owner),civ_id=s.civ_id})
  end
 end
end
table.sort(cand,function(a,b) return a.distance<b.distance end)
for i=1,math.min(#cand,tonumber(p.most) or 40) do out.sites[#out.sites+1]=cand[i] end
-- Squads: members, and how many are trained and geared (a weapon in hand and iron on the body, as defence counts)
local found=dfhack.matinfo.find('INORGANIC:IRON') local iron=found and found.index or -1
for _,sq in ipairs(df.global.world.squads.all) do
 if sq.entity_id==grp.id then
  local n,ready,onmap=0,0,0
  for _,pos in ipairs(sq.positions) do
   local hf=pos.occupant>=0 and df.historical_figure.find(pos.occupant)
   if hf then
    n=n+1
    local u=df.unit.find(hf.unit_id)
    if u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) then
     onmap=onmap+1
     local weapon,armour=false,false
     for _,inv in ipairs(u.inventory) do local it=inv.item
      if it:getType()==df.item_type.WEAPON then weapon=true end
      if it:getType()==df.item_type.ARMOR and it.mat_type==0 then armour=true end end  -- metal armour (0.100.270)
     if weapon and armour then ready=ready+1 end
    end
   end
  end
  local alias='' pcall(function() alias=dfhack.df2utf(sq.alias) end)
  table.insert(out.squads,{id=sq.id,name=(alias~='' and alias) or tname(sq.name),members=n,on_map=onmap,ready=ready,
                           volunteers=(alias=='Volunteers'),away=(n>0 and onmap==0)})
 end
end
-- The highest-ranking dwarf: the noble with the most demanding rank (baron, count, duke...), else the mayor
local best,best_prec,best_title=nil,nil,nil
for _,ent in ipairs({grp,civ}) do
 local own={} for _,pos in ipairs(ent.positions.own) do own[pos.id]=pos end
 for _,a in ipairs(ent.positions.assignments) do
  local pos=own[a.position_id]
  if pos and a.histfig>=0 and pos.precedence>=0 then
   local hf=df.historical_figure.find(a.histfig) local u=hf and df.unit.find(hf.unit_id)
   -- precedence: the lower, the higher the rank (Brassvessels: mayor 60, militia commander 120, hammerer 150)
   if u and dfhack.units.isCitizen(u) and (not best_prec or pos.precedence<best_prec) then best,best_prec,best_title=u,pos.precedence,pos.code:lower() end
  end
 end
end
if best then
 local soul=best.status.current_soul
 local vals={}
 if soul then
  for _,v in ipairs(soul.personality.values) do table.insert(vals,{value=df.value_type[v.type]:lower(),strength=v.strength}) end
  table.sort(vals,function(a,b) return math.abs(a.strength)>math.abs(b.strength) end)
 end
 local facets={}
 if soul then for _,k in ipairs({'BRAVERY','VIOLENT','ANGER_PROPENSITY','CONFIDENCE','GREED','TRUST','HATE_PROPENSITY','ALTRUISM','CAUTION','AMBITION'}) do
  local ok,v=pcall(function() return soul.personality.traits[k] end) if ok then facets[k:lower()]=v end end end
 local top={} for i=1,math.min(6,#vals) do top[i]=vals[i] end
 out.leader={id=best.id,name=dfhack.df2utf(dfhack.units.getReadableName(best)),title=best_title,values=top,facets=facets}
end
print('WORLD_RESULT:'..json.encode(out))
