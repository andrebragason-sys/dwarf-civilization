-- The trade screen, driven through DFHack (short pauses are allowed here; the
-- pause watcher closes the screen after 90 seconds whatever happens).
-- `p`: save, site, mode:
--   'scan'   : read-only: which screen is open, and where on screen the words
--              in p.words are (to find buttons, which in v50 are mouse-only);
--   'open'   : show the depot's sheet, then click its "Trade" button;
--   'select' : choose what to buy (want-list, best first) and what to offer
--              (enough value with a margin, ethics respected);
--   'click'  : click a word on screen (p.word), the lowest match: buttons
--              such as the depot's and the trade screen's "Trade";
--   'counter': (0.100.369) the merchant's counter-offer or spoken reply: say what it is, take it when it is fair;
--   'close'  : leave the trade screen.
-- Rules after df-ai: ask only for what our offer can cover; offer 10-25% more
-- than we ask; never offer what the merchants' ethics forbid.
if not dfhack.isMapLoaded() or not dfhack.world.isFortressMode() then error('No fortress loaded') end
if df.global.world.cur_savegame.save_dir~=p.save or df.global.plotinfo.site_id~=p.site then
 error('Different fortress loaded') end
local json=require('json')
local gui=require('gui')
local out={mode=p.mode}
local function emit() print('TRADE_SCREEN_RESULT:'..json.encode(out)) end
local trade=df.global.game.main_interface.trade
out.focus=dfhack.gui.getCurFocus()

