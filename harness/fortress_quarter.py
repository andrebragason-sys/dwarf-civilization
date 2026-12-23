"""The deep main fortress on the owner's approved plans (0.100.90; see fortress_levelplan.py).

The stone quarter's rooms (the halls, homes, workshops, offices, the catacomb and the workshop array) are
no longer drawn by hand around a single hall. Each level of the quarter is one approved plan, chosen for
the leader of the day when the level is first needed (rule 6), its stair on the quarry shaft so the
stairs line up through every level (rule 5). A room the fort asks for takes the first free room of its
kind on a level already planned (a hall for the great hall, temple and library, a dining hall for the
tavern, a hospital, workshops, offices, bedrooms), or any big room when its kind is missing; when none is
free a new level is planned beneath. Every room is entered by its door from the plan's corridors (rules
1-3) at the plan's sizes (rule 4). The mine starts below the quarter's levels (mine_z).
"""
LEVELS = 6  # Levels the quarter may take below the stone level; the mine starts beneath them.
BIG = ('H', 'D', 'M', 'W', 'S', 'A')
# What each room of the quarter asks for: (kind wanted, count) or 'streets' (a level's corridors), with
# the workshops or furniture it holds.
WANTS = {
    'deep_hall': ('streets', 0), 'hall3': ('streets', 1), 'cross': ('streets', 2),
    'lower1': ('streets', 3), 'lower2': ('streets', 4), 'lower3': ('streets', 5),
    'homes1': ('B', 8), 'homes2': ('B', 8),
    'homes3': ('B', 13), 'homes4': ('B', 13), 'homes5': ('B', 13), 'homes6': ('B', 13), 'homes7': ('B', 13), 'homes8': ('B', 13),
    'lower1a': ('B', 9), 'lower1b': ('B', 10), 'lower2a': ('B', 9), 'lower2b': ('B', 10), 'lower3a': ('B', 9), 'lower3b': ('B', 10),
    'hall2': ('H', 1), 'temple': ('H', 1), 'library': ('H', 1), 'tavern': ('D', 1), 'hospital': ('M', 1),
    'offices': ('O', 2), 'catacomb': ('S', 1),
    'garden': ('H', 1),     # 0.100.407: a statue garden, begun when the fort has nothing else to do.
    'jail_hall': ('S', 1),  # 0.100.400: the jail, where the ground has no level left for a floor of its own.
    'larder': ('S', 1),  # 0.100.111: a food store in the stone, the stand-in for a lost pantry.
}
SHOPS = {
    'works': [('Workshop', 'Masons'), ('Workshop', 'Mechanics')],
    'foundry': [('Furnace', 'WoodFurnace'), ('Furnace', 'Smelter')],
    'smithy': [('Workshop', 'MetalsmithsForge'), ('Workshop', 'Jewelers')],
    'kitchens': [('Workshop', 'Kitchen'), ('Workshop', 'Butchers')],
    'leather': [('Workshop', 'Tanners'), ('Workshop', 'Leatherworks')],
    'cloth': [('Workshop', 'Loom'), ('Workshop', 'Clothiers')],
    'farmwork': [('Workshop', 'Farmers'), ('Workshop', 'Quern'), ('Workshop', 'Custom', 'SCREW_PRESS')],
    'ashery': [('Workshop', 'Ashery'), ('Workshop', 'Dyers')],
    'bowyer': [('Workshop', 'Bowyers'), ('Workshop', 'Siege')],
    'kilns': [('Furnace', 'Kiln'), ('Furnace', 'GlassFurnace')],
    'crafts': [('Workshop', 'Fishery'), ('Workshop', 'Craftsdwarfs')],
    'brewery': [('Workshop', 'Still'), ('Workshop', 'Still')],
    'array1': [('Workshop', 'Carpenters')] * 3, 'array2': [('Workshop', 'Masons')] * 3,
    'array3': [('Workshop', 'Jewelers')] * 3,
    'array4': [('Workshop', 'MetalsmithsForge'), ('Workshop', 'MetalsmithsForge'), ('Furnace', 'WoodFurnace')],
}
# More bedrooms (0.100.441): the names above end at 142 rooms, while the floors of Hallcages had 376 bedrooms on their plans that
# nobody could ask for.
MORE_HOMES = tuple('homes%d' % n for n in range(9, 40))
WANTS.update({name: ('B', 13) for name in MORE_HOMES})
PROSPECTS = {'prospect_a': 'N', 'prospect_b': 'S', 'prospect_c': 'E', 'prospect_d': 'W'}
# An office each for the officers after the first two (0.100.416).
MORE_OFFICES = tuple('offices%d' % n for n in range(2, 9))
WANTS.update({name: ('O', 1) for name in MORE_OFFICES})
# Dining halls with a seat for many (0.100.415).
MESS = tuple('mess%d' % n for n in range(1, 25))     # 0.100.456: three names were spent with three dining halls free on the plans
WANTS.update({name: ('D', 1) for name in MESS})
# Halls the fort promised to a guild or a faith (0.100.412), where no grand city will ever hold them.
GRANTED = tuple('granted%d' % n for n in range(1, 61))    # 0.100.471 (the owner, 11:42: "make as many halls as is needed"): as many as are promised
WANTS.update({name: ('H', 1) for name in GRANTED})
# Training rooms of their own (0.100.422): a zone never lies on another.
DRILL = ('drill1', 'drill2', 'drill3')
WANTS.update({name: ('H', 1) for name in DRILL})
WANTS['beasts'] = ('S', 1)
# More statue gardens (0.100.467), for a fort with idle picks and every planned hall built.
GARDENS = ('garden',) + tuple('garden%d' % n for n in range(2, 7))
WANTS.update({name: ('H', 1) for name in GARDENS if name not in WANTS})
TEMPLES = ('temple2', 'temple3', 'temple4')
WANTS.update({name: ('H', 1) for name in TEMPLES})     # 0.100.417: a temple to no god, when the first is given to one faith.
# Another workshop of any kind, where no planned room holds one (0.100.417): which kind is kept in memory['extra_shops'].
EXTRA = tuple('extra%d' % n for n in range(1, 9))
# Storerooms (0.100.425), where no mine gallery has a side room to give: which goods each takes is kept in memory['store_rooms'].
STORES = tuple('store%d' % n for n in range(1, 61))      # 0.100.442: 24 names were spent with sixteen storerooms free on the plans
WANTS.update({name: ('S', 1) for name in STORES})
# A noble's own dining room and tomb (0.100.436), where no grand city will ever hold a manor: whose, and which, is kept in
# memory['quarter_nobles'].
NOBLE = tuple('noble%d' % n for n in range(1, 17))
WANTS.update({name: ('S', 1) for name in NOBLE})
FURNACES = ('WoodFurnace', 'Smelter', 'Kiln', 'GlassFurnace')


def next_temple(records, open_temples):
    """The temple to dig when none is open to every god: the first of the spare ones not begun, once those before it stand."""
    if open_temples != 0:
        return None
    status = lambda n: (records.get(n) or {}).get('status')
    for name in ('temple',) + TEMPLES:
        if status(name) != 'done':
            return name if name != 'temple' and status(name) not in ('flooded', 'skipped', 'breached') else None
    return None


def with_extra(memory):
    for name, kind in (memory.get('extra_shops') or {}).items():
        SHOPS[name] = [('Furnace' if kind in FURNACES else 'Workshop', kind)] * 2


NAMES = set(EXTRA) | set(WANTS) | set(SHOPS) | set(PROSPECTS)


