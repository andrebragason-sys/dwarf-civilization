"""The surface gatehouse (0.100.180): defence plan step 3 (claude/defence-plan.md), approved by the owner 2026-12-16
22:25 ("the wagon drawbridge should be open in general").

Once a game day `gatehouse.lua` walls the courtyard round the depot, the farm plots and every way down on the gate's
level, with a 3-wide drawbridge for wagons (lowered: with no lever a drawbridge stays down) and a door for those on
foot, and finishes what the day before could not (a wall waits for its builder; a new sapling gets a wall planned over
it). The courtyard is worked out once and kept.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'gatehouse.lua').read_text(encoding='utf-8')
DAY = 1200
# Brassvessels' courtyard as first laid out by hand on 2026-12-17 01:12 (85 walls, the drawbridge and the door placed).
SEEDS = {2192: {'rect': {'x1': 83, 'y1': 88, 'x2': 107, 'y2': 111, 'z': 151}, 'wagon': {'x': 83, 'y1': 96, 'y2': 98},
                'foot': {'x': 93, 'y': 111}, 'lever': {'x': 89, 'y': 93, 'z': 150}}}
CLEAR = 600   # 0.100.181: the drawbridge comes down only after half a day without a threat (the threat flickered).


def run(steward, snapshot, act, layout, gate):
    from fortress_autonomy import lua_string
    payload = dict(layout or {}, save=snapshot['save'], site=snapshot['site'], act=act, gate=gate)
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'GATEHOUSE_RESULT:' not in output:
        raise RuntimeError('No gatehouse receipt')
    result = json.JSONDecoder().raw_decode(output.split('GATEHOUSE_RESULT:', 1)[1].lstrip())[0]
    if result.get('blocked') == {}:
        result['blocked'] = []
    return result


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('gatehouse', {})
    if idle(controller):
        return None
    gate = (skills.get('rooms') or {}).get('gate')
    if not gate:
        return None
    now = game_now(snapshot)
    # 0.100.181: the drawbridge up under threat, down again once the threat has been gone for half a day.
    threat = (skills.get('defence') or {}).get('status') == 'under_threat'
    if threat:
        memory['threat_at'] = now
    raise_it = threat or (memory.get('threat_at') is not None and 0 <= now - memory['threat_at'] < CLEAR)
    changed = raise_it != memory.get('raise', False)
    if not due(memory, now, DAY) and not changed:
        return None
    memory['checked_at'] = now
    layout = dict(memory.get('layout') or SEEDS.get(snapshot.get('site')) or {})
    seed = SEEDS.get(snapshot.get('site')) or {}
    if 'lever' not in layout and seed.get('lever'):
        layout['lever'] = seed['lever']
    try:
        result = run(controller.steward, snapshot, True, dict(layout, **({'raise': raise_it} if layout.get('lever') else {})), gate)
    except Exception as exc:
        controller.loop.event('gatehouse_failed', error=str(exc)[:300])
        return None
    memory['layout'] = dict({k: result.get(k) for k in ('rect', 'wagon', 'foot')}, lever=layout.get('lever'))
    if result.get('lever') == 'linked':
        memory['raise'] = raise_it
    before = memory.get('last') or {}
    memory['last'] = {k: result.get(k) for k in ('walls', 'planned', 'waiting', 'bridge', 'door', 'blocked', 'cliffs', 'lever', 'raised')}
    controller.loop.save()
    if result.get('pull'):
        controller.loop.event('drawbridge_lever_pulled', to=result['pull'])
        return ('Defence: a dwarf is sent to raise the wagon drawbridge; the courtyard is shut.' if result['pull'] == 'raise'
                else 'Defence: the threat is gone; the wagon drawbridge is lowered again.')
    if result.get('planned') or (result.get('bridge') == 'built' and before.get('bridge') != 'built'):
        controller.loop.event('gatehouse_progress', **memory['last'])
        if result.get('planned'):
            return 'Defence: %d more stretches of the courtyard wall are planned round the depot and the stairs.' % result['planned']
        return 'Defence: the wagon drawbridge of the courtyard is built, and stands open.'
    return None
