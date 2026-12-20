-- Unstick the game (0.98.0): called by the watchdog when game time has stood still.
-- Closes what can stop the clock (the trade screen, a building sheet, any other
-- open panel of the interface, an unanswered DFHack question, a popup), and
-- resumes time unless the overseer holds the pause on purpose. Says what it did.
local json=require('json')
local out={acted={},focus=table.concat(dfhack.gui.getCurFocus(true),' '),paused=df.global.pause_state,
 tick=df.global.cur_year_tick}
local gui=require('gui')
if out.focus:find('dfhack/lua/MessageBox',1,true) then
 gui.simulateInput(dfhack.gui.getCurViewscreen(true),'LEAVESCREEN');table.insert(out.acted,'cancelled a DFHack question')
end
local mi=df.global.game.main_interface
for _,name in ipairs({'trade','view_sheets','diplomacy','petitions','info','assign_trade','hospital','job_details','stockpile','custom_stockpile','squad_equipment'}) do
 local ok,panel=pcall(function() return mi[name] end)
 if ok and panel then
  local ok2,open=pcall(function() return panel.open end)
  if ok2 and open then pcall(function() panel.open=false end);table.insert(out.acted,'closed the '..name..' panel') end
 end
end
if not rawget(_G,'claude_pause_hold') then
 if df.global.pause_state then df.global.pause_state=false;table.insert(out.acted,'resumed time') end
else
 table.insert(out.acted,'the overseer holds the pause on purpose')
end
out.after=table.concat(dfhack.gui.getCurFocus(true),' ')
print('UNSTALL_RESULT:'..json.encode(out))
