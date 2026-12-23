"""Stone stores beside the stone workshops (0.100.182).

Owner, 2026-12-17 00:13: "there are a lot of boulders on the floor of the fortress ... we should always be making
storage rooms close to the stone workshops that can hold these extra boulders". A boulder takes a whole stockpile tile;
Brassvessels had 1,771 loose boulders and one 5x5 stone pile.

Once a game day `stonestore.lua` finds, for each level with a mason's or craftsdwarf's workshop and no store yet, the
nearest block of solid rock for an 11x11 store with a door onto a corridor, and links each built store's stone pile to
give to those workshops. The rooms service (`plan_stores` in fortress_rooms) digs the store, hangs its door and lays the
stone pile over its whole floor; rooms.lua gives every stone pile three wheelbarrows.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle, shown

SOURCE = (ROOT / 'lua' / 'stonestore.lua').read_text(encoding='utf-8')
DAY = 1200
DUMP_ROWS = 3
DUMP_A_DAY = 150   # Loose boulders sent to the stores' dumps each day.
QUARRY_BELOW = 40  # 0.100.199: a 7x7 quarry is dug beside the stone workshops while fewer hard boulders than this are in reach.
#   # 0.100.461: nothing held it back: 83 quarries in two years at Hallcages, off its own halls. 0.100.471: deep under the fort now, one a week.
QUARRY_REST = 7 * 1200
QUARRY_UNDER = 5    # 0.100.463: levels between the fort's lowest planned floor and the first quarry.
FLUX_BELOW = 60   # 0.100.451: was 20; a steel kit for thirty takes some 170 flux stones, and a quarry comes once a month at most.
#   # 0.100.378: the next quarry goes into limestone, chalk or the like while the smelters have fewer flux stones.


def run(steward, snapshot, act, have, keep, last_quarry=None, quarry_stale=False, flux_below=FLUX_BELOW, **levers):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'have': have, 'keep': keep,
               'quarry_below': QUARRY_BELOW, 'flux_below': flux_below, 'last_quarry': last_quarry, 'quarry_stale': quarry_stale,
               'dump_rows': DUMP_ROWS, 'dump_max': DUMP_A_DAY, **levers}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'STONESTORE_RESULT:' not in output:
        raise RuntimeError('No stone store receipt')
    result = json.JSONDecoder().raw_decode(output.split('STONESTORE_RESULT:', 1)[1].lstrip())[0]
    for k in ('found', 'levels'):
        if result.get(k) == {}:
            result[k] = []
    return result


def quarry_place(skills):
    """(the highest level a quarry may lie on, the main stair) (0.100.463; the owner, 2026-12-23: "5 levels below what is expected to be
    the lowest level of the fort it can start making quarries"), or (None, None) while the fort has no levels of its own yet."""
    from fortress_quarter import LEVELS
    top = (skills.get('rooms') or {}).get('quarter_top')
    start = ((skills.get('quarry') or {}).get('plan') or {}).get('start')
    if top is None or not start:
        return None, None
    from fortress_quarryway import column
    return top - LEVELS + 1 - QUARRY_UNDER, column(skills) or {'x': start['x'], 'y': start['y']}


def turn_of(skills):
    """Whose turn the dumps are (0.100.426): 'stone', 'refuse', or None where no stone store stands. Never both at once: the
    dwarves choose a dump themselves, and stone that goes down the refuse pit is lost."""
    return (skills.get('stonestore') or {}).get('turn')


def stone_wanted(skills):
    """No stone in reach and only soil beside the workshops (0.100.388): the main fortress's first hall is the quarry."""
    last = (skills.get('stonestore') or {}).get('last') or {}
    return bool(last.get('soil')) and (last.get('reachable_stone') or 0) < QUARRY_BELOW


def rooms_of(stores):
    """The planned rooms: name -> room spec."""
    out = {}
    for s in stores:
        z = s['z']
        tiles = [{'x': s['x'] + i, 'y': s['y'] + j, 'z': z} for i in range(s['w']) for j in range(s['h'])]
        out['stonestore%d' % z] = {
            'name': 'stonestore%d' % z, 'tiles': tiles + [dict(s['door'])],
            'furniture': [dict(s['door'], type='Door')],
            # 0.100.183: a stone pile holds one boulder a tile, and digging the store filled it with its own rubble
            # (121 boulders in each of the first four). The last three rows are a garbage dump instead, where boulders
            # pile up without limit and stay to hand for the masons.
            'stockpiles': [{'code': 's', 'x': s['x'], 'y': s['y'], 'z': z, 'w': s['w'], 'h': s['h'] - DUMP_ROWS}],
            'zones': [{'code': 'd', 'type': 'Dump', 'x': s['x'], 'y': s['y'] + s['h'] - DUMP_ROWS, 'z': z, 'w': s['w'], 'h': DUMP_ROWS}],
            'label': 'a stone store beside the stone workshops (z%d)' % z}
    return out


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    rooms = skills.setdefault('rooms', {})
    memory = skills.setdefault('stonestore', {})
    if idle(controller) or not due(memory, game_now(snapshot), DAY):
        return None
    stores = rooms.setdefault('stonestores', [])
    records = rooms.get('rooms') or {}
    have = []
    for s in stores:
        rec = records.get('stonestore%d' % s['z']) or {}
        # A store lost to water or open ground is given up, and its level looked at again.
        if rec.get('status') in ('flooded', 'breached', 'skipped'):
            memory.setdefault('lost', []).append({k: s[k] for k in ('x', 'y', 'z', 'w', 'h')})
            continue
        have.append({'x': s['x'], 'y': s['y'], 'z': s['z'], 'w': s['w'], 'h': s['h'], 'shops': s.get('shops') or [],
                     'built': rec.get('status') == 'done'})
    stores[:] = [s for s in stores if any(h['z'] == s['z'] and h['x'] == s['x'] for h in have)]
    keep = [{'x': l['x'] + i, 'y': l['y'] + j, 'z': l['z']} for l in memory.get('lost') or []
            for i in range(l['w']) for j in range(l['h'])]
    keep += memory.get('keep') or []
    try:
        memory['turn'] = ('refuse' if memory.get('turn') == 'stone' else 'stone') if any(h['built'] for h in have) else None
        levers = dict(memory.get('levers') or {}, **({'turn': memory['turn']} if memory['turn'] else {}))
        pit = skills.get('refusepit') or {}
        if pit.get('phase') == 'ready' and (pit.get('last') or {}).get('raised'):
            levers['pit_zone'] = (pit.get('last') or {}).get('zone')
        q = memory.get('quarry')
        stale = bool(q and q.get('at') is not None and game_now(snapshot) - q['at'] > 3 * DAY)  # 0.100.202: three days, then a new one
        rested = not (q and q.get('at') is not None) or game_now(snapshot) - q['at'] >= QUARRY_REST
        levers['quarry_rests'] = not rested
        levers['quarry_top'], levers['quarry_mid'] = quarry_place(skills)
        result = run(controller.steward, snapshot, True, have, keep, q, stale,
                     # 0.100.384: one flux quarry a month at most; five were dug in a row while the masons used the stone up.
                     FLUX_BELOW if game_now(snapshot) - (memory.get('flux_at') or -10 ** 9) >= 28 * DAY else 0, **levers)
    except Exception as exc:
        controller.loop.event('stonestore_failed', error=str(exc)[:300])
        return None
    new = [f for f in result.get('found') or [] if not any(s['z'] == f['z'] for s in stores)]
    stores.extend(new)
    memory['last'] = {'levels': result.get('levels'), 'linked': result.get('linked'), 'stores': len(stores),
                      'dumped': result.get('dumped'), 'loose': result.get('loose'), 'reshaped': result.get('reshaped')}
    if result.get('dumped'):
        controller.loop.event('boulders_to_dump', count=result['dumped'], loose=result.get('loose'))
    memory['last']['reachable_stone'] = result.get('reachable_stone')
    memory['last']['soil'] = bool(result.get('soil'))
    memory['last']['no_way'] = bool(result.get('no_way'))     # nothing walked lies as deep as a quarry may (fortress_quarryway)
    if result.get('soil_left'):
        controller.loop.event('quarry_left_too_high' if result.get('too_high') else 'soil_quarry_left', tiles=result['soil_left'])
    if result.get('quarry_waits') and game_now(snapshot) - (memory.get('waits_told') or -10 ** 9) >= 7 * DAY:
        # No way down to where a quarry may lie: the stone comes out of halls the fort can use.
        memory['waits_told'] = game_now(snapshot)
        from fortress_bottleneck import hall_for_stone
        try:
            instead = hall_for_stone(controller)
        except Exception as exc:
            instead = str(exc)[:200]
        controller.loop.event('quarry_waits', reachable=result.get('reachable_stone'), from_elevation=shown(levers['quarry_top'] or 0), instead=instead)
    if (result.get('quarry') or {}).get('flux'):
        memory['flux_at'] = game_now(snapshot)
    if result.get('quarry'):
        memory['quarry'] = dict({k: result['quarry'][k] for k in ('x', 'y', 'z', 'w', 'h', 'door') if k in result['quarry']}, at=game_now(snapshot))
        controller.loop.event('stone_quarry_dug', quarry=result['quarry'], reachable=result.get('reachable_stone'), flux=result.get('flux'))
    controller.loop.save()
    if new:
        controller.loop.event('stone_stores_planned', stores=new)
        return 'Rooms: %d stone store%s planned beside the stone workshops (%s), for the boulders lying about the fort.' % (
            len(new), '' if len(new) == 1 else 's', ', '.join('z%d' % f['z'] for f in new))
    if result.get('linked'):
        controller.loop.event('stone_stores_linked', links=result['linked'])
    if result.get('unlinked'):  # 0.100.195: links to the workshops are taken off (they starved the masons).
        controller.loop.event('stone_stores_unlinked', links=result['unlinked'])
    if (result.get('quarry') or {}).get('flux'):
        return 'Rooms: the smelters want flux stone for steel (%d in reach); a quarry is dug in the flux rock on Elevation %d.' % (
            result.get('flux') or 0, shown(result['quarry']['z']))
    if result.get('quarry'):
        return 'Rooms: the masons have run out of stone they can reach (%d boulders); a quarry is dug far below the halls, on Elevation %d.' % (
            result.get('reachable_stone') or 0, shown(result['quarry']['z']))
    return None
