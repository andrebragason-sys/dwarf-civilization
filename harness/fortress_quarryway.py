"""The way down to the deep quarries (0.100.471).

The owner, 2026-12-23: "don't build quarries out from the fort itself ... 5 levels below what is expected to be the lowest level of the
fort it can start making quarries" (10:11), "make quarries around and below the cavern in this case" (11:40), "the quarry rule is not
just for Hallcages, the harness needs to be adaptive" (11:42).

For any fort: a quarry lies five levels or more under the lowest planned floor (fortress_stonestore). Where the mine's own stair leads
that deep, the quarries open off it. Where nothing leads there, because a cavern lies in the way or no mine was ever sunk, this module
makes a way of its own:

  - lua/quarryway.lua surveys the fort's lowest floor for a hallway from which a tunnel of six tiles leads to a column of rock, as far
    from the cavern (as the dwarves have seen it) as twenty tiles and at least twelve; up to six such places, the best first;
  - the tunnel is dug, then the stair, one level at a time, each with a small cross of tunnels; every level is looked over as a mine
    level is (open ground, water, magma or hot rock beside it ends the shaft), and wet rock in the stair is walled up as it goes;
  - a hatch lies over the stair, a choke point between the fort and the depths. If anything dug from it ever opens into the cavern the
    hatch is locked and the next place is begun;
  - above the depth quarries may have, a level is the bare stair (0.100.478): the cross of tunnels at every level reached four squares
    out for nothing, and three places of five broke into the cavern's unseen edges with it. When every place has ended, the ground is
    surveyed once more, a week later, with all that the breaches showed of the cavern;
  - it goes down three levels below the cavern's lowest known ground, or four below the first quarry level where there is no cavern.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle, shown

SOURCE = (ROOT / 'lua' / 'chokepoint.lua').read_text(encoding='utf-8') + '\n' + (ROOT / 'lua' / 'quarryway.lua').read_text(encoding='utf-8')
DAY = 1200
REACH = 4
SURVEYS = 2
FAR = 12
SOUND = ('furnishing', 'done')
ENDED = ('breached', 'flooded', 'skipped')


def is_way(name):
    return name.startswith('quarryway')


def lowest_floor(skills):
    """The lowest level of the main fortress that is dug, or None."""
    from fortress_quarter import LEVELS
    rooms = skills.get('rooms') or {}
    top = rooms.get('quarter_top')
    if top is None:
        return None
    records = rooms.get('rooms') or {}
    dug = [g['level'] for n, g in ((rooms.get('quarter') or {}).get('given') or {}).items()
           if not g.get('rooms') and (records.get(n) or {}).get('status') in SOUND and g['level'] < LEVELS]
    return top - max(dug) if dug else None


def rooms_of(way):
    """{name: room} of the way at the place now tried."""
    if not way or not way.get('sites') or way.get('at', 0) >= len(way['sites']):
        return {}
    s, z0, n = way['sites'][way['at']], way['z0'], way['at']
    dx, dy = (s['cx'] > s['x']) - (s['cx'] < s['x']), (s['cy'] > s['y']) - (s['cy'] < s['y'])
    base = 'quarryway%d_' % (n + way.get('first', 0))
    out = {base + '0': {'name': base + '0', 'tiles': [{'x': s['x'] + dx * i, 'y': s['y'] + dy * i, 'z': z0} for i in range(1, 7)],
                        'mine': True, 'finish': False, 'label': 'a tunnel to the way down to the quarries'}}
    for k in range(1, z0 - way['bottom'] + 1):
        z = z0 - k
        stairs = [{'x': s['cx'], 'y': s['cy'], 'z': z0 - j, 'dig': 'DownStair' if j == 0 else ('UpStair' if j == k else 'UpDownStair')} for j in range(k + 1)]
        cross = [{'x': s['cx'] + a * d, 'y': s['cy'] + b * d, 'z': z} for d in range(1, REACH + 1) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))
                 if z <= way.get('quarries_from', z)]
        out[base + str(k)] = {'name': base + str(k), 'tiles': stairs + cross, 'mine': True, 'finish': False,
                              'label': 'the way down to the quarries, on Elevation %d' % shown(z)}
    out[base + 'hatch'] = {'name': base + 'hatch', 'tiles': [], 'lock': bool(way.get('open')), 'unlock': not way.get('open'),
                           'furniture': [{'x': s['cx'], 'y': s['cy'], 'z': z0, 'type': 'Hatch'}],
                           'label': 'the hatch over the way to the quarries'}
    return out


def wanted(way, records):
    """The names of it to dig now: the next level once the one above is dug, the hatch once the stair is begun."""
    names, out = list(rooms_of(way)), []
    if not names:
        return []
    status = lambda n: (records.get(n) or {}).get('status')
    levels, hatch = names[:-1], names[-1]
    first = status(levels[1]) if len(levels) > 1 else None
    for i, name in enumerate(levels):
        if status(name) in ENDED or (i > 1 and status(hatch) != 'done'):     # no second level before the hatch lies over the first
            break
        out.append(name)
        if status(name) not in SOUND:
            break
    if first in SOUND + ('breached', 'flooded'):
        out.append(hatch)
    return out


def column(skills):
    """The foot from which quarries may open: the stair of the way now in use, once a level of it is sound; else None."""
    way = skills.get('quarryway') or {}
    if way.get('open') or not way.get('sites') or way.get('at', 0) >= len(way['sites']):
        return None
    records = (skills.get('rooms') or {}).get('rooms') or {}
    if not any((records.get(n) or {}).get('status') in SOUND for n in list(rooms_of(way))[1:-1]):
        return None
    s = way['sites'][way['at']]
    return {'x': s['cx'], 'y': s['cy']}


def give_up_old(way, records):
    """0.100.478: what was still to be dug at a place given up is behind its locked hatch: it waits for nobody."""
    here = way.get('first', 0) + way.get('at', 0)
    for name, rec in records.items():
        head = name[9:].split('_')[0] if is_way(name) else ''
        if head.isdigit() and int(head) < here and rec.get('status') in (None, 'digging'):
            rec['status'] = 'skipped'


def hatch_of(way):
    room = next((r for n, r in rooms_of(way).items() if n.endswith('hatch')), None)
    return {k: room['furniture'][0][k] for k in 'xyz'} if room else None


def kept_ground(skills, z0):
    """The lowest floor's own plan, as runs: {x: [[y1, y2], ...]}."""
    from fortress_quarter import quarter_of
    from fortress_levelplan import to_map
    import fortress_rules
    rooms, start = skills['rooms'], skills['quarry']['plan']['start']
    q = quarter_of(rooms, 0, start, fortress_rules.MAP_W)
    k = rooms['quarter_top'] - z0
    if k >= len(q.m['levels']):
        return {}
    g = q.grid(k)
    at, cols = to_map(g, start, 0), {}
    for y, row in enumerate(g):
        for x, c in enumerate(row):
            if c != '#':
                t = at(x, y)
                cols.setdefault(t['x'], []).append(t['y'])
    out = {}
    for x, ys in cols.items():
        runs = []
        for y in sorted(ys):
            if runs and runs[-1][1] == y - 1:
                runs[-1][1] = y
            else:
                runs.append([y, y])
        out[str(x)] = runs
    return out


