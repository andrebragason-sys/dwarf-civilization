"""The well house (0.100.87; owner 2026-12-13: "ollama seems stuck on making a well, teach how to make one
so that it is successful, use the plan we were working on, but make sure the staircase is on the opposite
side from the entrance, this has to created starting from the well room being at least one level above
the aquifer, and make sure to build a tunnel/hallways with stairs if needed that lead to the inside of the
fort (it should not be starting from outside)").

The plan of 2026-12-10 22:31 (the west well house, claude/layout-plan.md), laid out from any fort's own
core and aquifer:
- The way in starts inside: from the main level's far office corridor (corridor D, behind the officers'
  offices) a passage to a stair down to the well level, then a hallway to the well room's door.
- The well room: three by three, on the level just above the aquifer's top (never in it).
- The dig stair: outside the room, on the side opposite the door.
- Below the room, three floors (the aquifer's levels and the one beneath), each dug a line at a time:
  the line furthest from the stair, then the middle, then the nearest. The first floor is dug from the
  stair; the next two are channelled from the floor above, the stair going down a floor before each.
- Then the well shaft under the far line's middle, the well, and once it works the room is smoothed,
  then engraved.
wellhouse.lua carries out one phase at a time and says when the game shows it done.
"""
import json
import re

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'wellhouse.lua').read_text(encoding='utf-8')
PACE = 400
PLAN_VERSION = 2
# 0.100.88: as the west well house was dug. The room stands two levels above the aquifer's top where the
# fort allows (one at least): the level under it is dry and dug out whole from the stair; the aquifer's
# floors are then channelled from the floor above, a line at a time, the diggers standing on the lines
# not yet channelled. 0.100.87 dug the aquifer floor straight under the room line by line from the
# stair, the far line first: the far line was out of reach behind the other two, and it never began.
PHASES = ['access', 'room', 'dry', 'aq_0', 'aq_1', 'aq_2', 'stair_down', 'deep_0', 'deep_1', 'deep_2',
          'shaft', 'well', 'smooth', 'engrave', 'done']
LINE = ('far', 'middle', 'near')


def words(phase, plan):
    if phase.startswith(('aq_', 'deep_')):
        k = int(phase[-1])
        level = plan['W'] - (2 if phase.startswith('aq_') else 3)
        return 'the %s line of the floor on level %d' % (LINE[k], level)
    return {'access': 'the way in from the fort', 'room': 'the well room and its stair',
            'dry': 'the dry chamber on level %d' % (plan['W'] - 1), 'stair_down': 'the stair down to the bottom floor',
            'shaft': 'the well shaft', 'well': 'the well', 'smooth': 'smoothing the well room',
            'engrave': 'engraving the well room', 'done': 'nothing'}[phase]


def aquifer_top(quarry_plan):
    sealed = quarry_plan.get('sealed') or []
    found = [int(n) for n in re.findall(r'aquifer at level (\d+)', ' '.join(quarry_plan.get('log') or []))]
    levels = list(sealed) + found
    return max(levels) if levels else None


