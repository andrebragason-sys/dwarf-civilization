"""Rooms walled in (0.100.339; owner 2026-12-21 19:14: "Offices and rooms with zones inside need to be enclosed (walled
aside from doors and windows)").

Once a game day lua/enclose.lua looks round every office, bedroom and dining room zone (two tiles or more each way) and
closes what is open as a player would: a door in a doorway (or wherever the room would otherwise have no way in), a wall
on a gap that leads nowhere; a side whose ring runs on as a corridor is left open, since a wall would cut the way. At most
twenty walls and doors are planned a pass; buildingplan builds them from what is in store. The audit at 19:15 found 42
rooms open: 33 doorways without doors and 18 gaps, most of them in the older bedrooms.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'enclose.lua').read_text(encoding='utf-8')
EVERY = 1200
MOST = 20


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('enclose', {})
    if idle(controller) or not due(memory, game_now(snapshot), EVERY):
        return None
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': not getattr(controller, 'dry_run', False),
               'most': MOST}
    try:
        output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n'
                                         + SOURCE)
        result = json.JSONDecoder().raw_decode(output.split('ENCLOSE_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('enclose_failed', error=str(exc)[:300])
        return None
    memory['last'] = {k: result.get(k) for k in ('rooms', 'open', 'walls', 'doors', 'left', 'corridor')}
    controller.loop.save()
    if not (result.get('walls') or result.get('doors')):
        return None
    controller.loop.event('rooms_enclosed', walls=result.get('walls'), doors=result.get('doors'), open=result.get('open'))
    return 'Rooms: %d of %d rooms stood open; %d doors and %d walls planned to close them in.' % (
        result.get('open') or 0, result.get('rooms') or 0, result.get('doors') or 0, result.get('walls') or 0)
