"""Looking for the aquifer with trial shafts, and waits that can end (0.100.423; the owner, 2026-12-22 22:44: "is it just me or
has a well not been built in this fort?").

Hallcages' well waited for the mine's stair to find the aquifer on its way down. The mine met a cavern on its first level and
never went deeper, so the wait could not end, and nobody noticed: the watchdog had been told that waiting was fine.

`mine_goes_on` says whether the mine may still find anything. When it may not, and no aquifer is known, lua/probe.lua sinks
one-tile stairs at places spread over the map, one at a time and dug blind, well away from open water and the fort's own ground,
until one shows a wet wall. That shaft becomes the well's own tunnel plan (lua/well.lua opens the first small well over it).
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'probe.lua').read_text(encoding='utf-8')
EVERY = 300                # A quarter of a day: one level is dug in about that.
STUCK = 12 * 1200          # A shaft that has not gone down for twelve days is left.
MOST = 10                  # Places looked at before the fort gives up on this ground.
ABOVE_CAVERN = 3           # Levels kept between a shaft's foot and the cavern the miners met.
ENDED = ('breached', 'flooded', 'skipped')


def mine_goes_on(skills):
    """May the mine's stair still find the aquifer? Not once a level of it has met a cavern or been lost, or all are dug."""
    from fortress_rooms import MINES
    quarry = skills.get('quarry') or {}
    if quarry.get('status') not in ('quarried', 'done') or not (quarry.get('plan') or {}).get('quarry_z'):
        return False
    records = (skills.get('rooms') or {}).get('rooms') or {}
    states = [(records.get(n) or {}).get('status') for n in MINES]
    return not any(s in ENDED for s in states) and any(s != 'done' for s in states)


def looking(skills):
    """Is the search still on: neither found nor given up?"""
    return (skills.get('probe') or {}).get('status') not in ('found', 'none', 'given_up')


def floor_of(skills):
    from fortress_rooms import breached_level, mine_z
    plan = (skills.get('quarry') or {}).get('plan') or {}
    met = breached_level((skills.get('rooms') or {}).get('rooms') or {})
    base = mine_z(plan)
    return max(2, base - (met - 1) + ABOVE_CAVERN - 1) if met and base else 2


def wanted(skills):
    """The mine has looked and found nothing, no well works, and the well has no plan in hand."""
    well = skills.get('well') or {}
    quarry = skills.get('quarry') or {}
    if well.get('status') not in ('waiting_mine', 'searching', 'no_site') or well.get('plan'):
        return False
    from fortress_wellhouse import active
    return quarry.get('status') in ('quarried', 'done') and not mine_goes_on(skills) and not active(skills) and looking(skills)


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('probe', {})
    now = game_now(snapshot)
    if not wanted(skills) or idle(controller) or not due(memory, now, EVERY):
        return None
    defence = (skills.get('defence') or {}).get('last') or {}
    if defence.get('gate') == 'closed' or defence.get('outnumbered') or defence.get('inside'):
        return None                      # Nobody digs in the open while the gate is shut.
    from fortress_autonomy import lua_string
    from fortress_rules import shown
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': not getattr(controller, 'dry_run', False),
               'floor': floor_of(skills), 'shaft': memory.get('shaft'), 'tried': memory.setdefault('tried', []),
               'drop': bool(memory.get('shaft')) and now - memory['shaft'].get('since', now) >= STUCK}
    out = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    got = json.JSONDecoder().raw_decode(out.split('PROBE_RESULT:', 1)[1].lstrip())[0]
    shaft, message = memory.get('shaft'), None
    end = None
    if got.get('shaft'):
        memory.update(shaft=dict(got['shaft'], since=now), status='sinking')
        controller.loop.event('probe_begun', shaft=got['shaft'], number=len(memory['tried']) + 1, floor=payload['floor'])
        message = 'Well: no aquifer is known here, so a trial shaft is sunk to look for one (%s of at most %d).' % (len(memory['tried']) + 1, MOST)
    elif got.get('none'):
        memory['status'] = 'none' if memory['tried'] else 'given_up'
    elif got.get('aquifer'):
        a = got['aquifer']
        memory.update(status='found', aquifer=a, shaft=None)
        memory['tried'].append({'x': shaft['x'], 'y': shaft['y'], 'result': 'aquifer', 'z': a['z']})
        foot = got.get('deepest') or a['z']
        # The shaft is the well's own tunnel now: lua/well.lua sees the wet wall beside its stair and opens the well over it.
        skills['well'].update(status='chosen', approach='tunnel', started_at=now, reason='a trial shaft met the aquifer',
                              plan={'kind': 'tunnel', 'start': {'x': shaft['x'], 'y': shaft['y'], 'z': shaft['top']},
                                    'explore': {'phase': 'down', 'bottom': foot, 'levels': shaft['top'] - foot, 'pending': [], 'tried_dirs': 0,
                                                'watch': [{'x': shaft['x'], 'y': shaft['y'], 'z': z, 'dig': 'UpDownStair' if z < shaft['top'] else 'DownStair'}
                                                          for z in range(shaft['top'], foot - 1, -1)]}})
        skills['well'].pop('no_aquifer', None)
        controller.loop.event('aquifer_found', at=a, elevation=shown(a['z']), shafts=len(memory['tried']))
        message = 'Well: trial shaft %d met wet rock at Elevation %s. The aquifer is found; the first well goes over it.' % (
            len(memory['tried']), shown(a['z']))
    elif got.get('ended'):
        end = got['ended']
    elif shaft and got.get('deepest') != shaft.get('deepest'):
        shaft.update(deepest=got.get('deepest'), since=now)
    if end:
        memory['tried'].append({'x': shaft['x'], 'y': shaft['y'], 'result': end, 'z': got.get('deepest')})
        memory.update(shaft=None, status='looking')
        controller.loop.event('probe_dry', shaft=shaft, why=end, tried=len(memory['tried']))
        message = 'Well: trial shaft %d found no water%s (%s).' % (
            len(memory['tried']), ' down to Elevation %s' % shown(got['deepest']) if got.get('deepest') else '', end)
    if memory.get('status') in ('looking', 'sinking') and len(memory['tried']) >= MOST:
        memory['status'] = 'none'
    if memory.get('status') in ('none', 'given_up') and not memory.get('told'):
        memory['told'] = True
        controller.loop.event('no_aquifer_here', shafts=len(memory['tried']))
        message = 'Well: %d trial shafts found no aquifer; a well here must be fed some other way.' % len(memory['tried'])
    controller.loop.save()
    return message
