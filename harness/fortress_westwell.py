"""The west well house (0.100.79; owner approved it on the layout page, 2026-12-11 08:06; plan of
2026-12-10 22:31, in the project doc claude/layout-plan.md).

Halfway from the gate to the map's western edge (x48-54, y91-95): a stone-block house on the ground
with the stair down outside a 3x3 well room on level 141; beneath the room a 3x3 chamber three floors
deep (140 dry, 139 the shallow aquifer, 138), dug a floor at a time by channelling from above, the line
furthest from the stair first, then the middle, then the nearest; two wells stacked on one shaft; and
the well room smoothed, then engraved, once the lower well works. `welldig.lua` carries out one phase
at a time and says when the game shows it done.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'welldig.lua').read_text(encoding='utf-8')
PACE = 400
PHANTOMSTANDARD_SITE = 2190
PHASES = ['surface', 'dry', 'aq_49', 'aq_50', 'aq_51', 'stair_down', 'deep_49', 'deep_50', 'deep_51',
          'shaft', 'wells', 'smooth', 'engrave', 'done']
WORDS = {'surface': 'the well house walls and the stair down', 'dry': 'the dry chamber on level 140',
         'aq_49': 'the far line of the aquifer floor', 'aq_50': 'the middle line of the aquifer floor',
         'aq_51': 'the near line of the aquifer floor', 'stair_down': 'the stair down to level 138',
         'deep_49': 'the far line of the bottom floor', 'deep_50': 'the middle line of the bottom floor',
         'deep_51': 'the near line of the bottom floor', 'shaft': 'the well shaft', 'wells': 'the two wells',
         'smooth': 'smoothing the well room', 'engrave': 'engraving the well room'}


def run(steward, snapshot, phase, act, started=False):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'phase': phase, 'act': act, 'started': started}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'WELLDIG_RESULT:' not in output:
        raise RuntimeError('No well-dig receipt')
    return json.JSONDecoder().raw_decode(output.split('WELLDIG_RESULT:', 1)[1].lstrip())[0]


def step(controller, snapshot):
    # Phantomstandard's map only (0.100.87): on Raptorpicks it planned 21 walls in the sky at these
    # coordinates. Other forts build fortress_wellhouse's well house.
    # 0.100.98: Safetytrumpets was founded on Phantomstandard's own site (2190), so the fort's name is checked too.
    from fortress_rules import fort_name
    if snapshot.get('site') != PHANTOMSTANDARD_SITE or fort_name() != 'Phantomstandard':
        return None
    memory = controller.a.setdefault('skills', {}).setdefault('westwell', {})
    phase = memory.get('phase') or PHASES[0]
    if phase == 'done' or idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, PACE):
        return None
    try:
        result = run(controller.steward, snapshot, phase, True, bool(memory.get('started')))
    except Exception as exc:
        controller.loop.event('westwell_failed', phase=phase, error=str(exc)[:300])
        return None
    memory['water'] = result.get('water')
    if result.get('waiting'):
        memory['waiting'] = result['waiting']
    if phase == 'engrave' and not memory.get('started'):
        memory['started'] = True
    if not result.get('done'):
        controller.loop.save()
        return None
    nxt = PHASES[PHASES.index(phase) + 1]
    memory['phase'] = nxt
    memory['started'] = False
    controller.loop.event('westwell_phase', done=phase, next=nxt, water=result.get('water'))
    controller.loop.save()
    if nxt == 'done':
        return 'West well house: finished, its well room engraved.'
    return 'West well house: %s done; next, %s.' % (WORDS[phase], WORDS[nxt])
