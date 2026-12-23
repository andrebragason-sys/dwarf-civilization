"""Treasures on show (0.100.469).

A guild or a faith that was promised a hall counts the promise as kept only when the hall is worth 2,000, and as broken after a year.
Hallcages built every one, smoothed and engraved, and four were worth 960 to 1,790: nineteen dwarves grieved over a broken promise,
while legendary weapons and a statue worth 3,600 lay in the stores beside twenty pedestals nobody had set up.

Once a day lua/display.lua looks at what each promised hall is worth, as its own page shows it, and where it falls short sets up a
fine statue or a pedestal with one of the fort's artifacts on it, one thing at a time in a hall. When every promise is kept, the
artifacts left over go on show in the statue gardens. Books, chests in use and anything worn are left alone.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'display.lua').read_text(encoding='utf-8')
DAY = 1200
GOAL = 2100      # the game asks 2,000 of a temple or guildhall
MOST = 3         # things set up a day


def gardens(skills):
    """The finished statue gardens: [{x, y, z, w, h}]."""
    from fortress_quarter import GARDENS, quarter_of
    rooms = skills.get('rooms') or {}
    plan = (skills.get('quarry') or {}).get('plan') or {}
    ready = [n for n in GARDENS if ((rooms.get('rooms') or {}).get(n) or {}).get('status') == 'done']
    if not (ready and plan.get('start') and rooms.get('quarter_top')):
        return []
    from fortress_rooms import quarter_stair_top
    import fortress_rules
    top = rooms['quarter_top']
    recs = quarter_of(rooms, 0, plan['start'], fortress_rules.MAP_W).records(plan['start'], top, quarter_stair_top(plan, top))
    return [{k: recs[n]['zones'][0][k] for k in ('x', 'y', 'z', 'w', 'h')} for n in ready if n in recs]


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('display', {})
    if idle(controller) or not due(memory, game_now(snapshot), DAY):
        return None
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': True, 'goal': GOAL, 'most': MOST, 'gardens': gardens(skills)}
    try:
        output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
        got = json.JSONDecoder().raw_decode(output.split('DISPLAY_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('display_failed', error=str(exc)[:300])
        return None
    placed = got.get('placed') if isinstance(got.get('placed'), list) else []
    memory['last'] = got
    controller.loop.save()
    if not placed:
        return None
    controller.loop.event('treasure_shown', placed=placed, plain_halls=got.get('poor') or [])
    named = [t['what'].strip() for t in placed if t.get('on') == 'pedestal']
    if named:
        return 'Treasures: %s is put on show.' % ', '.join(named)
    return 'Treasures: %d place%s made ready to show the fort\'s best work.' % (len(placed), '' if len(placed) == 1 else 's')
