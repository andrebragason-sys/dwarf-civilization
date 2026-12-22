-- The outpost liaison's meeting (0.100.369): ask for what the fort lacks. Needs trade_needs.lua before it.
-- On the page of requests each kind of goods has a priority of 0 to 4, as the player's clicks set it; the kinds the fort lacks
-- get 4 or 2. Every page is then passed on by the button it shows. `p`: save, site, targets, act.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then error('Different fortress loaded') end
local json=require('json') local gui=require('gui')
local d=df.global.game.main_interface.diplomacy
local out={open=d.open}
if not d.open then print('LIAISON_RESULT:'..json.encode(out)) return end
local ASK={steel={'MetalBars'},iron={'MetalBars'},metal={'MetalBars'},flux={'Stone'},gypsum={'Stone','Powders'},stone={'Stone'},clay={'Clay'},
 sand={'Sand'},yarn={'ClothYarn','ThreadYarn'},wool_animal={'Pets'},steel_arms={'Bodywear','Weapons'},drink={'Drinks'},food={'Meat','Plants'},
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
