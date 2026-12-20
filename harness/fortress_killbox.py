"""The killbox lane (0.100.188): defence plan step 4 (claude/defence-plan.md), approved 2026-12-16 22:25 ("both").

Once a game day `killbox.lua` keeps a walled 1-wide lane running south from the courtyard's foot door, cage traps down
it (prisoners for the Moot) and weapon traps after them once trap parts are to hand, and a tower beside it entered from
the courtyard, its wall on the lane of fortifications for marksdwarves. A second door in the courtyard wall that opened
onto a drop is walled. Brassvessels' lane was laid out on 2026-12-17 05:27.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'killbox.lua').read_text(encoding='utf-8')
ARCHERS = (ROOT / 'lua' / 'archers.lua').read_text(encoding='utf-8')  # 0.100.189: one squad with crossbows mans the tower
ARCHERY = (ROOT / 'lua' / 'archery.lua').read_text(encoding='utf-8')  # 0.100.200: and trains at an archery range
# The archers' range (0.100.200): Brassvessels' first quarry, a 7x7 room beside the masons on z143, dug out at 16:00.
# 0.100.201: off. Dwarf Fortress crashed "while saving buildings" at the first save after this range's zone was made
# and given to the squad (16:39 -> crash 16:48). Until the cause is known no range is made or assigned.
RANGES = {}
RANGE_ENABLED = False
DAY = 1200
SEEDS = {2192: {'lane': {'x': 91, 'y1': 112, 'y2': 126, 'z': 151}, 'tower': {'x1': 87, 'y1': 112, 'x2': 89, 'y2': 116},
                'shut': {'x': 93, 'y': 111}, 'cages': 8}}


def lua(steward, source, payload, marker):
    from fortress_autonomy import lua_string
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + source)
    if marker not in output:
        raise RuntimeError('No receipt: ' + marker)
    return json.JSONDecoder().raw_decode(output.split(marker, 1)[1].lstrip())[0]


def post(layout):
    """The tower's middle, where the archers stand."""
    t = layout.get('tower')
    if not t:
        return None
    return {'x': (t['x1'] + t['x2']) // 2, 'y': (t['y1'] + t['y2']) // 2, 'z': layout['lane']['z']}


def run(steward, snapshot, layout):
    payload = dict(layout, save=snapshot['save'], site=snapshot['site'], act=True)
    return lua(steward, SOURCE, payload, 'KILLBOX_RESULT:')


def archers(steward, snapshot, layout, squad, exclude=()):
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': True, 'squad': squad, 'post': post(layout),
               'exclude': list(exclude)}
    return lua(steward, ARCHERS, payload, 'ARCHERS_RESULT:')


ARCHER_SHARE = 3   # 0.100.269 (owner, 2026-12-19): one fighting squad in three bears crossbows, never fewer than one.


def archer_squads(skills):
    """How many archer squads the fort keeps: one for every three fighting squads, at least one."""
    listed = ((skills.get('defence') or {}).get('last') or {}).get('squads')
    fighting = [s for s in listed if isinstance(s, dict) and not s.get('volunteers')] if isinstance(listed, list) else []
    return max(1, len(fighting) // ARCHER_SHARE)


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
    try:
        bows = archers(controller.steward, snapshot, layout, memory.get('archers'))
    except Exception as exc:
        controller.loop.event('archers_failed', error=str(exc)[:300])
        bows = {}
    if bows.get('squad') is not None:
        if bows.get('changed') or memory.get('archers') != bows['squad']:
            controller.loop.event('archers_armed', **bows)
        memory['archers'] = bows['squad']
        # Further archer squads as the fort grows (0.100.269).
        extra = [s for s in (memory.get('archers_extra') or []) if s != bows['squad']]
        want = archer_squads(skills) - 1
        kept = []
        for sq in extra[:max(0, want)] + [None] * max(0, want - len(extra)):
            try:
                more = archers(controller.steward, snapshot, layout, sq, exclude=[bows['squad']] + kept)
            except Exception as exc:
                controller.loop.event('archers_failed', error=str(exc)[:300])
                break
            if more.get('squad') is None:
                break
            if more.get('changed'):
                controller.loop.event('archers_armed', **more)
            kept.append(more['squad'])
        memory['archers_extra'] = kept
        rng = (memory.get('range') or RANGES.get(snapshot.get('site'))) if RANGE_ENABLED else None
        # 0.100.305: run every pass, with or without a range of our own, so every range in the fort shoots at its targets.
        try:
            payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': True, 'squad': bows['squad'],
                       'shoot_from': 'north', 'targets': 3}
            if rng:
                payload['range'] = rng
            rr = lua(controller.steward, ARCHERY, payload, 'ARCHERY_RESULT:')
            if rng:
                memory['range'] = rng
            if rr.get('zone_made') or rr.get('planned'):
                controller.loop.event('archery_range', **rr)
            if rr.get('turned') and rr['turned'] != {}:
                controller.loop.event('archery_turned', turned=rr['turned'])
        except Exception as exc:
            controller.loop.event('archery_failed', error=str(exc)[:300])
    before = memory.get('last') or {}
    memory['last'] = result
    controller.loop.save()
    if result.get('planned') or result.get('weapon_traps', 0) > before.get('weapon_traps', 0):
        controller.loop.event('killbox_progress', **result)
        return 'Defence: the killbox lane south of the courtyard: %d walls more planned, %d cage traps, %d weapon traps.' % (
            result.get('planned', 0), result.get('cages', 0), result.get('weapon_traps', 0))
    return None
