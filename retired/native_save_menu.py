"""Observed-label save setup controls, separate from Ollama gameplay actions."""
import json
from fortress_autonomy import lua_string

READ = '''local r={focus=dfhack.gui.getCurFocus(),loaded=dfhack.isMapLoaded(),lines={}};
local w,h=dfhack.screen.getWindowSize();
for y=0,h-1 do local row='';for x=0,w-1 do local pen=dfhack.screen.readTile(x,y);local ch=pen and pen.ch or 32;
row=row..(ch>=32 and ch<=255 and string.char(ch) or ' ')end;
if row:match('%S') then table.insert(r.lines,{y=y,text=dfhack.df2utf(row:gsub('%s+$',''))})end end;
'''


def inspect(steward):
    return json.loads(steward._run('lua', READ + "print(require('json').encode(r))"))


def click_save_label(steward, label):
    if label not in {'Save and continue playing', 'Save and return to title menu', 'Save to new timeline', 'Cancel'}:
        raise ValueError('Unsupported save setup selection')
    source = READ + '\nlocal label=' + lua_string(label) + ''';
assert(df.global.pause_state and #r.focus==1 and r.focus[1]=='dwarfmode/Options');
local target;local count=0;
for _,row in ipairs(r.lines) do if row.text:match('^%s*(.-)%s*$')==label then
 local start=row.text:find(label,1,true);target={x=start-1+math.floor(#label/2),y=row.y};count=count+1 end end;
assert(count==1,'Expected unique visible save option');
local x,y=df.global.gps.mouse_x,df.global.gps.mouse_y;
df.global.gps.mouse_x=target.x;df.global.gps.mouse_y=target.y;
require('gui').simulateInput(dfhack.gui.getDFViewscreen(true),{_MOUSE_L=true});
df.global.gps.mouse_x=x;df.global.gps.mouse_y=y;
'''
    steward._run('lua', source)