def plan_for(skills):
    """The well house in map coordinates, or None (no core plan yet, or no aquifer found)."""
    core = (skills.get('core') or {}).get('plan') or {}
    quarry = (skills.get('quarry') or {}).get('plan') or {}
    if not core.get('start') or not core.get('dir'):
        return None
    top = aquifer_top(quarry)
    if top is None:
        return None
    s, (fx, fy) = core['start'], core['dir']
    sx, sy = fy, fx
    main = core.get('z') or s['z'] - 1
    W = min(main, top + 2)  # Two above the aquifer where the fort allows: a dry chamber beneath the room.
    if W < top + 1:
        return None

    def at(row, col, z, **more):
        return dict({'x': s['x'] + fx * row + sx * col, 'y': s['y'] + fy * row + sy * col, 'z': z}, **more)

    def tiles(r1, r2, c1, c2, z):
        return [at(r, c, z) for r in range(min(r1, r2), max(r1, r2) + 1) for c in range(min(c1, c2), max(c1, c2) + 1)]

    # The main level's way to corridor D (as the officers' offices lay it out), then on to the house.
    if ((skills.get('rooms') or {}).get('wing') or 1) == 2:  # The wing by the owner's rules (0.100.90).
        R, c0 = -26, 15
        way = tiles(-3, -1, -29, 29, main) + tiles(-16, -4, 11, 13, main) + tiles(-11, -9, -29, 29, main) + \
            tiles(-19, -17, -13, 19, main) + tiles(-24, -20, 11, 13, main) + tiles(-27, -25, -13, 13, main) + \
            tiles(-26, -26, 14, 14, main)
    else:
        R, c0 = -16, 11
        way = tiles(-1, -1, -9, 9, main) + tiles(-4, -2, 0, 0, main) + tiles(-5, -5, -9, 9, main) + \
            tiles(-9, -6, 0, 0, main) + tiles(-10, -10, -9, 9, main) + tiles(-15, -11, 0, 0, main) + \
            tiles(-16, -16, -9, 10, main)
    if main > W:
        way += [at(R, c0, main, dig='DownStair')] + \
            [at(R, c0, z, dig='UpDownStair') for z in range(main - 1, W, -1)] + [at(R, c0, W, dig='UpStair')]
    else:
        way.append(at(R, c0, main))
    hall = tiles(R, R, c0 + 1, c0 + 4, W)
    door = at(R, c0 + 5, W)
    room = tiles(R - 1, R + 1, c0 + 6, c0 + 8, W)  # Two clear of the kitchen's corner: no way through diagonally.
    stair = at(R, c0 + 9, W)  # Opposite the door.
    lines = [[at(r, c, 0) for r in (R - 1, R, R + 1)] for c in (c0 + 6, c0 + 7, c0 + 8)]  # Far (from the stair), middle, near.
    return {'v': PLAN_VERSION, 'W': W, 'main': main, 'aquifer_top': top,
            'access': way + hall + [door], 'door': door, 'room': room,
            'stair': {'x': stair['x'], 'y': stair['y']}, 'lines': [[{'x': t['x'], 'y': t['y']} for t in l] for l in lines],
            'well': {'x': lines[0][1]['x'], 'y': lines[0][1]['y']}, 'ring': tiles(R - 2, R + 2, c0 + 5, c0 + 9, W)}


def run(steward, snapshot, plan, phase, act, started=False):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'phase': phase, 'act': act, 'started': started,
               'plan': plan}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'WELLHOUSE_RESULT:' not in output:
        raise RuntimeError('No well-house receipt')
    return json.JSONDecoder().raw_decode(output.split('WELLHOUSE_RESULT:', 1)[1].lstrip())[0]


def active(skills):
    """True while the well house is being built (the older well rule stands down)."""
    memory = skills.get('wellhouse') or {}
    return bool(memory.get('plan')) and memory.get('phase') != 'done'


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('wellhouse', {})
    if memory.get('phase') == 'done' or idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, PACE):
        return None
    if memory.get('plan') and memory['plan'].get('v') != PLAN_VERSION:
        memory.pop('plan')  # Planned the 0.100.87 way: planned again (what is dug already counts).
    if not memory.get('plan'):
        plan = plan_for(skills)
        if plan is None:
            return None
        memory.update(plan=plan, phase=PHASES[0], started=False)
        controller.loop.event('wellhouse_planned', level=plan['W'], aquifer_top=plan['aquifer_top'], main=plan['main'])
        controller.loop.save()
        return ('Well house: planned from inside the fort, the well room on level %d above the aquifer '
                '(its top on level %d), with its stair opposite the door.' % (plan['W'], plan['aquifer_top']))
    plan, phase = memory['plan'], memory['phase']
    try:
        result = run(controller.steward, snapshot, plan, phase, not controller.dry_run, bool(memory.get('started')))
    except Exception as exc:
        controller.loop.event('wellhouse_failed', phase=phase, error=str(exc)[:300])
        return None
    memory['water'] = result.get('water')
    memory['waiting'] = result.get('waiting') or []
    if phase == 'engrave' and not memory.get('started'):
        memory['started'] = True
    if not result.get('done'):
        controller.loop.save()
        return None
    nxt = PHASES[PHASES.index(phase) + 1]
    memory['phase'], memory['started'] = nxt, False
    controller.loop.event('wellhouse_phase', done=phase, next=nxt, water=result.get('water'))
    controller.loop.save()
    if nxt == 'done':
        return 'Well house: finished, its well room engraved.'
    return 'Well house: %s done; next, %s.' % (words(phase, plan), words(nxt, plan))