def table_seats(inner, most):
    """Tables with one chair each, and a clear tile all round every pair, corners too (0.100.462; the owner, 2026-12-23: "no more than
    one seat per table and at least one empty space between different tables (and their chairs)"). They stand in even rows over the
    whole hall, as wide apart as `most` seats allow; a hall too small for that many gets what fits. Before, they were set edge to
    edge from the top corner: 24 pairs in three rows of a hall of 17 by 17, and the rest of it bare."""
    at = {(t['x'], t['y']): t for t in inner}
    if not at:
        return []
    x0, x1 = min(p[0] for p in at), max(p[0] for p in at)
    y0, y1 = min(p[1] for p in at), max(p[1] for p in at)
    wide, deep = x1 - x0 + 1, y1 - y0 + 1
    grids = []
    for px in range(3, 9):
        for py in range(2, 7):
            cols, rows = (wide - 2) // px + 1 if wide >= 2 else 0, (deep - 1) // py + 1
            left, top = x0 + (wide - (cols - 1) * px - 2) // 2, y0 + (deep - (rows - 1) * py - 1) // 2
            pairs = [((left + c * px, top + r * py), (left + c * px + 1, top + r * py)) for r in range(rows) for c in range(cols)]
            grids.append(([p for p in pairs if p[0] in at and p[1] in at], abs(px - 1 - py)))
    enough = [g for g in grids if len(g[0]) >= most]
    pairs = (min(enough, key=lambda g: (len(g[0]), g[1])) if enough else max(grids, key=lambda g: (len(g[0]), -g[1])))[0]
    return [dict(at[q], type=kind) for pair in pairs for q, kind in zip(pair, ('Table', 'Chair'))]


def handles(name):
    return name in NAMES


def fits(box):
    """How many 3x3 workshops a room holds, a tile apart, a walking line kept free."""
    w, h = box[2] - box[0] + 1, box[3] - box[1] + 1
    if w < 3 or h < 3:
        return []
    spots = []
    for y in range(box[1], box[3] - 1, 4):
        for x in range(box[0], box[2] - 1, 4):
            if x + 2 <= box[2] and y + 2 <= box[3]:
                spots.append((x, y))
    if len(spots) > 1 and h <= 4 and w <= 4:
        spots = spots[:1]
    return spots