def ask(steward, snapshot, **payload):
    from fortress_autonomy import lua_string
    payload.update(save=snapshot['save'], site=snapshot['site'])
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'QUARRYWAY_RESULT:' not in output:
        raise RuntimeError('No quarry way receipt: ' + output[:300])
    return json.JSONDecoder().raw_decode(output.split('QUARRYWAY_RESULT:', 1)[1].lstrip())[0]


def step(controller, snapshot):
    """Once a game day: a way is found when quarries wait for one, watched while it stands, and the next place taken when it ends."""
    from fortress_stonestore import quarry_place
    skills = controller.a.setdefault('skills', {})
    way = skills.setdefault('quarryway', {})
    now = game_now(snapshot)
    if idle(controller) or not due(way, now, DAY):
        return None
    top, mid = quarry_place(skills)
    records = (skills.get('rooms') or {}).get('rooms') or {}
    if top is not None:
        way['quarries_from'] = top
    give_up_old(way, records)
    try:
        if way.get('sites') and way['at'] >= len(way['sites']) and way.get('surveys', 1) < SURVEYS:
            way.update(first=way.get('first', 0) + len(way['sites']), sites=[], at=0, surveys=way.get('surveys', 1) + 1, rests_until=now + 7 * DAY)
            controller.loop.event('quarryway_survey_again', places_ended=way['first'])
            controller.loop.save()
        if not way.get('sites'):
            # The mine's own stair is stopped by a cavern, and the fort can spare its miners.
            from fortress_rooms import breached_level, survival
            z0 = lowest_floor(skills)
            if top is None or z0 is None or not breached_level(records) or now < way.get('rests_until', 0) or not survival(skills, snapshot, beds=False):
                return None
            got = ask(controller.steward, snapshot, mode='find', z0=z0, top=top, down=z0 - top + 8, far=FAR, near=mid, keep=kept_ground(skills, z0))
            sites = got.get('sites') if isinstance(got.get('sites'), list) else []
            if got.get('walked'):       # the fort walks as deep as that already: the quarries open there
                way['rests_until'] = now + 7 * DAY
                return None
            if not sites:
                way['rests_until'] = now + 28 * DAY
                controller.loop.event('quarryway_none', floor=z0)
                return 'Quarries: no sound place was found for a way down; it is looked for again in a month.'
            low = got.get('cavern_low')
            way.update(sites=sites, at=0, z0=z0, bottom=max(3, min(top - 4, low - 3 if low else top)), open=False)
            controller.loop.event('quarryway_begun', site=sites[0], places=len(sites), bottom=way['bottom'], cavern_low=low)
            controller.loop.save()
            return 'Quarries: a way down is begun %s, to Elevation %d.' % (
                'well clear of the cavern' if low else 'from the lowest floor', shown(way['bottom']))
        if way['at'] >= len(way['sites']):
            return None
        names = list(rooms_of(way))
        ended = next((n for n in names[:-1] if (records.get(n) or {}).get('status') in ENDED), None)
        hatch = hatch_of(way)
        if (records.get(names[-1]) or {}).get('status') == 'done':
            got = ask(controller.steward, snapshot, mode='watch', hatch=hatch)
            if got.get('cavern') and not way.get('open'):
                way['open'] = True
                controller.loop.event('quarryway_opened', hatch=hatch, locked=got.get('locked'))
        deep = [n for n in names[1:-1] if (records.get(n) or {}).get('status') in SOUND and way['z0'] - int(n.rsplit('_', 1)[1]) <= top]
        # A stair that broke into something is never left without its locked hatch.
        if ended and not ended.endswith('_0') and (records.get(names[-1]) or {}).get('status') != 'done':
            way['open'] = True
            controller.loop.save()
            return None
        if way.get('open') or (ended and not deep):
            way.setdefault('closed', []).append(dict(hatch or {}, why='the cavern' if way.get('open') else (records.get(ended) or {}).get('breach') or (records.get(ended) or {}).get('status')))
            way.update(at=way['at'] + 1, open=False)
            give_up_old(way, records)
            controller.loop.event('quarryway_moved', to=way['at'], places=len(way['sites']), ended=ended)
            controller.loop.save()
            return 'Quarries: the way down met %s; %s.' % (way['closed'][-1]['why'],
                                                         'the next place is begun' if way['at'] < len(way['sites']) else 'no other place is left')
        controller.loop.save()
    except Exception as exc:
        controller.loop.event('quarryway_failed', error=str(exc)[:300])
    return None