-- Words on screen, with the column of their middle.
local function find_words(words)
 local w,h=dfhack.screen.getWindowSize()
 local found={}
 for y=0,h-1 do
  local row={}
  for x=0,w-1 do local pen=dfhack.screen.readTile(x,y);local ch=pen and pen.ch or 32;row[#row+1]=(ch>=32 and ch<127) and string.char(ch) or ' ' end
  local line=table.concat(row)
  for _,word in ipairs(words) do
   local start=1
   while true do
    local a,b=line:find(word,start,true)
    if not a then break end
    table.insert(found,{word=word,x=math.floor((a+b)/2)-1,y=y,line=line:sub(math.max(1,a-12),math.min(#line,b+12))})
    start=b+1
   end
  end
 end
 return found,w,h
end
local function click(x,y)
 local gps=df.global.gps;local mx,my=gps.mouse_x,gps.mouse_y
 gps.mouse_x=x;gps.mouse_y=y
 gui.simulateInput(dfhack.gui.getDFViewscreen(true),{_MOUSE_L=true})
 gps.mouse_x=mx;gps.mouse_y=my
end

if p.mode=='scan' then
 out.words,out.w,out.h=find_words(p.words or {'Trade','Offer','Seize','Request','Okay'})
 out.open=trade.open
 emit() return
end

local depots=df.global.world.buildings.other.TRADE_DEPOT
local depot=(#depots>0) and depots[0] or nil

if p.mode=='open' then
 if trade.open then out.status='already_open' emit() return end
 if not depot then out.status='no_depot' emit() return end
 local vs=df.global.game.main_interface.view_sheets
 vs.open=true;vs.active_sheet=df.view_sheet_type.BUILDING;vs.viewing_bldid=depot.id;vs.active_id=depot.id
 out.status='sheet_shown'
 emit() return
end

if p.mode=='click' then
 -- Click the word p.word inside the rows p.rows (from a scan), once.
 local found=find_words({p.word})
 local hits={}
 for _,f in ipairs(found) do if (not p.min_y or f.y>=p.min_y) and f.line:find(p.word,1,true) then table.insert(hits,f) end end
 out.hits=hits
 if #hits==0 then out.status='not_found' emit() return end
 local pick=hits[#hits]  -- Buttons sit below titles: the lowest match.
 -- 0.100.402: but a button says the word alone. Hallcages' second caravan stood at the depot while the sheet listed the
 -- broker's job "Trade at depot" under the button: that was clicked, twice, and the visit given up.
 for n=#hits,1,-1 do local s=hits[n].line:gsub('^%s+',''):gsub('%s+$','') if s==p.word then pick=hits[n] break end end
 click(pick.x,pick.y)
 out.clicked=pick;out.status='clicked';out.open=trade.open
 emit() return
end

if p.mode=='close' then
 -- A DFHack question left open (e.g. "trade the selected goods?") is cancelled
 -- first; then the trade screen is left.
 local focus=table.concat(out.focus,' ')
 if focus:find('dfhack/lua/MessageBox',1,true) then
  gui.simulateInput(dfhack.gui.getCurViewscreen(true),'LEAVESCREEN')
  out.cancelled_question=true
 elseif trade.open or not focus:find('dwarfmode/Default',1,true) then
  gui.simulateInput(dfhack.gui.getDFViewscreen(true),'LEAVESCREEN')
 end
 -- The key alone left the screen open for 45 minutes once (0.98.0): close it outright.
 if trade.open and not focus:find('dfhack/lua/MessageBox',1,true) then trade.open=false;out.shut=true end
 out.open=trade.open;out.status='closed'
 emit() return
end

if not trade.open or trade.choosing_merchant then out.status='not_open' emit() return end
-- 0.100.369: what the merchant said or asks for, kept with every step, so a refusal is never a riddle again.
pcall(function() out.talk=df.talk_line_type[trade.talkline] or tostring(trade.talkline) end)
out.counter=trade.counter_offer or nil
local common=reqscript('internal/caravan/common')
local mer=trade.mer
local wood_ethics=common.is_tree_lover_caravan(mer)
local animal_ethics=common.is_animal_lover_caravan(mer)
local function value(item) return common.get_perceived_value(item,mer) end
local function ethical(item)
 if wood_ethics and common.has_wood(item) then return false end
 if animal_ethics and item:isAnimalProduct() then return false end
 for _,c in ipairs(dfhack.items.getContainedItems(item)) do if not ethical(c) then return false end end
 return true
end

-- What the fortress wants, best first. Mechanisms and stone come first: the
-- well needs a mechanism and the fort has no stone above the aquifer.
-- 0.100.164: what a waiting strange mood lacks comes first (strangemood.lua keeps those demands in claude_mood_needs);
-- then mood materials the fort cannot make, kept in reserve: yarn cloth, while the fort has none. Zefon Mûrules'
-- possessed mood at Brassvessels waited on one yarn cloth the fort had no wool for, while a caravan with twenty left.
local mood_needs=rawget(_G,'claude_mood_needs') or {}
local yarn_held=0
for _,c in ipairs(df.global.world.items.other.CLOTH) do
 local m=dfhack.matinfo.decode(c)
 if m and m.material and m.material.flags.YARN and not c.flags.trader then yarn_held=yarn_held+1 end
end
-- 0.100.327: cloth and thread for a mood matched by what they are made of (the game's own item test turns down all
-- cloth: 0.100.315 found it in strangemood.lua), so a caravan's yarn is seen to fit a mood that asks for yarn cloth.
local function cloth_fits(ji,item)
 local it=item:getType()
 if it~=ji.item_type or (it~=df.item_type.CLOTH and it~=df.item_type.THREAD) then return false end
 if (ji.min_dimension or -1)>0 and (item.dimension or 0)<ji.min_dimension then return false end
 local m=dfhack.matinfo.decode(item)
 if not m or not m.material then return false end
 local fl=m.material.flags
 if ji.flags2.silk then return fl.SILK==true end
 if ji.flags2.yarn then return fl.YARN==true or (m:getToken() or ''):find(':HAIR$')~=nil end
 if ji.flags2.plant then return m.plant~=nil and not fl.SILK end
 return true
end
local function want_score(item)
 local t=df.item_type[item:getType()]
 for _,ji in ipairs(mood_needs) do
  local ok,fits=pcall(function() return cloth_fits(ji,item) or (dfhack.job.isSuitableItem(ji,item:getType(),item:getSubtype())
   and dfhack.job.isSuitableMaterial(ji,item:getMaterial(),item:getMaterialIndex(),item:getType())) end)
  if ok and fits then return 200 end
 end
 local mi=dfhack.matinfo.decode(item)
 -- Yarn the fort cannot make (no shearable animals): ten pieces kept for moods (the owner's base of ten of every
 -- material, 2026-12-17), and wool thread or raw wool to weave it, while under ten.
 local yarn=mi and mi.material and (mi.material.flags.YARN or (mi:getToken() or ''):find(':HAIR$'))
 if t=='CLOTH' and yarn_held<10 and yarn then return 95 end
 if t=='THREAD' and yarn_held<10 and yarn then return 92 end
 local stone=mi and mi.material and mi.material.flags.IS_STONE
 if t=='TRAPPARTS' then return 100 end
 if t=='BOULDER' and stone then return 90 end
 if t=='BLOCKS' and stone then return 85 end
 if t=='DRINK' then return 80 end
 if t=='BARREL' then  -- A barrel counts for what is in it: drink, not venom or milk.
  for _,c in ipairs(dfhack.items.getContainedItems(item)) do
   if df.item_type[c:getType()]=='DRINK' then return 80 end
  end
 end
 if t=='ANVIL' then return 75 end
 if t=='BAR' then return 70 end
 if t=='WEAPON' or t=='TOOL' then
  local def=dfhack.items.getSubtypeDef(item:getType(),item:getSubtype())
  if def and def.id and (def.id:find('PICK') or def.id:find('AXE')) then return 65 end
 end
 if t=='MEAT' or t=='FISH' or t=='CHEESE' or t=='PLANT' or t=='FOOD' or t=='EGG' then return 60 end
 if t=='SEEDS' then return 55 end
 if t=='CLOTH' or t=='THREAD' or t=='SKIN_TANNED' then return 30 end
 return 0
end
-- 0.100.369: what the fort lacks decides (p.targets, trade_needs.lua); a waiting mood's demand still comes before all.
local lack=p.targets and TN.lack(p.targets,TN.stock()) or nil
local function wish(item)   -- score, kind, how many it brings
 local old=want_score(item)
 if not lack then return old,nil,1 end
 if old>=200 then return old,nil,1 end
 local ok,kind=pcall(TN.kind,item)
 if not ok or not kind or not lack[kind] then return 0 end
 local n=TN.amount(item)
 if #dfhack.items.getContainedItems(item)>0 then n=0 for _,c in ipairs(dfhack.items.getContainedItems(item)) do if TN.kind(c)==kind then n=n+TN.amount(c) end end end
 return p.targets[kind].score,kind,math.max(n,1)
end

if p.mode=='select' then
 local ours,theirs=trade.good[1],trade.good[0]
 -- Our side: everything ethical on offer, cheapest first.
 local offer={}
 -- 0.100.434: furniture the fort has far too much of was carried here to be rid of: it goes first, and all of it.
 local FURNITURE={BED=true,TABLE=true,CHAIR=true,BOX=true,CABINET=true,COFFIN=true,STATUE=true,SLAB=true}
 local total=0
 for i,item in ipairs(ours) do
  trade.goodflag[1][i].selected=false
  -- Our own bins and barrels stay (what is in them is listed by itself), and so does anything of legend.
  local holds=#dfhack.items.getContainedItems(item)>0
  if ethical(item) and not (lack and (holds or item.flags.artifact)) then
   local v=value(item);table.insert(offer,{i=i,v=v,d=TN and TN.density(v,TN.weight(item)) or 0,w=TN and TN.weight(item) or 0,
    first=lack and FURNITURE[df.item_type[item:getType()]] or false,name=dfhack.items.getReadableDescription(item)});total=total+v end
 end
 -- 0.100.369: the lightest, dearest goods first (cheapest first before), so a caravan leaves with little weight.
 table.sort(offer,function(a,b) if a.first~=b.first then return a.first end if lack and a.d~=b.d then return a.d>b.d end return a.v<b.v end)
 -- Their side: wanted goods, best first, while our offer covers them with a margin.
 local wants={}
 for i,item in ipairs(theirs) do
  trade.goodflag[0][i].selected=false
  local s,kind,n=wish(item)
  if s>0 then table.insert(wants,{i=i,s=s,kind=kind,n=n,v=value(item),name=dfhack.items.getReadableDescription(item)}) end
 end
 table.sort(wants,function(a,b) if a.s~=b.s then return a.s>b.s end return a.v<b.v end)
 local MARGIN=tonumber(p.margin) or 1.15
 local asked=0;out.bought={};out.kinds={}
 -- A container and what is in it are both listed: the container brings its contents, so its kind is counted once.
 for _,w in ipairs(wants) do
  local open=not w.kind or (lack[w.kind] or 0)>0
  if open and (asked+w.v)*MARGIN<=total then
   if w.kind then lack[w.kind]=lack[w.kind]-w.n;out.kinds[w.kind]=(out.kinds[w.kind] or 0)+w.n end
   trade.goodflag[0][w.i].selected=true;asked=asked+w.v
   table.insert(out.bought,{name=w.name,value=w.v})
  end
 end
 local offered=0;out.offered=0;out.offer_weight=0;out.sold={}
 for _,o in ipairs(offer) do
  if offered>=asked*MARGIN and not (o.first and asked>0) then break end
  trade.goodflag[1][o.i].selected=true;offered=offered+o.v;out.offered=out.offered+1
  out.offer_weight=out.offer_weight+o.w;if #out.sold<12 then table.insert(out.sold,{name=o.name,value=o.v}) end
 end
 out.asked,out.offer_value,out.available=asked,offered,total
 out.ethics={wood=wood_ethics,animals=animal_ethics}
 out.status=(#out.bought>0) and 'selected' or 'nothing_to_buy'
 emit() return
end
if p.mode=='confirm' then
 -- DFHack's confirm tool asks "Are you sure you want to trade the selected goods?":
 -- answer yes, only for that question.
 local found=find_words({'trade the selected'})
 if #found>0 then gui.simulateInput(dfhack.gui.getCurViewscreen(true),'SELECT');out.status='confirmed'
 else out.status='no_question' end
 emit() return
end

if p.mode=='outcome' then
 -- Did the merchants accept? Our offered goods leave our list when they do.
 local n=0 for _ in ipairs(trade.good[1]) do n=n+1 end
 out.ours=n
 local said=find_words({"can't fathom",'not interested','insult','reconsider','pleasure','good doing business','deal'})
 out.reply={} for _,w in ipairs(said) do table.insert(out.reply,w.line) end
 emit() return
end

if p.mode=='counter' then
 local w,h=dfhack.screen.getWindowSize() out.rows={}
 for y=0,h-1 do local line={} for x=0,w-1 do local t=dfhack.screen.readTile(x,y) local c=t and t.ch or 32 line[#line+1]=(c>=32 and c<127) and string.char(c) or ' ' end
  local s=table.concat(line):gsub('%s+$',''):gsub('^%s+','') if #s>0 and #out.rows<70 then table.insert(out.rows,y..':'..s) end end
 if not trade.counter_offer then out.status='no_counter' emit() return end
 local extra=0 out.asks={}
 for _,item in ipairs(trade.counter_offer_item) do extra=extra+value(item);table.insert(out.asks,dfhack.items.getReadableDescription(item)) end
 out.extra=extra
 if extra>(tonumber(p.limit) or 0) then out.status='too_dear' emit() return end
 for _,word in ipairs({'Accept','Agree','Okay'}) do
  local found=find_words({word})
  if #found>0 then local f=found[#found] click(f.x,f.y) out.clicked=f out.status='accepted' emit() return end
 end
 out.status='button_unknown'   -- the rows above are written to trade-screens.jsonl to learn it from
 emit() return
end

if p.mode=='reduce' then
 -- Ask for less: drop the least wanted of the goods asked for (the most
 -- valuable among equals), so the offer covers the rest with more margin.
 local worst,wi,wv
 for i,item in ipairs(trade.good[0]) do
  if trade.goodflag[0][i].selected then
   local s,v=(wish(item)),value(item)
   if lack then s=math.max(s,want_score(item)) end
   if not worst or s<worst or (s==worst and v>wv) then worst,wi,wv=s,i,v end
  end
 end
 if wi then
  trade.goodflag[0][wi].selected=false
  out.dropped=dfhack.items.getReadableDescription(trade.good[0][wi]);out.status='reduced'
 else out.status='nothing_left' end
 emit() return
end
out.status='unknown_mode'
emit()