class Quarter:
    """The quarter's levels (memory['quarter']) and the rooms given to the fort's room names."""

    def __init__(self, memory, shift=0):
        self.shift = shift  # 1 when the old quarter holds the stone level: the streets' levels move up one.
        with_extra(memory)
        self.stores = memory.get('store_rooms')
        self.nobles = memory.get('quarter_nobles') or {}
        self.m = memory.setdefault('quarter', {'levels': [], 'given': {}})
        self.m.setdefault('levels', [])
        self.m.setdefault('given', {})
        self._grids = {}

    def base(self, k):
        """0.100.225: a level laid from now on takes its plan with the northwest stair; one laid before keeps the plan
        as it was (the built-in, or the file's without its stair room)."""
        import fortress_levelplan as lp
        level = self.m['levels'][k]
        if level.get('nw'):
            return lp.PLANS[level['plan']]()
        built = lp.BUILTIN.get(level['plan'])
        return built() if built else lp.strip_nw(lp.PLANS[level['plan']]())

    def grid(self, k):
        """The level's grid with its wings (0.100.140)."""
        from fortress_levelplan import compose
        if k not in self._grids:
            base = self.base(k)
            wings = self.m['levels'][k].get('wings') or []
            self._grids[k] = compose(base, wings) if wings else (base, [])
        return self._grids[k][0]

    def slots(self, k):
        """The level's rooms. Ids stay as they were before any wing was added: a base room keeps its plan id, a wing's
        rooms are numbered 1000 a wing apart, so rooms given before a wing came are not moved (0.100.140)."""
        from fortress_levelplan import PLANS, slots
        g = self.grid(k)
        out = slots(g)
        wings = self.m['levels'][k].get('wings') or []
        if not wings:
            return out
        base = self.base(k)
        starts = self._grids[k][1]
        # Where the base lies in the composed grid: after every west wing and its connector.
        from fortress_levelplan import CONNECTOR
        west = [(w, st) for w, st in zip(wings, starts) if st is not None and w['side'] == 'W']
        bx = sum(41 + CONNECTOR for _ in west)
        base_ids = {frozenset((x + bx, y) for x, y in r['tiles']): r['id'] for r in slots(base)}
        spans = [(i, st, st + 41) for i, (w, st) in enumerate(zip(wings, starts)) if st is not None]
        fixed, extra = [], {}
        for r in out:
            key = frozenset(r['tiles'])
            if key in base_ids:
                fixed.append(dict(r, id=base_ids[key]))
                continue
            x0 = min(t[0] for t in r['tiles'])
            wi = next((i for i, a, b in spans if a <= x0 < b), None)
            if wi is None:
                continue
            extra.setdefault(wi, []).append(r)
        for wi, rs in extra.items():
            rs.sort(key=lambda r: (min(t[0] for t in r['tiles']), min(t[1] for t in r['tiles'])))
            fixed += [dict(r, id=1000 * (wi + 1) + n) for n, r in enumerate(rs)]
        return fixed

    def add_wing(self, want):
        """The quarter is full (LEVELS): carry a level's main street out into a new wing (0.100.140). Bedrooms only
        for now (the compact layout). Returns the level, or None."""
        from fortress_levelplan import PLANS, exit_band
        if want != 'B':
            return None
        best = None
        for k, level in enumerate(self.m['levels']):
            wings = level.get('wings') or []
            if len(wings) >= 2:
                continue
            base = self.base(k)
            sides = [d for d in ('E', 'W') if d not in {w['side'] for w in wings} and exit_band(base, d)]
            if not sides:
                continue
            score = (len(wings), 0 if k else 1, k)   # Fewest wings first, the first level last (its prospects run out).
            if best is None or score < best[0]:
                best = (score, k, sides[0])
        if best is None:
            return None
        _, k, side = best
        self.m['levels'][k].setdefault('wings', []).append({'plan': 'compact', 'side': side})
        self._grids.pop(k, None)
        self.m.setdefault('wings_added', []).append({'level': k, 'side': side})
        return k

    def taken(self, k):
        return {sid for name, given in self.m['given'].items() for lvl, sid in given.get('rooms', []) if lvl == k} | \
            {sid for lvl, sid in self.m.get('spoiled') or [] if lvl == k}   # 0.100.427: cut by the well's corridor

    def plan_level(self, choose_plan):
        """Plan the next level (rule 6: choose_plan() asks the leader of the day). None when full."""
        k = len(self.m['levels'])
        if k >= LEVELS:
            return None
        key, why, who = choose_plan(k)
        self.m['levels'].append({'plan': key, 'why': why, 'leader': who, 'nw': True})   # 0.100.225: the NW stair
        return k

    def give(self, name, choose_plan):
        """Find rooms for a room name (planning a new level when needed). True when it has them."""
        if name in self.m['given']:
            return True
        if name in PROSPECTS or (name in WANTS and WANTS[name][0] == 'streets'):
            level = 0 if name in PROSPECTS else max(0, WANTS[name][1] - self.shift)
            while len(self.m['levels']) <= level:
                if self.plan_level(choose_plan) is None:
                    return False
            self.m['given'][name] = {'level': level, 'rooms': []}
            return True
        if name in SHOPS:
            want, count, shops = 'W', None, len(SHOPS[name])
        else:
            want, count = WANTS[name]
            shops = None
        for _ in range(LEVELS + 3):
            got = self._find(want, count, shops)
            if got is not None:
                self.m['given'][name] = {'level': got[0][0], 'rooms': got}
                return True
            if self.plan_level(choose_plan) is None and self.add_wing(want) is None:
                return False
        return False

    def _find(self, want, count, shops):
        # Bedrooms and offices stay on one level; a big room may be of another kind when its own is missing.
        for k in range(len(self.m['levels'])):
            free = [s for s in self.slots(k) if s['id'] not in self.taken(k)]
            if want in ('B', 'O'):
                kinds = (want,) if want == 'B' else ('O', 'B')
                pick = [s for kind in kinds for s in free if s['kind'] == kind][:count]
                if len(pick) == count:
                    return [(k, s['id']) for s in pick]
                continue
            order = [s for s in free if s['kind'] == want] + [s for s in free if s['kind'] in BIG and s['kind'] != want]
            if shops is None:
                if order:
                    return [(k, order[0]['id'])]
                continue
            pick, room_for = [], 0
            for s in order:
                n = len(fits(s['box']))
                if n:
                    pick.append(s)
                    room_for += n
                if room_for >= shops:
                    return [(k, p['id']) for p in pick]
        return None

    # --- map records ---------------------------------------------------------------------------
    def records(self, anchor, top_z, stair_top=None):
        """Room records (the fort's names) for every room given, in map coordinates. stair_top: the level
        the quarter's stair starts from (the stone level above when the old quarter holds it, 0.100.91)."""
        from fortress_levelplan import to_map, streets
        out = {}
        for name, given in self.m['given'].items():
            k = given['level']
            if k >= len(self.m['levels']):
                continue
            g = self.grid(k)
            z = top_z - k
            at = to_map(g, anchor, z)
            stairs = self.stairs(anchor, top_z, k, stair_top)
            if name in PROSPECTS:
                out[name] = self.prospect(name, g, at, stairs)
                continue
            if not given['rooms']:  # A level's corridors.
                tiles = stairs + [at(x, y) for x, y in streets(g) if g[y][x] != 'X']
                if self.m['levels'][k].get('nw'):   # 0.100.225: the northwest stair, its room and door
                    from fortress_levelplan import nw_tiles
                    got = nw_tiles(g)
                    if got:
                        way = set(streets(g))
                        tiles += [dict(at(*got[0]), dig='UpDownStair')] + [at(x, y) for x, y in got[1] + got[2] if (x, y) not in way]
                out[name] = {'name': name, 'tiles': tiles, 'finish': True}
                continue
            by_id = {s['id']: s for s in self.slots(k)}
            rooms = [by_id[sid] for _, sid in given['rooms'] if sid in by_id]
            out[name] = self.room(name, rooms, at, stairs)
        return out

    def stairs(self, anchor, top_z, k, stair_top=None):
        """The stair at the level's 'X', lined up from the stone level down to level k (rule 5)."""
        start = stair_top if stair_top is not None else top_z
        bottom = top_z - k
        if bottom >= start:
            return []
        col = [dict(anchor, z=z, dig='DownStair' if z == start else 'UpDownStair') for z in range(start, bottom, -1)]
        return col + [dict(anchor, z=bottom, dig='UpStair')]  # The top cut as a down stair (0.100.94).

    def room(self, name, rooms, at, stairs):
        tiles, zones, furniture, cells = list(stairs), [], [], []
        for s in rooms:
            tiles += [at(x, y) for x, y in s['way'] if (x, y) != s['way'][0] or not stairs]
        if name in SHOPS:
            todo = list(SHOPS[name])
            for s in rooms:
                tiles += [at(*s['door'])] + [at(x, y) for x, y in s['tiles']]
                furniture.append(dict(at(*s['door']), type='Door'))
                for x, y in fits(s['box']):
                    if not todo:
                        break
                    shop = todo.pop(0)
                    corner = at(x, y)
                    # The map corner (smallest x and y) of the 3x3 the grid square (x, y)-(x+2, y+2) becomes.
                    c2 = at(x + 2, y + 2)
                    spec = {'x': min(corner['x'], c2['x']), 'y': min(corner['y'], c2['y']), 'z': corner['z'],
                            'type': shop[0], 'subtype': shop[1]}
                    if len(shop) > 2:
                        spec['custom'] = shop[2]
                    furniture.append(spec)
            return {'name': name, 'tiles': tiles, 'furniture': furniture, 'finish': True}
        kind = WANTS[name][0]
        if kind in ('B', 'O'):
            for s in rooms:
                inside = [at(x, y) for x, y in s['tiles']]
                door = at(*s['door'])
                box = s['box']
                mid = at((box[0] + box[2]) // 2, (box[1] + box[3]) // 2)
                ring = [at(x, y) for x in range(box[0] - 1, box[2] + 2) for y in range(box[1] - 1, box[3] + 2)
                        if not (box[0] <= x <= box[2] and box[1] <= y <= box[3]) and (x, y) != s['door']]
                if kind == 'B':
                    others = [t for t in inside if (t['x'], t['y']) != (mid['x'], mid['y'])]
                    near = sorted(others, key=lambda t: abs(t['x'] - door['x']) + abs(t['y'] - door['y']))
                    far = near[::-1]
                    cells.append({'tiles': [door] + inside, 'sides': ring,
                                  'zone': dict(mid, w=1, h=1, code='b', type='Bedroom'),
                                  'furniture': [dict(door, type='Door'), dict(far[0], type='Bed'),
                                                dict(far[1], type='Cabinet'), dict(far[2], type='Box')]})
                else:
                    tiles += [door] + inside
                    x1, y1 = min(t['x'] for t in inside), min(t['y'] for t in inside)
                    w = max(t['x'] for t in inside) - x1 + 1
                    h = max(t['y'] for t in inside) - y1 + 1
                    zones.append({'x': x1, 'y': y1, 'z': mid['z'], 'w': w, 'h': h, 'code': 'o', 'type': 'Office'})
                    furniture += [dict(door, type='Door'), dict(mid, type='Table'),
                                  dict(next(t for t in inside if t != mid and abs(t['x'] - mid['x']) + abs(t['y'] - mid['y']) == 1), type='Chair')]
            rec = {'name': name, 'tiles': tiles, 'finish': True}
            if cells:
                rec['cells'] = cells
            if zones:
                rec.update(zones=zones, furniture=furniture)
            return rec
        # One big room: a hall of some purpose.
        s = rooms[0]
        inside = [at(x, y) for x, y in s['tiles']]
        door = at(*s['door'])
        tiles += [door] + inside
        x1, y1 = min(t['x'] for t in inside), min(t['y'] for t in inside)
        x2, y2 = max(t['x'] for t in inside), max(t['y'] for t in inside)
        z = inside[0]['z']
        area = {'x': x1, 'y': y1, 'z': z, 'w': x2 - x1 + 1, 'h': y2 - y1 + 1}
        furniture = [dict(door, type='Door')]
        zones = []
        inner = [t for t in inside if x1 < t['x'] < x2 and y1 < t['y'] < y2]  # Off the walls' line.
        # 0.100.462: a hall too narrow for two tables abreast off the walls is seated from wall to wall, clear of its door.
        seating = inner if x2 - x1 - 1 >= 5 else [t for t in inside if y1 < t['y'] < y2 and max(abs(t['x'] - door['x']), abs(t['y'] - door['y'])) > 1]
        if name == 'tavern':
            zones.append(dict(area, code='h{location=tavern}', type='DiningHall'))
            furniture += table_seats(seating, max(6, min(16, len(inner) // 6)))
            furniture += [dict(t, type='Box') for t in (inside[0], inside[-1])]
        elif name == 'temple' or name in TEMPLES:
            zones.append(dict(area, code='m{location=temple}', type='MeetingHall'))
            furniture.append(dict(inside[-1], type='Box'))
        elif name == 'library':
            zones.append(dict(area, code='m{location=library}', type='MeetingHall'))
            edge = [t for t in inside if t['x'] in (x1, x2) and t not in (inside[0], inside[-1])][:4]
            furniture += [dict(t, type='Bookcase') for t in edge]
            furniture += table_seats([t for t in seating if t not in edge], 4)
            furniture += [dict(inside[0], type='Box'), dict(inside[-1], type='Box')]
        elif name == 'hospital':
            zones.append(dict(area, code='m{location=hospital}', type='MeetingHall'))  # 0.100.143: 'M' is no quickfort zone; the hospital was never zoned.
            # 0.100.149: every second inner tile a bed (8 in a 5x7 room), not four. After a raid at Brassvessels 16 lay
            # wounded and the game only carries a patient in when a hospital bed is free: 13 lay where they fell and
            # two more died of thirst.
            furniture += [dict(t, type='Bed') for t in inner[::2]] + [dict(inside[0], type='Table'), dict(inside[-1], type='Box')]
        elif name == 'larder':
            # Food and drink kept together: one food stockpile over the whole room.
            return {'name': name, 'tiles': tiles, 'stockpiles': [dict(area, code='f')], 'furniture': furniture, 'finish': True}
        elif name in STORES:
            from fortress_storage import KINDS
            kind = (self.stores or {}).get(name) or 'furniture'
            return {'name': name, 'tiles': tiles, 'stockpiles': [dict(area, code=KINDS[kind])], 'furniture': furniture, 'finish': True}
        elif name in NOBLE:
            whose = self.nobles.get(name) or {}
            mid = min(inside, key=lambda t: (abs(t['x'] * 2 - x1 - x2) + abs(t['y'] * 2 - y1 - y2), t['x'], t['y']))
            near = next(t for t in inside if abs(t['x'] - mid['x']) + abs(t['y'] - mid['y']) == 1)
            walls = [t for t in inside if (t['x'] in (x1, x2) or t['y'] in (y1, y2)) and abs(t['x'] - door['x']) + abs(t['y'] - door['y']) > 1]
            own = {'owner': whose['unit']} if whose.get('unit') is not None else {}
            if whose.get('kind') == 'tomb':
                zones.append(dict(area, code='T', type='Tomb', **own))
                pieces = ['Statue'] * 4
                furniture.append(dict(mid, type='Coffin'))
            else:
                zones.append(dict(area, code='h', type='DiningHall', **own))
                pieces = ['Box'] * (whose.get('boxes') or 0) + ['Cabinet'] * (whose.get('cabinets') or 0) + ['Weaponrack'] * (whose.get('racks') or 0) + \
                    ['Armorstand'] * (whose.get('stands') or 0) + ['Statue'] * 2
                furniture += [dict(mid, type='Table'), dict(near, type='Chair')]
            furniture += [dict(t, type=k) for t, k in zip(walls[::2] + walls[1::2], pieces)]
        elif name in GARDENS:
            zones.append(dict(area, code='m', type='MeetingHall'))
            furniture += [dict(t, type='Statue') for t in inner if (t['x'] - x1) % 2 == 1 and (t['y'] - y1) % 3 == 1][:9]
        elif name in DRILL:
            zones.append(dict(area, code='B', type='Barracks'))
            side = [t for t in inside if t['x'] in (x1, x2) and abs(t['x'] - door['x']) + abs(t['y'] - door['y']) > 1]
            furniture += [dict(t, type=k) for t, k in zip(side[::2][:6], ('Weaponrack', 'Armorstand') * 3)]
        elif name == 'beasts':
            zones.append(dict(area, code='t', type='AnimalTraining'))
        elif name in MESS:
            zones.append(dict(area, code='h', type='DiningHall'))
            furniture += table_seats(seating, min(24, len(inner) * 2 // 5))
        elif name in GRANTED:
            zones.append(dict(area, code='m', type='MeetingHall'))
            seats = [t for t in inner if (t['x'] - x1) % 3 == 1 and (t['y'] - y1) % 3 == 1][:4]
            free = {(t['x'], t['y']) for t in inner}
            for t in seats:
                furniture.append(dict(t, type='Table'))
                if (t['x'] + 1, t['y']) in free:
                    furniture.append(dict(t, x=t['x'] + 1, type='Chair'))
            corners = [t for t in inside if t['x'] in (x1, x2) and t['y'] in (y1, y2) and abs(t['x'] - door['x']) + abs(t['y'] - door['y']) > 1]
            furniture += [dict(t, type='Statue') for t in corners[:2]]
        elif name == 'jail_hall':
            zones.append(dict(area, code='j', type='Dungeon'))
            furniture += [dict(t, type='Chain') for t in inner[::3][:8]]
        elif name == 'catacomb':
            graves = [t for t in inside if (t['x'] - x1) % 2 == 0 and (t['y'] - y1) % 2 == 0][:18]
            zones += [dict(g, w=1, h=1, code='T', type='Tomb') for g in graves]
            furniture += [dict(g, type='Coffin') for g in graves]
        else:  # hall2: the great hall, a meeting hall.
            zones.append(dict(area, code='m', type='MeetingHall'))
            furniture += table_seats(seating, 4)
        rec = {'name': name, 'tiles': tiles, 'zones': zones, 'furniture': furniture, 'finish': True}
        if name in ('tavern', 'library', 'hall2') or name in MESS:
            rec['respace'] = True     # 0.100.462: seats that stand elsewhere than planned are moved (rooms.lua)
        return rec

    def prospect(self, name, g, at, stairs):
        """A prospecting tunnel: along the corridors to the plan's edge, then 25 tiles out into the rock."""
        from fortress_levelplan import streets
        H, W = len(g), len(g[0])
        d = PROSPECTS[name]
        edge = {'N': lambda t: t[1] == 0, 'S': lambda t: t[1] == H - 1, 'W': lambda t: t[0] == 0, 'E': lambda t: t[0] == W - 1}[d]
        st = streets(g)
        ends = [t for t in st if edge(t)]
        if not ends:
            return {'name': name, 'tiles': stairs + [at(x, y) for x, y in st[:1]], 'mine': True}
        end = ends[len(ends) // 2]
        dx, dy = {'N': (0, -1), 'S': (0, 1), 'W': (-1, 0), 'E': (1, 0)}[d]
        out = [at(end[0] + dx * n, end[1] + dy * n) for n in range(1, 26)]
        return {'name': name, 'tiles': stairs + [at(x, y) for x, y in st if g[y][x] != 'X'] + out, 'mine': True}


# --- the main fortress on centre cores (0.100.387) ----------------------------------------------------------------------
# Which core suits a leader: the plan the leader would have chosen (fortress_levelplan.choose) names the leaning.
CORE_FOR = {'martial': 'core_round_star', 'proud': 'core_round_star', 'orderly': 'core_square_cross',
            'private': 'core_square_cross', 'sociable': 'core_round_cross', 'nature': 'core_round_cross',
            'craftsman': 'core_diamond_cross'}
CORE_TURNS = ('core_round_cross', 'core_square_cross', 'core_diamond_cross')
MARGIN = 3        # tiles kept to the map's edge


# The corner stairs (0.100.392; the owner, 2026-12-22 00:23: stairs in the top left and bottom left corners of the other
# layouts, not in hallways). Between the core and a joined layout lies a strip five wide with two 3x3 stair rooms, then the
# cross street their doors open on. Every core is as large and has its stair at the same square, so the rooms stand over one
# another on every level and one stair goes down through them all.
STRIP = 5
CORNERS = (12, 33)        # the rooms' middle rows, counted from the core's top row
CROSS = (6, 40)           # the cross street's rows beside them


LIES = {'S': 'E', 'N': 'W'}      # which side a layout below or above the core lies on once the floor is turned (0.100.465)


def turn(g):
    return [list(r) for r in zip(*g)]


def gap(wing):
    """The width of the ground between the core and a joined layout."""
    from fortress_levelplan import CONNECTOR
    return CONNECTOR + (STRIP if wing.get('corners') else 0)


_ROOMS = {}       # a grid's rooms, read once (the search for ways is slow, and a pass asks for them hundreds of times)


def rooms_of(g):
    from fortress_levelplan import slots
    key = '\n'.join(''.join(r) for r in g)
    if key not in _ROOMS:
        if len(_ROOMS) > 200:
            _ROOMS.clear()
        _ROOMS[key] = slots(g)
    return _ROOMS[key]


def runs(rows):
    """The stretches of True: [(first, last)]."""
    out = []
    for y, on in enumerate(rows):
        if on and out and out[-1][1] == y - 1:
            out[-1] = (out[-1][0], y)
        elif on:
            out.append((y, y))
    return out


def join_rows(ours, theirs):
    """Which rows of the ground between two layouts are dug, so that every hallway that comes out on either side goes on
    (0.100.390; the owner, 2026-12-22 15:57: "the hallways from the side layouts are not all connecting to the center
    one"). Hallways that face each other run straight across; where one faces rock, a cross street between the two
    layouts takes it to its neighbours. Returns the rows, and whether there is a cross street."""
    both = [a and b for a, b in zip(ours, theirs)]
    lone = [(a, b) for side in (ours, theirs) for a, b in runs(side) if sum(both[a:b + 1]) < min(3, b - a + 1)]
    rows = {y for y, on in enumerate(both) if on}
    if lone:
        near = [y for y, on in enumerate(both) if on] or [y for y, on in enumerate(ours) if on]
        rows |= set(range(min([a for a, _ in lone] + near), max([b for _, b in lone] + near) + 1))
    return sorted(rows), bool(lone)


class CoreQuarter(Quarter):
    """The deep main fortress as the owner wants its floors (2026-12-22 00:23: "the center core is what the dwarves dig down
    to start with and build layouts out from"): every level is a centre core, its great stair two by two through all of them,
    and other layouts are joined to the core's main hallway, one on each side, when a room of theirs is wanted. New forts
    only (memory['quarter']['cores']); a level laid keeps its core, and a joined layout keeps its place."""

    def __init__(self, memory, shift=0, anchor=None, size=None):
        super().__init__(memory, shift)
        self.m['cores'] = True
        self.ground = None       # {level: (x, y) map tiles where no hall may be joined}; read when the floors are full (0.100.465)
        self.anchor, self.size = anchor, size
        self._pieces = {}
        self.floor, self.top = memory.get('quarter_floor'), memory.get('quarter_top')
        self._bases, self._parts, self._kinds = {}, {}, None

    def base(self, k):
        import fortress_cores as fc
        level = self.m['levels'][k]
        key, rows = level['plan'], level.get('rows')
        if rows is None and key in fc.LARGE:         # a floor laid before the cores were halved (0.100.475) keeps the core it has
            rows = fc.LARGE[key]
        name = '\n'.join(rows) if rows else key
        if name not in self._bases:
            self._bases[name] = [list(r) for r in rows] if rows else self.lay(key)
        return self._bases[name]

    @staticmethod
    def lay(key):
        import fortress_cores as fc
        make = fc.CORES.get(key) or fc.BUILTIN.get(key)
        if make:
            return [list(r) for r in make()]
        import fortress_levelplan as lp
        return [list(r) for r in lp.strip_nw((lp.PLANS.get(key) or lp.BUILTIN[key])())]

    def wing_part(self, key, side):
        """A layout as it is joined: its main stair and northwest stair turned to street, and the rows of its street that
        meet the core's hallway."""
        import fortress_levelplan as lp
        side = LIES.get(side, side)
        if (key, side) not in self._parts:
            g = lp.strip_nw(lp.PLANS[key]())
            band = lp.exit_band(g, 'W' if side == 'E' else 'E')
            self._parts[key, side] = [['=' if c == 'X' else c for c in row] for row in g], band
        return self._parts[key, side]

    def grid(self, k):
        import fortress_levelplan as lp
        if k in self._grids:
            return self._grids[k][0]
        g = self.base(k)
        pieces = [(None, 0, 0, g)]                                   # (wing number, x, y, its own grid)
        for i, wing in enumerate(self.m['levels'][k].get('wings') or []):
            # 0.100.465: a layout north or south of the core is joined as one east or west of it, with the whole floor laid on its side.
            turned = wing['side'] in LIES
            if turned:
                wing = dict(wing, side=LIES[wing['side']])
                g, pieces = turn(g), [(n, y, x, turn(p)) for n, x, y, p in pieces]
            band = lp.exit_band(pieces[0][3], wing['side'])
            part, meets = self.wing_part(wing['plan'], wing['side'])
            if not band or not meets:
                if turned:
                    g, pieces = turn(g), [(n, y, x, turn(p)) for n, x, y, p in pieces]
                continue
            y0 = pieces[0][2] + band[0]                              # the hallway's rows in the grid as it stands
            top = y0 - meets[0]
            up = max(0, -top)
            down = max(0, top + len(part) - len(g))
            W = len(g[0])
            g = [['#'] * W for _ in range(up)] + g + [['#'] * W for _ in range(down)]
            pieces = [(n, x, y + up, p) for n, x, y, p in pieces]
            top += up
            y0 += up
            wide = gap(wing)
            block = [['#'] * (len(part[0]) + wide) for _ in g]
            at = wide if wing['side'] == 'E' else 0
            for y, row in enumerate(part):
                block[top + y][at:at + len(row)] = row
            # The core's edge on this side, and the joined layout's edge that faces it.
            x0 = pieces[0][1]
            cw = len(pieces[0][3][0])
            ours = [row[x0 + cw - 1] == '=' if wing['side'] == 'E' else row[x0] == '=' for row in g]
            theirs = [False] * len(g)
            for y, row in enumerate(part):
                theirs[top + y] = (row[0] if wing['side'] == 'E' else row[-1]) == '='
            if turned:                                               # the hallway goes on past the core to the floor's edge
                for y, on in enumerate(ours):
                    for x in (range(x0 + cw, W) if wing['side'] == 'E' else range(x0)) if on else ():
                        g[y][x] = '='
            rows = set(join_rows(ours, theirs)[0])
            here = (lambda x: wide - 1 - x) if wing['side'] == 'E' else (lambda x: len(part[0]) + x)   # x from the joined layout to the core
            if wing.get('corners'):
                o = pieces[0][2]
                rows |= set(range(o + CROSS[0], o + CROSS[1]))
                for y, on in enumerate(ours):
                    for x in range(lp.CONNECTOR, wide):
                        block[y][here(x)] = '=' if on else '#'
                for row in CORNERS:
                    for y in range(o + row - 1, o + row + 2):
                        for x in range(lp.CONNECTOR + 1, lp.CONNECTOR + 4):
                            block[y][here(x)] = 'N'
                    block[o + row][here(lp.CONNECTOR)] = '+'
            for y in rows:
                for x in range(lp.CONNECTOR):
                    block[y][here(x)] = '='
            if wing['side'] == 'E':
                pieces.append((i, W + wide, top, part))
                g = [a + b for a, b in zip(g, block)]
            else:
                pieces = [(n, x + len(block[0]), y, p) for n, x, y, p in pieces] + [(i, 0, top, part)]
                g = [b + a for a, b in zip(g, block)]
            if turned:
                g, pieces = turn(g), [(n, y, x, turn(p)) for n, x, y, p in pieces]
        self._grids[k] = (g, [])
        self._pieces[k] = pieces
        return g

    def slots(self, k):
        """The core's rooms by their own ids; a joined layout's 1000 a wing apart, counted across it from its corner."""
        import fortress_levelplan as lp
        g = self.grid(k)
        out = []
        base = {frozenset(map(tuple, r['tiles'])): r['id'] for r in rooms_of(self.base(k))}
        for n, x0, y0, part in self._pieces[k]:
            W, H = len(part[0]), len(part)
            mine = [r for r in rooms_of(g) if all(x0 <= x < x0 + W and y0 <= y < y0 + H for x, y in r['tiles'])]
            if n is None:
                out += [dict(r, id=base[key]) for r in mine
                        for key in [frozenset((x - x0, y - y0) for x, y in r['tiles'])] if key in base]
            else:
                mine.sort(key=lambda r: (min(x for x, _ in r['tiles']) - x0, min(y for _, y in r['tiles']) - y0))
                out += [dict(r, id=1000 * (n + 1) + i) for i, r in enumerate(mine)]
        for block in self.m['levels'][k].get('merged') or []:        # 0.100.477: four bedrooms nobody needs, dug as one hall
            four = [r for r in out if r['id'] in block['of']]
            if len(four) == len(block['of']):
                x0, y0, x1, y1 = self.around(four)
                out = [r for r in out if r['id'] not in block['of']] + [dict(
                    four[0], id=block['id'], kind=block['kind'], box=(x0, y0, x1, y1),
                    tiles=[(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)])]
        return out

    @staticmethod
    def around(rooms):
        return (min(r['box'][0] for r in rooms), min(r['box'][1] for r in rooms), max(r['box'][2] for r in rooms), max(r['box'][3] for r in rooms))

    def merge(self, want, shops):
        """0.100.477 (the owner, 2026-12-23 21:28, of solid blocks between the hallways: "some also feel like they are not using the
        space given"): the plans hold hundreds of bedrooms more than a fort has dwarves. When a hall is wanted and none is free, a
        block of four bedrooms in a joined layout that nobody was given becomes that hall, the walls between them dug too. The
        rooms keep their numbers; the hall has one of its own. Bedrooms enough to grow by stay (SPARE)."""
        free = [[s for s in self.slots(k) if s['kind'] == 'B' and s['id'] not in self.taken(k)] for k in range(len(self.m['levels']))]
        if sum(map(len, free)) - 4 < SPARE:
            return None
        for k, rooms in enumerate(free):
            g = self.grid(k)
            for a in (r for r in rooms if r['id'] >= 1000):
                x0, y0, x1, y1 = a['box']
                w, h = x1 - x0 + 1, y1 - y0 + 1
                corners = [(x0, y0), (x1 + 2, y0), (x0, y1 + 2), (x1 + 2, y1 + 2)]
                four = [next((r for r in rooms if r['box'] == (x, y, x + w - 1, y + h - 1)), None) for x, y in corners]
                if None in four or len({r['id'] // 1000 for r in four}) > 1:
                    continue
                x0, y0, x1, y1 = box = self.around(four)
                inside = {t for r in four for t in map(tuple, r['tiles'])}
                if (x1 - x0 + 1) * (y1 - y0 + 1) < 35 or any(g[y][x] != '#' for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if (x, y) not in inside):
                    continue
                if shops is not None and len(fits(box)) < shops:
                    continue
                merged = self.m['levels'][k].setdefault('merged', [])
                sid = 1000 * (a['id'] // 1000) + 500 + sum(b['id'] // 1000 == a['id'] // 1000 for b in merged)
                merged.append({'id': sid, 'of': sorted(r['id'] for r in four), 'kind': want})
                return [(k, sid)]
        return None

    def plan_level(self, choose_plan, want=None):
        k = len(self.m['levels'])
        if k >= LEVELS:
            return None
        import fortress_cores as fc
        leaning, why, who = choose_plan(k)
        key = CORE_FOR.get(leaning) or CORE_TURNS[k % len(CORE_TURNS)]
        if key not in fc.CORES:
            key = next(iter(fc.CORES))
        # The leader's core, else another; where the stair stands too near the map's edge for any, the first level plan
        # that fits there (the owner, 2026-12-22 15:17: "the harness has to be adaptive to being able to land wherever").
        import fortress_levelplan as lp
        order = [key] + [c for c in fc.CORES if c != key] + ([leaning] if leaning in lp.PLANS else []) + list(lp.PLANS)
        if want and k and not self.m['levels'][-1].get('wings'):   # too narrow a map for a layout beside a core: a floor of its own
            order.sort(key=lambda plan: want not in self.kinds().get(plan, ()))
        for plan in order:
            self.m['levels'].append({'plan': plan, 'why': '%s: %s' % (why.split(':')[0], fc.CORE_NAMES.get(plan, plan)),
                                     'leader': who, 'nw': False, 'core': plan in fc.CORES, 'leaning': leaning})
            # 0.100.475: a floor keeps the core it was laid with, whatever the layouts file says later. A fort begun on the large cores
            # goes on with them, so that its corner stairs stay over one another.
            if plan in fc.CORES and not any(l.get('core') and not l.get('rows') for l in self.m['levels'][:-1]):
                self.m['levels'][-1]['rows'] = [''.join(r) for r in fc.CORES[plan]()]
            if self.inside(k):
                return k
            self.m['levels'].pop()
            self._grids.pop(k, None)
        return None

    def inside(self, k):
        """Whether the level, as it now is, lies on the map: within its edges, and above its floor (Hallcages' map is only
        64 levels deep, 47 of them below its grass)."""
        if not (self.anchor and self.size):
            return True
        if self.anchor.get('z') is not None and self.anchor['z'] - 5 - k < 2:      # the quarter may lie a few levels under the stair's head
            return False
        if self.floor is not None and self.top is not None and self.top - k <= self.floor + 1:   # a level of rock over the cavern
            return False
        from fortress_levelplan import to_map
        g = self.grid(k)
        at = to_map(g, self.anchor, 0)
        a, b = at(0, 0), at(len(g[0]) - 1, len(g) - 1)
        return all(MARGIN <= t[c] < self.size - MARGIN for t in (a, b) for c in ('x', 'y'))

    def kinds(self):
        """What rooms each layout holds."""
        import fortress_levelplan as lp
        if self._kinds is None:
            self._kinds = {key: [s['kind'] for s in rooms_of(self.lay(key))] for key in lp.PLANS}
        return self._kinds

    def add_wing(self, want):
        """Join a layout with rooms of the kind wanted to the core of a level already laid: the leader's own plan first."""
        kinds = {key: have for key, have in self.kinds().items() if not key.startswith('compact') or want == 'B'}
        for k, level in enumerate(self.m['levels']):
            wings = level.setdefault('wings', [])
            for side in ('E', 'W'):
                if side in {w['side'] for w in wings}:
                    continue
                used = {w['plan'] for w in wings}
                order = sorted((key for key, have in kinds.items() if have.count(want) and self.wing_part(key, side)[1]),
                               key=lambda key: (key in used, key != level.get('leaning'), -min(kinds[key].count(want), 4), key))
                for corners, key in [(c, key) for c in ((True, False) if level.get('core') else (False,)) for key in order]:
                    wings.append({'plan': key, 'side': side, **({'corners': True} if corners else {})})
                    self._grids.pop(k, None)
                    if self.inside(k):
                        self.m.setdefault('wings_added', []).append({'level': k, 'side': side, 'plan': key})
                        return k
                    wings.pop()
                    self._grids.pop(k, None)
        # 0.100.465 (the owner, 2026-12-21 22:52: "floor layouts that are at least 3-6 layouts in each direction"): the floors full east
        # and west, a layout joins north or south of a core, where all the ground known there is dry rock. Never on the first level,
        # whose prospecting tunnels run out from its edges.
        for k, level in enumerate(self.m['levels'] if self.ground is not None else []):
            wings = level['wings']
            if not k or not level.get('core') or k not in self.ground:
                continue
            for side in ('N', 'S'):
                if side in {w['side'] for w in wings}:
                    continue
                used = {w['plan'] for w in wings}
                for key in sorted((key for key, have in kinds.items() if have.count(want) and self.wing_part(key, side)[1]),
                                  key=lambda key: (key in used, key != level.get('leaning'), -min(kinds[key].count(want), 4), key)):
                    wings.append({'plan': key, 'side': side})
                    self._grids.pop(k, None)
                    if self.inside(k) and self.on_rock(k, len(wings) - 1):
                        self.m.setdefault('wings_added', []).append({'level': k, 'side': side, 'plan': key})
                        return k
                    wings.pop()
                    self._grids.pop(k, None)
        return None

    def on_rock(self, k, i):
        """Whether the i-th joined layout, its ways to the core and a tile round it lie wholly in ground fit for halls."""
        from fortress_levelplan import to_map
        g = self.grid(k)
        piece = next((p for p in self._pieces[k] if p[0] == i), None)
        if piece is None or not self.anchor:
            return False
        _, x0, y0, part = piece
        at, bad = to_map(g, self.anchor, 0), self.ground[k]
        core = self._pieces[k][0]
        ways = [(x, y) for x, y in self.wing_streets(k, i, between=True)
                if not (core[1] <= x < core[1] + len(core[3][0]) and core[2] - 1 <= y <= core[2] + len(core[3]))]
        for x, y in [(x, y) for y in range(y0 - 1, y0 + len(part) + 1) for x in range(x0 - 1, x0 + len(part[0]) + 1)] + ways:
            t = at(x, y)
            if (t['x'], t['y']) in bad:
                return False
        return True

    def exact(self, want, shops):
        """A room of just this kind, on the highest level that has one free."""
        for k in range(len(self.m['levels'])):
            pick, room_for = [], 0
            for s in self.slots(k):
                if s['id'] in self.taken(k) or s['kind'] != want:
                    continue
                if shops is None:
                    return [(k, s['id'])]
                n = len(fits(s['box']))
                if n:
                    pick.append(s)
                    room_for += n
                if room_for >= shops:
                    return [(k, p['id']) for p in pick]
        return None

    def give(self, name, choose_plan):
        kind = WANTS[name][0] if name in WANTS else None
        if name in MORE_OFFICES and name not in self.m['given']:     # an office on any level before a bedroom is taken for one
            got = self.exact('O', None)
            if got is not None:
                self.m['given'][name] = {'level': got[0][0], 'rooms': got}
                return True
        if name in self.m['given'] or name in PROSPECTS or kind == 'streets' or kind in ('B', 'O'):
            return super().give(name, choose_plan)
        want, shops = ('W', len(SHOPS[name])) if name in SHOPS else (kind, None)
        if not self.m['levels'] and self.plan_level(choose_plan) is None:
            return False
        for _ in range(2 * LEVELS + 2):
            got = self.exact(want, shops)
            if got is None and want != 'B' and name not in STORES[24:]:
                got = self.merge(want, shops)
            if got is None and self.add_wing(want) is None and self.plan_level(choose_plan, want) is None:
                if name in STORES[24:] + MESS[3:]:     # 0.100.442: that many storerooms may not eat the halls and workshops
                    return False
                got = self._find(want, None if shops else WANTS[name][1], shops)     # any great room will do
                if got is None:
                    return False
            if got is not None:
                self.m['given'][name] = {'level': got[0][0], 'rooms': got}
                return True
        return False

    def wing_streets(self, k, i, between):
        """The hallway squares of the i-th joined layout, or of the ground between it and the core."""
        g = self.grid(k)
        x0, y0, part = next((x, y, p) for n, x, y, p in self._pieces[k] if n == i)
        w = len(part[0])
        if between:
            wing = self.m['levels'][k]['wings'][i]
            if wing['side'] in LIES:
                _, cx, cy, core = self._pieces[k][0]
                near = range(y0 - gap(wing), y0) if wing['side'] == 'S' else range(y0 + len(part), y0 + len(part) + gap(wing))
                far = range(cy + len(core), y0) if wing['side'] == 'S' else range(y0 + len(part), cy)
                return [(x, y) for y in far for x in range(len(g[0])) if g[y][x] == '=' and (y in near or cx <= x < cx + len(core[0]))]
            first = x0 - gap(wing) if wing['side'] == 'E' else x0 + w
            middles = {c for c, _ in self.corners(k, i)}
            # 0.100.475: a layout joined north or south may be wider than the core now, and its hallways there are its own.
            sides = self.m['levels'][k]['wings']
            level = [(y, len(p)) for n, _, y, p in self._pieces[k] if n is None or sides[n]['side'] not in LIES]
            rows = range(min(y for y, _ in level), max(y + h for y, h in level))
            return [(x, y) for y in rows for x in range(first, first + gap(wing)) if g[y][x] in '=N+' and (x, y) not in middles]
        return [(x, y) for y in range(y0, y0 + len(part)) for x in range(x0, x0 + w) if g[y][x] == '=']

    def corners(self, k, i):
        """The i-th joined layout's stair rooms: [(the stair's square, the door's square)]."""
        wing = self.m['levels'][k]['wings'][i]
        if not wing.get('corners'):
            return []
        self.grid(k)
        x0, part = next((x, p) for n, x, y, p in self._pieces[k] if n == i)
        o = self._pieces[k][0][2]
        x, d = (x0 - gap(wing) + 2, 2) if wing['side'] == 'E' else (x0 + len(part[0]) + gap(wing) - 3, -2)
        return [((x, o + row), (x + d, o + row)) for row in CORNERS]

    def corner_stairs(self, anchor, top_z, k, i):
        """Their stairs: an up stair in each room, and down the same column from the nearest level above that had its rooms
        before this one, or up to the nearest below. All `aside`, as the great stair's."""
        from fortress_levelplan import to_map
        levels, side = self.m['levels'], self.m['levels'][k]['wings'][i]['side']
        # Every cornered wing on this side, in the order they were joined.
        order = [(w['level'], next((n for n, x in enumerate(levels[w['level']].get('wings') or []) if x['side'] == side), None))
                 for w in self.m.get('wings_added') or [] if w['side'] == side and w['level'] < len(levels)]
        order = [(l, n) for l, n in order if n is not None and levels[l]['wings'][n].get('corners')]
        before = [l for l, _ in order[:order.index((k, i))]] if (k, i) in order else []
        at = to_map(self.grid(k), anchor, top_z - k)
        out = []
        ways = [(l, k) for l in sorted((b for b in before if b < k), reverse=True)[:1]] + [(k, l) for l in sorted(b for b in before if b > k)[:1]]
        for middle, _ in self.corners(k, i):
            spot = at(*middle)
            seen = {}
            for up, down in ways:
                # Never through a floor whose rooms may lie in the way: one on another plan, or joined before the corner stairs.
                if all(levels[n].get('core') and all(w['side'] != side or w.get('corners') for w in levels[n].get('wings') or [])
                       for n in range(up, down + 1)):
                    for n in range(up, down):
                        seen[top_z - n] = 'UpDownStair'
            seen.setdefault(top_z - k, 'UpStair')
            out += [dict(spot, z=z, dig=seen[z], aside=True) for z in sorted(seen, reverse=True)]
        return out

    def great_stair(self, anchor, top_z, k):
        """The great stair's other three columns beside the shaft's, from the first core down to level k. They are `aside`:
        cut from the hall's own floor once the shaft's stair stands, so no digging waits for them."""
        from fortress_levelplan import stair_of
        g = self.base(k)
        sx, sy = stair_of(g)
        bottom = top_z - k
        out = []
        for x, y in ((x, y) for y, row in enumerate(g) for x, c in enumerate(row) if c == 'X' and (x, y) != (sx, sy)):
            spot = {'x': anchor['x'] + (y - sy), 'y': anchor['y'] + (x - sx)}
            if k == 0:
                out.append(dict(spot, z=bottom))        # one level alone: open floor, a stair is cut into it later
            else:
                out += [dict(spot, z=z, dig='DownStair' if z == top_z else 'UpDownStair', aside=True) for z in range(top_z, bottom, -1)]
                out.append(dict(spot, z=bottom, dig='UpStair', aside=True))
        return out

    def records(self, anchor, top_z, stair_top=None):
        """As the plans' records, and the way to a room in a joined layout is dug as wide as its hallway: the joined
        layout's halls open as its rooms are asked for, not all at once."""
        from fortress_levelplan import to_map
        self.anchor = self.anchor or anchor
        out = super().records(anchor, top_z, stair_top)
        for name, given in self.m['given'].items():
            k = given['level']
            if name not in out:
                continue
            g = self.grid(k)
            at = to_map(g, anchor, top_z - k)
            x0, y0 = self._pieces[k][0][1:3]
            W, H = len(self.base(k)[0]), len(self.base(k))
            great = self.great_stair(anchor, top_z, k)
            square = {(t['x'], t['y'], t['z']) for t in great}
            core = lambda x, y: x0 <= x < x0 + W and y0 <= y < y0 + H
            if name not in PROSPECTS and not given['rooms']:     # the core's halls alone
                own = {(t['x'], t['y']) for x in range(x0, x0 + W) for y in range(y0, y0 + H) for t in (at(x, y),)}
                out[name]['tiles'] = [t for t in out[name]['tiles'] if t.get('dig') or (t['x'], t['y']) in own] + great
                continue
            # A room's way never takes a square of the great stair for plain floor.
            out[name]['tiles'] = [t for t in out[name]['tiles'] if t.get('dig') or (t['x'], t['y'], t['z']) not in square]
            by_id = {s['id']: s for s in self.slots(k)}
            have = {(t['x'], t['y'], t['z']) for t in out[name]['tiles']}
            # The first name with a room in a joined layout opens the ground between it and the core, the second the rest
            # of its hallways: every hallway of the picture is dug, and no room waits for all of them at once.
            for i in {sid // 1000 - 1 for _, sid in given['rooms'] if sid >= 1000}:
                turn = [n for n, other in self.m['given'].items() if other['level'] == k
                        and any(sid // 1000 - 1 == i for _, sid in other['rooms'])].index(name)
                if turn < 2:
                    for x, y in self.wing_streets(k, i, between=turn == 0):
                        t = at(x, y)
                        if (t['x'], t['y'], t['z']) not in have:
                            have.add((t['x'], t['y'], t['z']))
                            out[name]['tiles'].append(t)
                if turn == 0 and self.corners(k, i):
                    out[name]['tiles'] += self.corner_stairs(anchor, top_z, k, i)
                    out[name].setdefault('furniture', []).extend(dict(at(*door), type='Door') for _, door in self.corners(k, i))
            for _, sid in given['rooms']:
                if sid < 1000 or sid not in by_id:
                    continue
                for x, y in by_id[sid]['way']:
                    for u in range(x - 2, x + 3):
                        for v in range(y - 2, y + 3):
                            if 0 <= v < len(g) and 0 <= u < len(g[0]) and g[v][u] == '=' and not core(u, v):
                                t = at(u, v)
                                if (t['x'], t['y'], t['z']) not in have:
                                    have.add((t['x'], t['y'], t['z']))
                                    out[name]['tiles'].append(t)
        return out


GROUND = None
SPARE = 60       # free bedrooms on the plans that no hall may take


def read_ground(steward, snapshot, levels, top_z):
    """{level: {(x, y)}}: the known tiles of each level no hall may be joined over (lua/openground.lua, 0.100.465)."""
    import json
    from fortress_ai import ROOT
    from fortress_autonomy import lua_string
    global GROUND
    if GROUND is None:
        GROUND = (ROOT / 'lua' / 'openground.lua').read_text(encoding='utf-8')
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'zs': [top_z - k for k in levels]}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + GROUND)
    if 'OPENGROUND_RESULT:' not in output:
        raise RuntimeError('No ground receipt: ' + output[:300])
    got = json.JSONDecoder().raw_decode(output.split('OPENGROUND_RESULT:', 1)[1].lstrip())[0]['levels']
    return {top_z - int(z): {(x, y) for x, a, b in (runs or []) for y in range(a, b + 1)} for z, runs in got.items()}


def quarter_of(memory, shift=0, anchor=None, size=None):
    """The quarter as this fort lays it: on centre cores when it was begun so, else on the level plans."""
    if (memory.get('quarter') or {}).get('cores'):
        return CoreQuarter(memory, shift, anchor, size)
    return Quarter(memory, shift)


def begin_cores(memory, records, kind, plans):
    """A fort whose main fortress is not begun lays it on centre cores. Returns the names whose marks are to be taken back
    (planned on the old plans, nothing of them dug yet), or None when nothing changes."""
    quarter = memory.get('quarter') or {}
    if quarter.get('cores') is not None or kind != 'full':
        return None
    given = list(quarter.get('given') or {})
    for name in given:
        rec = records.get(name) or {}
        if rec.get('status') in ('furnishing', 'done') or \
                (rec.get('status') == 'digging' and (rec.get('left') or 0) < len((plans.get(name) or {}).get('tiles') or []) - 12):
            memory['quarter'] = dict(quarter, cores=False)
            return None
    memory['quarter'] = {'levels': [], 'given': {}, 'cores': True}
    return given
