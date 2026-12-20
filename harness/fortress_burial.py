"""The fort's burial floor (0.77.0; owner, 2026-12-07 21:55: "make sure the
burial hall is on its own floor, with nothing else on it, it should have a
unique shape based on the fort's character").

One level is given to the dead: three above the grand city's public floor (above
the great works and the civic floor), around the same stair. Nothing else is
planned on that level, and the miners do not follow veins there (its rock is
kept whole around the hall). The old mine's exploring tunnels already on that
level are the only other dug ground; the hall is laid along them, so they
become its processional way.

The hall's shape is chosen from the fort's character when it is begun, and
kept (what is built keeps the character it was built under):

  splendour  a round hall of the dead       coffins in a ring, statues within
  arms       a shield-shaped hall           coffins in ranks, like a phalanx
  faith      a sunburst sanctuary           coffins at the ends of eight rays, a statue of the chief god
  ways       a long catacomb                niches either side of a long hall
  depth      a spiral to the deep           coffins along a squared spiral
  company    a ring of the gathered         coffins around a round court
  learning   the open book                  two wings of coffins and inscribed slabs

Every coffin has its own tomb zone (quickfort `T`), so each is a grave the dead
are carried to.
"""
import math

ORDER = ('splendour', 'arms', 'faith', 'ways', 'depth', 'company', 'learning')
NAMES = {'splendour': 'a round hall of the dead', 'arms': 'a shield-shaped hall of the dead',
         'faith': 'a sunburst sanctuary of the dead', 'ways': 'a long catacomb',
         'depth': 'a spiral of tombs winding inward', 'company': 'a ring of the gathered dead',
         'learning': 'an open book of the dead, with inscribed slabs'}
MARGIN = 3  # Rock kept whole this far around the hall.


def floor_z(skills):
    site = ((skills.get('city') or {}).get('site') or {})
    return __import__('fortress_city').stack_z(skills, 3)  # 0.100.157: above the city, or below it.


def chosen_shape(skills):
    """The shape kept for the floor, or the one the character leans to now."""
    memory = (skills.get('burial') or {})
    if memory.get('shape') in NAMES:
        return memory['shape']
    from fortress_variety import lean
    keys = OFFERED or list(ORDER)  # 0.100.211: the shapes the layouts file offers, each with the leaning it answers
    scores = {k: lean(skills, LEANING.get(k, k)) for k in keys}
    return max(keys, key=lambda k: (scores[k], -keys.index(k)))


def disc(r):
    return {(u, v) for u in range(-r, r + 1) for v in range(-r, r + 1) if u * u + v * v <= r * r + r}


def ring_points(r, n, phase=0.0):
    out = []
    for i in range(n):
        a = phase + 2 * math.pi * i / n
        p = (int(round(r * math.cos(a))), int(round(r * math.sin(a))))
        if p not in out:
            out.append(p)
    return out


