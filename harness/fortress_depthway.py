"""The way down to the depths (0.100.459; the owner, 2026-12-23 09:18: "If we have 4 full squads at least 75% kitted out, keep access
to the depths open"). The hatch follows the squads' strength (lua/defence.lua, `depths_open`); this builds the last steps from the
fort's lowest stair to the cavern's ground, one a look, while it is open and no foe stands near the foot."""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'depthway.lua').read_text(encoding='utf-8')
EVERY = 600


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('depthway', {})
    at = (skills.get('rooms') or {}).get('mine_seal_at')
    if idle(controller) or not at or not ((skills.get('defence') or {}).get('last') or {}).get('depths_open'):
        return None
    if memory.get('status') == 'built' or not due(memory, game_now(snapshot), EVERY):
        return None
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'at': at, 'act': not getattr(controller, 'dry_run', False)}
    try:
        output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
        result = json.JSONDecoder().raw_decode(output.split('DEPTHWAY_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('depthway_failed', error=str(exc)[:300])
        return None
    before, memory['status'], memory['last'] = memory.get('status'), result.get('status'), result
    controller.loop.save()
    if result.get('status') == 'built' and before != 'built':
        controller.loop.event('depthway_built', foot=result.get('foot'))
        return 'A stair now reaches the floor of the cavern.'
    if result.get('status') == 'placed':
        controller.loop.event('depthway_step', level=result.get('top'), left=result.get('left'))
    return None
