"""Ore and coal in the walls of old workings (0.100.452).

The main fortress's floors keep their walls whole, so no vein was ever followed there (0.100.90), and at Hallcages the mine, where
veins would be followed, ended in a cavern on its first level. The smelters took the last boulder of iron ore while some four
hundred tiles of ore and coal stood in sight beside old prospecting tunnels, trial shafts and first diggings, far from any room.
Those are dug now, once a day and a few at a time: only what the dwarves have uncovered and can walk up to, dry, and at least
MARGIN tiles from everything on the fort's plans, rooms not yet asked for included. What the fort is short of comes first.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now

SOURCE = (ROOT / 'lua' / 'oreveins.lua').read_text(encoding='utf-8')
EVERY = 1200
MARGIN = 2
WATER_MARGIN = 12                      # tiles kept from the well and its works, on any level
AT_ONCE = 24
BACKLOG = 150                          # with more than this marked for rooms already, the rooms come first
IRON = ('MAGNETITE', 'HEMATITE', 'LIMONITE')
COAL = {'COAL_BITUMINOUS': 'coal_bituminous', 'LIGNITE': 'coal_lignite'}


def wanted(metal):
    """The kinds the fort is short of, the most needed first."""
    metal = metal if isinstance(metal, dict) else {}
    ores = metal.get('ores') if isinstance(metal.get('ores'), dict) else {}
    out = []
    if sum(ores.get(o, 0) for o in IRON) < 60:
        out += [IRON]
    if (metal.get('fuel') or 0) < 200 and sum(metal.get(k) or 0 for k in COAL.values()) < 30:
        out += [tuple(COAL)]
    return out + ['others']


def planned(plan, quarter, anchor, top):
    """Every tile of the fort's plans: rooms given, and all the rooms and hallways of its floors."""
    from fortress_levelplan import to_map
    tiles = {(t['x'], t['y'], t['z']) for name, room in plan.items() if not name.startswith('prospect') for t in room.get('tiles') or []}
    for k in range(len(quarter.m.get('levels') or [])):
        g = quarter.grid(k)
        at = to_map(g, anchor, top - k)
        for y, row in enumerate(g):
            for x, code in enumerate(row):
                if code != '#':
                    t = at(x, y)
                    tiles.add((t['x'], t['y'], t['z']))
    return tiles


def water_places(skills):
    out = []
    for part in ('well', 'wellhouse'):
        def walk(v, depth=0):
            if isinstance(v, dict):
                if all(isinstance(v.get(k), int) for k in 'xyz'):
                    out.append((v['x'], v['y']))
                elif depth < 4:
                    for w in v.values():
                        walk(w, depth + 1)
        walk(skills.get(part) or {})
    return set(out)


def choose(found, tiles, water, metal, most=AT_ONCE, needed_only=False):
    """The tiles to dig now, as 'x,y,z', from what is in sight ('KIND x,y,z')."""
    ores = metal.get('ores') if isinstance(metal, dict) and isinstance(metal.get('ores'), dict) else {}
    span = range(-MARGIN, MARGIN + 1)
    clear = []
    for line in found:
        kind, key = line.split(' ')
        x, y, z = map(int, key.split(','))
        if any((x + a, y + b, z) in tiles for a in span for b in span):
            continue
        if any(abs(x - wx) <= WATER_MARGIN and abs(y - wy) <= WATER_MARGIN for wx, wy in water):
            continue
        clear.append((kind, x, y, z, key))
    out = []
    for kinds in [k for k in wanted(metal) if k != 'others' or not needed_only]:
        some = [c for c in clear if (c[0] in kinds if kinds != 'others' else c[0] not in IRON and c[0] not in COAL and ores.get(c[0], 0) < 10)]
        some.sort(key=lambda c: (-c[3], c[1] // 8, c[2] // 8, c[1], c[2]))    # near the forges, and one place at a time
        out += [c[4] for c in some[:max(0, most - len(out))]]
        if kinds != 'others' and out:
            break                                                               # one need at a time
    return out, len(clear)


def ask(controller, snapshot, **more):
    from fortress_autonomy import lua_string
    payload = dict(more, save=snapshot['save'], site=snapshot['site'])
    output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    return json.JSONDecoder().raw_decode(output.split('OREVEINS_RESULT:', 1)[1].lstrip())[0]


def follow(controller, snapshot, plan, quarter, anchor, top, needed_only=False):
    """Once a day: mark a few tiles of ore or coal beside old workings; with `needed_only` (the council wants no veins followed) just
    the iron and fuel the fort is short of. Returns a message or None."""
    skills = controller.a['skills']
    memory = skills['rooms'].setdefault('oreveins', {})
    if not due(memory, game_now(snapshot), EVERY) or (skills['rooms'].get('dig_backlog') or 0) > BACKLOG:
        return None
    levels = len(quarter.m.get('levels') or [])
    if not levels:
        return None
    seen = ask(controller, snapshot, mode='look', z1=top - levels + 1, z2=top)
    found = seen.get('found') if isinstance(seen.get('found'), list) else []
    if seen.get('waiting', 0) >= AT_ONCE:
        return None
    metal = (skills.get('supply') or {}).get('metal') or {}
    tiles, clear = choose(found, planned(plan, quarter, anchor, top), water_places(skills), metal, AT_ONCE - seen.get('waiting', 0), needed_only)
    memory['last'] = {'in_sight': len(found), 'clear_of_rooms': clear, 'chosen': len(tiles)}
    if not tiles:
        return None
    kinds = {}
    for line in found:
        kind, key = line.split(' ')
        if key in tiles:
            kinds[kind] = kinds.get(kind, 0) + 1
    got = ask(controller, snapshot, mode='mark', z1=top - levels + 1, z2=top, tiles=tiles)
    if not got.get('marked'):
        return None
    controller.loop.event('ore_followed', marked=got['marked'], kinds=kinds, clear_of_rooms=clear)
    return 'the miners dig %d tiles of ore and coal beside old workings (%s)' % (
        got['marked'], ', '.join(sorted(k.lower().replace('coal_bituminous', 'coal').replace('_', ' ') for k in kinds)))
