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
SOURCE_LAKE = (ROOT / 'lua' / 'lake.lua').read_text(encoding='utf-8')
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
    if well.get('approach') != 'lake' and (well.get('status') not in ('waiting_mine', 'searching', 'no_site') or well.get('plan')):
        return False                     # A well over a cavern lake does not end the search (the owner: "it should do both").
    from fortress_wellhouse import active
    return quarry.get('status') in ('quarried', 'done') and not mine_goes_on(skills) and not active(skills) and looking(skills)


def lake(controller, snapshot):
    """lua/lake.lua: a well's place over a cavern lake the dwarves have seen, beside a hallway and clear of every room."""
    from fortress_autonomy import lua_string
    skills = controller.a.get('skills', {})
    rooms, plan = skills.get('rooms') or {}, (skills.get('quarry') or {}).get('plan') or {}
    taken, free = {}, {}
    if rooms.get('quarter_top') and plan.get('start') and (rooms.get('quarter') or {}).get('levels'):
        from copy import deepcopy
        import fortress_rules
        from fortress_levelplan import to_map
        from fortress_quarter import quarter_of
        q = quarter_of(deepcopy(rooms), 0, plan['start'], fortress_rules.MAP_W)
        for k in range(len(q.m['levels'])):
            at = to_map(q.grid(k), plan['start'], rooms['quarter_top'] - k)
            given = q.taken(k)
            for slot in q.slots(k):
                for x, y in list(slot['tiles']) + [slot['door']]:
                    t = at(x, y)
                    if slot['id'] in given:
                        taken['%d,%d,%d' % (t['x'], t['y'], t['z'])] = True
                    else:
                        free[t['x'], t['y'], t['z']] = [k, slot['id']]
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'rooms': taken, 'top': rooms.get('quarter_top') or plan.get('quarry_z') or 0}
    out = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE_LAKE)
    got = json.JSONDecoder().raw_decode(out.split('LAKE_RESULT:', 1)[1].lstrip())[0]
    if got.get('lake'):          # Rooms nobody has asked for yet that the well's corridor runs through are not given to anyone.
        cut = {tuple(free[x, y, t['z']]) for stage in got['lake']['stages'] for t in stage
               for x in range(t['x'] - 1, t['x'] + 2) for y in range(t['y'] - 1, t['y'] + 2) if (x, y, t['z']) in free}
        spoiled = rooms.setdefault('quarter', {}).setdefault('spoiled', [])
        spoiled += [list(c) for c in sorted(cut) if list(c) not in spoiled]
    return got


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('probe', {})
    now = game_now(snapshot)
    done = memory.get('status') in ('none', 'given_up')     # 0.100.430: no more shafts, but wet rock may still turn up in another hole
    if not wanted(dict(skills, probe={}) if done else skills) or idle(controller) or not due(memory, now, 5 * 1200 if done else EVERY):
        return None
    defence = (skills.get('defence') or {}).get('last') or {}
    if defence.get('gate') == 'closed' or defence.get('outnumbered') or defence.get('inside'):
        return None                      # Nobody digs in the open while the gate is shut.
    from fortress_autonomy import lua_string
    from fortress_rules import shown
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': not getattr(controller, 'dry_run', False),
               'look': done, 'floor': floor_of(skills), 'shaft': memory.get('shaft'), 'tried': memory.setdefault('tried', []),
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
        if shaft:
            memory['tried'].append({'x': shaft['x'], 'y': shaft['y'], 'result': 'aquifer', 'z': a['z']})
            foot = got.get('deepest') or a['z']
        if shaft and skills['well'].get('approach') != 'lake':
            # The shaft is the well's own tunnel now: lua/well.lua sees the wet wall beside its stair and opens the well over it.
            skills['well'].update(status='chosen', approach='tunnel', started_at=now, reason='a trial shaft met the aquifer',
                                  plan={'kind': 'tunnel', 'start': {'x': shaft['x'], 'y': shaft['y'], 'z': shaft['top']},
                                        'explore': {'phase': 'down', 'bottom': foot, 'levels': shaft['top'] - foot, 'pending': [], 'tried_dirs': 0,
                                                    'watch': [{'x': shaft['x'], 'y': shaft['y'], 'z': z, 'dig': 'UpDownStair' if z < shaft['top'] else 'DownStair'}
                                                              for z in range(shaft['top'], foot - 1, -1)]}})
        skills['well'].pop('no_aquifer', None)
        controller.loop.event('aquifer_found', at=a, elevation=shown(a['z']), shafts=len(memory['tried']))
        message = 'Well: %s met wet rock at %s,%s on Elevation %s. The aquifer is found%s.' % (
            'trial shaft %d' % len(memory['tried']) if shaft else 'the miners', a['x'], a['y'], shown(a['z']), '' if skills['well'].get('approach') == 'lake' else '; the first well goes over it')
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
