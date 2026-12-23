-- The outpost liaison's meeting (0.100.369): ask for what the fort lacks. Needs trade_needs.lua before it.
-- On the page of requests each kind of goods has a priority of 0 to 4, as the player's clicks set it; the kinds the fort lacks
-- get 4 or 2. Every page is then passed on by the button it shows. `p`: save, site, targets, act.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json') local gui=require('gui')
local d=df.global.game.main_interface.diplomacy
local out={open=d.open}
-- 0.100.402: the diplomat and the leader stand together, and the talk begins only when the player answers the DIPLOMACY button on
-- the left of the screen. Nobody ever had: every liaison of every fort "could not complete a meeting and has left unhappy".
if not d.open then
 out.waiting=#df.global.plotinfo.dipscript_popups
 if out.waiting>0 and p.act and dfhack.gui.matchFocusString('dwarfmode/Default') then
  local _,h=dfhack.screen.getWindowSize()
  for y=0,math.min(h-1,24) do
   local line={} for x=0,39 do local t=dfhack.screen.readTile(x,y) local c=t and t.ch or 32 line[#line+1]=(c>=32 and c<127) and string.char(c) or ' ' end
   local a,b=table.concat(line):find('DIPLOMACY',1,true)
   if a and not out.answered then
    local gps=df.global.gps local sw,sh=dfhack.screen.getWindowSize() local mx,my,px,py=gps.mouse_x,gps.mouse_y,gps.precise_mouse_x,gps.precise_mouse_y
    local x=math.floor((a+b-2)/2)
    gps.mouse_x=x gps.mouse_y=y
    gps.precise_mouse_x=math.floor((x+0.5)*(gps.screen_pixel_x or 1920)/sw) gps.precise_mouse_y=math.floor((y+0.5)*(gps.screen_pixel_y or 1080)/sh)
    gui.simulateInput(dfhack.gui.getDFViewscreen(true),'_MOUSE_L')
    gps.mouse_x=mx gps.mouse_y=my gps.precise_mouse_x=px gps.precise_mouse_y=py
    out.answered=true out.open=d.open
   end
  end
 end
 print('LIAISON_RESULT:'..json.encode(out)) return
end
local ASK={steel={'MetalBars'},iron={'MetalBars'},metal={'MetalBars'},flux={'Stone'},gypsum={'Stone','Powders'},stone={'Stone'},clay={'Clay'},
 sand={'Sand'},yarn={'ClothYarn','ThreadYarn'},silk={'ClothSilk','ThreadSilk'},wool_animal={'Pets'},steel_arms={'Bodywear','Weapons'},drink={'Drinks'},food={'Meat','Plants'},
 anvil={'Anvils'},pick={'DiggingImplements'},leather={'Leather'},seeds={'Seeds'},mechanism={'TrapComponents'}}
out.taking_requests=d.taking_requests
if d.taking_requests and d.dipev and d.dipev.sell_requests then
 local lack=TN.lack(p.targets,TN.stock()) out.lacking=lack out.asked={}
 local req=d.dipev.sell_requests.priority
 local pri={}
 for kind in pairs(lack) do
  local v=(p.targets[kind].score>=84) and 4 or 2
  for _,name in ipairs(ASK[kind] or {}) do pri[name]=math.max(pri[name] or 0,v) end
 end
 for name,v in pairs(pri) do
  local i=df.entity_sell_category[name]
  if i and req[i] and #req[i]>0 then
   if p.act then for k=0,#req[i]-1 do req[i][k]=math.max(req[i][k],v) end end
   out.asked[name]=v
  end
 end
end
-- The page's text and its button.
local w,h=dfhack.screen.getWindowSize() out.rows={}
local hit
-- 0.100.433: the liaison may raise the fort to a barony. He asks (two answers), then lists who may be raised, those without
-- demands first. Hallcages' council never answered: the game stood still five minutes at a time and the talk began anew.
-- `p.answer`: 'accept' | 'decline'. `p.heir`: the historical figure to raise.
local function press(x,y)
 local gps=df.global.gps local mx,my,px,py=gps.mouse_x,gps.mouse_y,gps.precise_mouse_x,gps.precise_mouse_y
 gps.mouse_x=x gps.mouse_y=y
 gps.precise_mouse_x=math.floor((x+0.5)*(gps.screen_pixel_x or 1920)/w) gps.precise_mouse_y=math.floor((y+0.5)*(gps.screen_pixel_y or 1080)/h)
 gui.simulateInput(dfhack.gui.getDFViewscreen(true),'_MOUSE_L')
 gps.mouse_x=mx gps.mouse_y=my gps.precise_mouse_x=px gps.precise_mouse_y=py
end
local function row(y) local line={} for x=0,w-1 do local t=dfhack.screen.readTile(x,y) local c=t and t.ch or 32 line[#line+1]=(c>=32 and c<127) and string.char(c) or ' ' end return table.concat(line) end
if d.selecting_land_holder_position then
 out.heirs={} out.raising=true
 local avoid={} for _,id in ipairs(p.avoid or {}) do avoid[id]=true end
 local at,n={},d.scroll_position_land_holder_hf   -- the list on the screen: a name and, a line below, what they will demand
 for y=0,h-2 do local s=row(y+1) local a=s:find('%[no item preferences%]') or s:find('%[%d+ preferences?:') if a then at[n]={x=a,y=y,easy=s:find('no item preferences',1,true)~=nil} n=n+1 end end
 for i,hf in ipairs(d.land_holder_avail_hfid) do
  local u for _,c in ipairs(dfhack.units.getCitizens(true,true)) do if c.hist_figure_id==hf then u=c break end end
  if u and at[i] then
   if p.heir==hf then press(at[i].x+2,at[i].y) out.raised=hf print('LIAISON_RESULT:'..json.encode(out)) return end
   local offices=dfhack.units.getNoblePositions(u)
   -- Nor the fort's good cook, nor one never yet seen to eat, drink or sleep.
   local seen=(rawget(_G,'claude_needs_seen') or {})[u.id]
   if dfhack.units.getNominalSkill(u,df.job_skill.COOK,true)>=6 or (seen and seen.last<0) then avoid[u.id]=true end
   if not avoid[u.id] and not (offices and #offices>0) and #out.heirs<8 then
    local best={} for _,sk in ipairs(u.status.current_soul and u.status.current_soul.skills or {}) do best[#best+1]={sk.rating,df.job_skill.attrs[sk.id].caption_noun or df.job_skill[sk.id]} end
    table.sort(best,function(a,b) return a[1]>b[1] end)
    out.heirs[#out.heirs+1]={hf=hf,unit=u.id,name=dfhack.df2utf(dfhack.units.getReadableName(u)),no_demands=at[i].easy,soldier=u.military.squad_id>=0,
     best=best[1] and (best[1][2]..' '..best[1][1]) or 'no skill',second=best[2] and (best[2][2]..' '..best[2][1]) or nil}
   end
  end
 end
 print('LIAISON_RESULT:'..json.encode(out)) return
end
for y=0,h-1 do local s=row(y)
 local yes,no=s:find('I have some recommendations',1,true),s:find("we'd rather maintain our distance",1,true)
 if yes then out.question='barony' if p.answer=='accept' then press(yes+4,y) out.answer=p.answer end end
 if no then out.question='barony' if p.answer=='decline' then press(no+4,y) out.answer=p.answer end end
end
if out.question then print('LIAISON_RESULT:'..json.encode(out)) return end
for y=0,h-1 do
 local line={} for x=0,w-1 do local t=dfhack.screen.readTile(x,y) local c=t and t.ch or 32 line[#line+1]=(c>=32 and c<127) and string.char(c) or ' ' end
 local s=table.concat(line) local t=s:gsub('%s+$','')
 if #t>0 and #out.rows<60 then out.rows[#out.rows+1]=y..':'..t:gsub('^%s+','') end
 for _,word in ipairs({'Done','Okay','Continue','Confirm','Farewell'}) do
  local a,b=s:find('%f[%a]'..word..'%f[%A]') if a then hit={x=math.floor((a+b-2)/2),y=y,word=word} end   -- the lowest one
 end
end
if hit and p.act then
 local gps=df.global.gps local mx,my=gps.mouse_x,gps.mouse_y
 gps.mouse_x=hit.x gps.mouse_y=hit.y
 gui.simulateInput(dfhack.gui.getDFViewscreen(true),{_MOUSE_L=true})
 gps.mouse_x=mx gps.mouse_y=my out.clicked=hit.word
end
print('LIAISON_RESULT:'..json.encode(out))
