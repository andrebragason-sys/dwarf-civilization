"""The killbox lane (0.100.188): defence plan step 4 (claude/defence-plan.md), approved 2026-12-16 22:25 ("both").

Once a game day `killbox.lua` keeps a walled 1-wide lane running south from the courtyard's foot door, cage traps down
it (prisoners for the Moot) and weapon traps after them once trap parts are to hand, and a tower beside it entered from
the courtyard, its wall on the lane of fortifications for marksdwarves. A second door in the courtyard wall that opened
onto a drop is walled. Brassvessels' lane was laid out on 2026-12-17 05:27.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'killbox.lua').read_text(encoding='utf-8')
DAY = 1200
SEEDS = {2192: {'lane': {'x': 91, 'y1': 112, 'y2': 126, 'z': 151}, 'tower': {'x1': 87, 'y1': 112, 'x2': 89, 'y2': 116},
                'shut': {'x': 93, 'y': 111}, 'cages': 8}}


def run(steward, snapshot, layout):
    from fortress_autonomy import lua_string
    payload = dict(layout, save=snapshot['save'], site=snapshot['site'], act=True)
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'KILLBOX_RESULT:' not in output:
        raise RuntimeError('No killbox receipt')
    return json.JSONDecoder().raw_decode(output.split('KILLBOX_RESULT:', 1)[1].lstrip())[0]


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('killbox', {})
    layout = memory.get('layout') or SEEDS.get(snapshot.get('site'))
    if idle(controller) or not layout or not due(memory, game_now(snapshot), DAY):
        return None
    try:
        result = run(controller.steward, snapshot, layout)
    except Exception as exc:
        controller.loop.event('killbox_failed', error=str(exc)[:300])
        return None
    memory['layout'] = layout
    before = memory.get('last') or {}
    memory['last'] = result
    controller.loop.save()
    if result.get('planned') or result.get('weapon_traps', 0) > before.get('weapon_traps', 0):
        controller.loop.event('killbox_progress', **result)
        return 'Defence: the killbox lane south of the courtyard: %d walls more planned, %d cage traps, %d weapon traps.' % (
            result.get('planned', 0), result.get('cages', 0), result.get('weapon_traps', 0))
    return None