def _shape(kind):
    """(floor cells, coffins, statues, slabs) in (u, v) offsets from the stair at (0, 0)."""
    floor, coffins, statues, slabs = set(), [], [], []
    if kind == 'splendour':
        floor = disc(9)
        coffins = ring_points(8, 28)
        statues = ring_points(4, 4, math.pi / 4)
        slabs = [(0, -6), (0, 6), (-6, 0), (6, 0)]
    elif kind == 'arms':
        for v in range(-10, 13):
            half = 9 if v <= 2 else max(0, 9 - (v - 2))
            floor |= {(u, v) for u in range(-half, half + 1)}
        coffins = [(u, v) for v in (-9, -6, -3) for u in (-8, -6, -4, -2, 2, 4, 6, 8)] + \
                  [(u, v) for v, us in ((3, (-6, -4, 4, 6)), (6, (-3, 3))) for u in us]
        statues = [(-8, -1), (8, -1), (0, 10)]
        slabs = [(0, -10)]
    elif kind == 'faith':
        floor = disc(4)
        rays = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
        for du, dv in rays:
            reach = 9 if du == 0 or dv == 0 else 7
            for k in range(1, reach + 1):
                floor.add((du * k, dv * k))
                if du == 0 or dv == 0:  # The straight rays are three wide at their ends.
                    if k >= reach - 2:
                        floor |= {(du * k + dv * s, dv * k + du * s) for s in (-1, 1)}
            end = (du * reach, dv * reach)
            coffins.append(end)
            if du == 0 or dv == 0:
                coffins += [(end[0] + dv * s, end[1] + du * s) for s in (-1, 1)]
            else:
                coffins.append((du * (reach - 2), dv * (reach - 2)))
        statues = [(0, -2)]  # The chief god, facing the stair.
        slabs = [(2, 2), (-2, 2), (2, -2), (-2, -2)]
    elif kind == 'ways':
        for v in range(-14, 15):
            floor |= {(u, v) for u in range(-2, 3)}
        for v in range(-13, 14, 2):
            if v in (-1, 1):
                continue
            for side in (-1, 1):
                floor.add((3 * side, v))
                coffins.append((3 * side, v))
        statues = [(0, -14), (0, 14)]
        slabs = [(-2, -8), (2, -8), (-2, 8), (2, 8)]
    elif kind == 'depth':
        # A squared spiral walked from the outside in, coffins along its way.
        path, r = [], 10
        while r >= 4:
            path += [(u, -r) for u in range(-r, r + 1)] + [(r, v) for v in range(-r, r + 1)] + \
                    [(u, r) for u in range(r, -r - 1, -1)] + [(-r, v) for v in range(r, -r + 2, -1)]
            path += [(-r + 1, -r + 3), (-r + 2, -r + 3)]  # On into the next turn.
            r -= 3
        path += [(-3, 0), (-2, 0)]
        floor = set(path) | disc(1)
        coffins = [p for i, p in enumerate(path) if i % 4 == 2 and max(abs(p[0]), abs(p[1])) >= 4][:32]
        statues = [(0, -1)]
        slabs = []
    elif kind == 'company':
        ring = {(u, v) for u in range(-9, 10) for v in range(-9, 10) if 36 <= u * u + v * v <= 90}
        floor = ring | disc(3) | {(0, v) for v in range(-9, 10)} | {(u, 0) for u in range(-9, 10)}
        coffins = [p for p in ring_points(8, 32) if p[0] and p[1]]
        statues = []
        slabs = [(2, 2), (-2, 2), (2, -2), (-2, -2)]
    else:  # learning: the open book.
        floor = {(0, v) for v in range(-10, 11)}
        for side in (-1, 1):
            floor |= {(side * u, v) for u in range(2, 11) for v in range(-8 - u // 4, 9 + u // 4)}
            floor |= {(side, v) for v in range(-10, 11)}
        coffins = [(side * u, v) for side in (-1, 1) for u in (3, 6, 9) for v in (-6, -2, 2, 6)]
        slabs = [(side * u, v) for side in (-1, 1) for u in (4, 7) for v in (-8, 8)]
        statues = [(0, -10)]
    floor.discard((0, 0))
    keep_clear = {(0, 1), (0, -1), (1, 0), (-1, 0)}  # The stair's own landing.
    pick = lambda pts: [p for p in pts if p in floor and p not in keep_clear]
    coffins = list(dict.fromkeys(pick(coffins)))
    statues = [p for p in dict.fromkeys(pick(statues)) if p not in coffins]
    slabs = [p for p in dict.fromkeys(pick(slabs)) if p not in coffins and p not in statues]
    return floor, coffins, statues, slabs


# The catacomb (0.100.24; 2026-12-09: 243 dwarves lay unburied with 54 coffins, and Death
# and Miasma were the commonest bad thoughts). Begun once the hall is done: a spine running
# east from the hall's edge, with galleries north and south off it, a coffin and its tomb on
# either side of each gallery tile, room for CATACOMB coffins in all.
CATACOMB = 250


def catacomb_shape(start=10):
    """(floor cells, coffins) in (u, v) offsets from the burial stair; the spine begins at
    u = start, the tile east of the hall's own floor on its middle row."""
    floor = {(u, 0) for u in range(start, start + 29)}
    coffins = []
    for u in range(start + 3, start + 29, 4):
        for sign in (1, -1):
            for k in range(1, 12):
                v = sign * k
                floor.add((u, v))
                for side in (-1, 1):
                    coffins.append((u + side, v))
    coffins = coffins[:CATACOMB]
    floor |= set(coffins)
    return floor, coffins


# East first; when water is met there, west, then south, then north (0.100.25: the first
# catacomb, east, met a wet tile and was given up).
TURNS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def turn(p, d):
    """(u, v) laid out east, turned to direction d."""
    u, v = p
    du, dv = d
    return (u, v) if d == (1, 0) else (-u, v) if d == (-1, 0) else (v, u) if d == (0, 1) else (v, -u)


def catacomb_start(kind, d=(1, 0)):
    hall = shape(kind)[0]
    along = [p for p in hall if (p[1] == 0 if d[1] == 0 else p[0] == 0)]  # The hall's middle row or column.
    reach = [p[0] * d[0] + p[1] * d[1] for p in along]
    return max(reach or [0]) + 1


def catacomb_dir(skills):
    """The direction the catacomb is laid in: the next one after each that met water."""
    memory = skills.setdefault('burial', {})
    record = ((skills.get('rooms') or {}).get('rooms') or {}).get('burial_catacomb') or {}
    if record.get('status') == 'flooded' and memory.get('catacomb_turn', 0) < len(TURNS) - 1:
        memory['catacomb_turn'] = memory.get('catacomb_turn', 0) + 1
        skills['rooms']['rooms'].pop('burial_catacomb', None)  # Begun again the new way.
    return TURNS[memory.get('catacomb_turn', 0)]


def catacomb_cells(skills):
    d = catacomb_dir(skills)
    floor, coffins = catacomb_shape(catacomb_start(chosen_shape(skills), d))
    return {turn(p, d) for p in floor}, [turn(p, d) for p in coffins]


def catacomb(skills, start, z):
    floor, coffins = catacomb_cells(skills)
    cx, cy = __import__('fortress_rooms').mine_x(skills, start), start['y']
    world = lambda p: {'x': cx + p[0], 'y': cy + p[1], 'z': z}
    return {'name': 'burial_catacomb', 'tiles': [world(p) for p in sorted(floor)],
            'zones': [dict(world(p), w=1, h=1, code='T', type='Tomb') for p in coffins],
            'furniture': [dict(world(p), type='Coffin') for p in coffins],
            'finish': True, 'burial': True, 'urgent': True,
            'label': 'a catacomb beside the hall of the dead, room for %d more' % len(coffins)}


# Crypt halls (0.100.80; 2026-12-11: 293 dwarves lay outside coffins after the elf siege of 269 with
# 15 free tombs left, the catacomb's 250 full; the owner: dwarves' bodies are left to burial, never
# crumbled). Kept to the owner's wall rules (2026-12-10): a 3-wide corridor from the hall's edge, and
# off it walled halls of 15 by 15 with one door each, 49 coffins in rows inside, every coffin its own
# tomb. Laid south, or north if the south met water; three halls each side, dug one at a time.
CRYPT_HALLS = 6
CRYPT_TURNS = ((0, 1), (0, -1), (1, 0), (-1, 0))


def crypt_dir(skills):
    memory = skills.setdefault('burial', {})
    records = (skills.get('rooms') or {}).get('rooms') or {}
    used = TURNS[memory.get('catacomb_turn', 0)]
    turns = [d for d in CRYPT_TURNS if d != used]
    if any((records.get('burial_crypt%d' % k) or {}).get('status') == 'flooded' for k in range(1, CRYPT_HALLS + 1)) \
            and memory.get('crypt_turn', 0) < len(turns) - 1:
        memory['crypt_turn'] = memory.get('crypt_turn', 0) + 1
        for k in range(1, CRYPT_HALLS + 1):
            records.pop('burial_crypt%d' % k, None)
    return turns[memory.get('crypt_turn', 0)]


def crypt_shape(start, k):
    """(corridor cells, hall cells, door, coffins) of hall k (1-6), laid east from u=start."""
    i, side = (k - 1) // 2, 1 if k % 2 else -1
    u0 = start + 2 + 16 * i
    corridor = {(u, v) for u in range(start, u0 + 15) for v in (-1, 0, 1)}
    hall = {(u, side * v) for u in range(u0, u0 + 15) for v in range(3, 18)}
    door = (u0 + 7, side * 2)
    coffins = [(u0 + 1 + 2 * a, side * (4 + 2 * b)) for a in range(7) for b in range(7)]
    return corridor, hall, door, coffins


def crypt_cells(skills):
    """Every dug cell of the crypt halls (for keep())."""
    d = crypt_dir(skills)
    start = catacomb_start(chosen_shape(skills), d)
    cells = set()
    for k in range(1, CRYPT_HALLS + 1):
        corridor, hall, door, _ = crypt_shape(start, k)
        cells |= {turn(p, d) for p in corridor | hall | {door}}
    return cells


def crypt(skills, start, z, k):
    d = crypt_dir(skills)
    corridor, hall, door, coffins = crypt_shape(catacomb_start(chosen_shape(skills), d), k)
    cx, cy = __import__('fortress_rooms').mine_x(skills, start), start['y']
    world = lambda p: dict(zip(('x', 'y'), (cx + turn(p, d)[0], cy + turn(p, d)[1])), z=z)
    return {'name': 'burial_crypt%d' % k, 'tiles': [world(p) for p in sorted(corridor | hall | {door})],
            'zones': [dict(world(p), w=1, h=1, code='T', type='Tomb') for p in coffins],
            'furniture': [dict(world(door), type='Door')] + [dict(world(p), type='Coffin') for p in coffins],
            'finish': True, 'burial': True, 'urgent': True,
            'label': 'crypt hall %d of %d beside the hall of the dead, 49 tombs behind one door' % (k, CRYPT_HALLS)}


def layout(skills):
    """The burial floor's one room ('burial_hall'), or {} before the city has a site."""
    z = floor_z(skills)
    start = __import__('fortress_rooms').deep_start(skills)  # 0.100.156: the stair in use.
    if not (z and start):
        return {}
    kind = chosen_shape(skills)
    from fortress_floorplans import version, burial_v2
    if version(skills, 'burial') == 2:  # 0.100.97: a necropolis on the owner's rules.
        return burial_v2(skills, kind, z)
    floor, coffins, statues, slabs = shape(kind)
    cx, cy = __import__('fortress_rooms').mine_x(skills, start), start['y']
    world = lambda p: {'x': cx + p[0], 'y': cy + p[1], 'z': z}
    tiles = [dict(world((0, 0)), dig='UpDownStair')] + [world(p) for p in sorted(floor)]
    furniture = [dict(world(p), type='Coffin') for p in coffins] + [dict(world(p), type='Statue') for p in statues] + \
        [dict(world(p), type='Slab') for p in slabs]
    zones = [dict(world(p), w=1, h=1, code='T', type='Tomb') for p in coffins]
    return {'burial_hall': {'name': 'burial_hall', 'tiles': tiles, 'zones': zones, 'furniture': furniture,
                            'finish': True, 'burial': True, 'shape': kind,
                            # Dug first (0.85.0): 23 of 26 coffins were full, 26 bodies lay
                            # unburied and four ghosts walked while it waited its turn.
                            'urgent': True,
                            'label': '%s, alone on its own floor' % NAMES[kind]},
            'burial_catacomb': catacomb(skills, start, z),
            **{'burial_crypt%d' % k: crypt(skills, start, z, k) for k in range(1, CRYPT_HALLS + 1)}}


def keep(skills):
    """Rock kept whole on the burial floor: every tile near the hall it does not use
    ('x,y,z' keys), so no vein is followed into the floor of the dead."""
    z = floor_z(skills)
    start = __import__('fortress_rooms').deep_start(skills)  # 0.100.156: the stair in use.
    if not (z and start):
        return set()
    from fortress_floorplans import version, burial_floor
    if version(skills, 'burial') == 2:
        return burial_floor(skills, chosen_shape(skills), z).keep()
    floor, _, _, _ = shape(chosen_shape(skills))
    floor = floor | {(0, 0)} | catacomb_cells(skills)[0]  # The catacomb's ground is dug, not kept (0.100.25).
    floor = floor | crypt_cells(skills)  # And the crypt halls' (0.100.80).
    us, vs = [p[0] for p in floor], [p[1] for p in floor]
    cx, cy = __import__('fortress_rooms').mine_x(skills, start), start['y']
    out = set()
    for u in range(min(us) - MARGIN, max(us) + MARGIN + 1):
        for v in range(min(vs) - MARGIN, max(vs) + MARGIN + 1):
            if (u, v) not in floor:
                out.add('%d,%d,%d' % (cx + u, cy + v, z))
    return out


def remember(skills, records):
    """Keep the shape once the hall is begun, so a later change of character does
    not reshape a hall half dug."""
    memory = skills.setdefault('burial', {})
    if 'shape' not in memory and (records.get('burial_hall') or {}).get('status') in ('digging', 'furnishing', 'done'):
        memory['shape'] = chosen_shape(skills)
    return memory.get('shape')


# 0.100.211: the halls of the dead are edited in layouts/editor.html (type "burial" in layouts/layouts.js): each a grid
# round the stair, with the leaning of the fort's character it answers. A shape in the file replaces the built-in one
# of its key or adds a new one; only the file's shapes are chosen. A floor already begun keeps its shape's builder.
BUILTIN_NAMES = dict(NAMES)
LEANING = {k: k for k in ORDER}
FROM_FILE = {}
OFFERED = []


def shape(kind):
    """(floor cells, coffins, statues, slabs) in (u, v) offsets from the stair at (0, 0)."""
    if kind in FROM_FILE:
        floor, coffins, statues, slabs = FROM_FILE[kind]
        return set(floor) - {(0, 0)}, list(coffins), list(statues), list(slabs)
    return _shape(kind)


def from_files(path=None):
    from fortress_layout_bundle import entries, shape_of, shape_problems, LEANINGS
    NAMES.clear()
    NAMES.update(BUILTIN_NAMES)
    LEANING.clear()
    LEANING.update({k: k for k in ORDER})
    FROM_FILE.clear()
    del OFFERED[:]
    found = entries('burial', path)
    if found is None:
        return
    for e in found:
        key = str(e.get('key') or 'burial%s' % e.get('id'))
        if shape_problems(e):
            continue
        FROM_FILE[key] = shape_of(e)
        NAMES[key] = e.get('name') or key
        LEANING[key] = e.get('leaning') if e.get('leaning') in LEANINGS else (key if key in ORDER else 'ways')
        OFFERED.append(key)


from_files()
