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
PROSPECTS = {'prospect_a': 'N', 'prospect_b': 'S', 'prospect_c': 'E', 'prospect_d': 'W'}
NAMES = set(WANTS) | set(SHOPS) | set(PROSPECTS)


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
        return {sid for name, given in self.m['given'].items() for lvl, sid in given.get('rooms', []) if lvl == k}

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
        if name == 'tavern':
            zones.append(dict(area, code='h{location=tavern}', type='DiningHall'))
            for t in inner[::3][:6]:
                furniture += [dict(t, type='Table')]
            furniture += [dict(t, type='Box') for t in (inside[0], inside[-1])]
        elif name == 'temple':
            zones.append(dict(area, code='m{location=temple}', type='MeetingHall'))
            furniture.append(dict(inside[-1], type='Box'))
        elif name == 'library':
            zones.append(dict(area, code='m{location=library}', type='MeetingHall'))
            edge = [t for t in inside if t['x'] in (x1, x2) and t not in (inside[0], inside[-1])][:4]
            furniture += [dict(t, type='Bookcase') for t in edge]
            furniture += [dict(t, type=k) for t, k in zip(inner[:4], ('Table', 'Chair', 'Table', 'Chair'))]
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
        elif name == 'catacomb':
            graves = [t for t in inside if (t['x'] - x1) % 2 == 0 and (t['y'] - y1) % 2 == 0][:18]
            zones += [dict(g, w=1, h=1, code='T', type='Tomb') for g in graves]
            furniture += [dict(g, type='Coffin') for g in graves]
        else:  # hall2: the great hall, a meeting hall.
            zones.append(dict(area, code='m', type='MeetingHall'))
            furniture += [dict(t, type='Table') for t in inner[::4][:4]]
        return {'name': name, 'tiles': tiles, 'zones': zones, 'furniture': furniture, 'finish': True}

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
