"""The deep floors on the owner's approved plans (0.100.97; owner 2026-12-14: "make sure each floor has some
new layouts, and make sure each has a proper plan for staircases that will work with other designs, also yes
put the grand city, civic and burial floors on the approved plans").

Every plan keeps the owner's rules (walled rooms entered by a door from a corridor, a tile of rock between
rooms) and the stair standard (fortress_levelplan.stair_breaches): one main stair 'X' in a 3x3 hall of open
floor, so any floor stands on any other with its main stair on the shaft, and the second stair at (+1, +1) in
the hall lines up on every floor of the stack.

Two sorts of floor:
  wing floors  four halls of 13 by 13 (the city's public halls, the great works, the civic and guild floors).
               A hall's furniture is given as before, across (-6..6) and deep (1..13) from its door, so the old
               furnishing lists carry over unchanged. Plans: forum, gallery, crossing.
  slot floors  many rooms of one kind: workshops (guildrow; the craftsman plan's rooms are too few), storerooms
               (vaults; the craftsman plan), bedrooms (terraces; plan B), the rulers' rooms (manor, court).
The burial floor is laid out for its hall's shape (necropolis): the hall of the fort's character behind its
door at the west end, crypt halls of 15 by 15 off the street east, the catacomb's four first.

The plan of each floor is chosen once, after the leader of the day, among the plans that hold what the floor
needs, and kept in skills['floors'] (forts whose floor was begun the old way keep the old layout).
"""
import hashlib

from fortress_levelplan import grid, fill, room, cells, check, slots, to_map, streets, stair_of, PLANS, SECOND_STAIR

WING = 6        # A wing hall reaches six tiles either side of its door, thirteen deep.


def hall_at(g, x, y):
    fill(g, x - 1, y - 1, x + 1, y + 1, '=')
    g[y][x] = 'X'


def wing_room(g, door, inward, k='H', across=WING, deep=13):
    """A hall of (2*across+1) by `deep` behind `door`, entered from the door's side."""
    dx, dy = door
    ox, oy = inward
    if ox == 0:
        ya, yb = sorted((dy + oy, dy + oy * deep))
        room(g, dx - across, ya, dx + across, yb, k)
    else:
        xa, xb = sorted((dx + ox, dx + ox * deep))
        room(g, xa, dy - across, xb, dy + across, k)
    g[dy][dx] = '+'


# --- wing floors: four 13 x 13 halls -------------------------------------------------------------
def plan_forum():
    """Four halls round a plaza cross five tiles wide."""
    g = grid(45, 45)
    fill(g, 0, 20, 44, 24, '=')
    fill(g, 20, 0, 24, 44, '=')
    for door, inward in (((10, 19), (0, -1)), ((34, 19), (0, -1)), ((10, 25), (0, 1)), ((34, 25), (0, 1))):
        wing_room(g, door, inward)
    hall_at(g, 22, 22)
    return g


def plan_gallery():
    """One long street, two halls either side of it."""
    g = grid(63, 33)
    fill(g, 0, 15, 62, 17, '=')
    for door, inward in (((12, 14), (0, -1)), ((50, 14), (0, -1)), ((12, 18), (0, 1)), ((50, 18), (0, 1))):
        wing_room(g, door, inward)
    hall_at(g, 31, 16)
    return g


def plan_crossing():
    """A cross of streets, a hall at the end of each."""
    g = grid(59, 59)
    fill(g, 28, 15, 30, 43, '=')
    fill(g, 15, 28, 43, 30, '=')
    for door, inward in (((29, 14), (0, -1)), ((29, 44), (0, 1)), ((14, 29), (-1, 0)), ((44, 29), (1, 0))):
        wing_room(g, door, inward)
    hall_at(g, 29, 29)
    return g


def plan_parade():
    """The drill floor: one hall of 15 by 9 off the stair hall."""
    g = grid(21, 17)
    hall_at(g, 10, 2)
    wing_room(g, (10, 4), (0, 1), 'A', across=7, deep=9)
    return g


# --- slot floors -----------------------------------------------------------------------------------
def plan_guildrow():
    """Workshops: rooms of 7 by 13 off a main street five wide, six workshops a room."""
    g = grid(51, 37)
    fill(g, 0, 16, 50, 20, '=')
    for i, (a, b) in enumerate(((1, 7), (9, 15), (17, 23), (27, 33), (35, 41), (43, 49))):
        room(g, a, 2, b, 14, 'W', (a + b) // 2, 15)
        room(g, a, 22, b, 34, 'S' if i in (2, 3) else 'W', (a + b) // 2, 21)
    hall_at(g, 25, 18)
    return g


def plan_vaults():
    """Storerooms: twelve rooms on a grid of corridors."""
    g = grid(51, 37)
    fill(g, 0, 10, 50, 12, '=')
    fill(g, 0, 24, 50, 26, '=')
    fill(g, 24, 10, 26, 26, '=')
    for a, b in ((1, 10), (12, 21), (29, 38), (40, 49)):
        room(g, a, 1, b, 8, 'S', (a + b) // 2, 9)
        room(g, a, 28, b, 35, 'S', (a + b) // 2, 27)
        room(g, a, 14, b, 22, 'S', (a + b) // 2, 13)
    hall_at(g, 25, 18)
    return g


def plan_terraces():
    """Homes: forty-eight bedrooms off four ribs."""
    g = grid(51, 37)
    fill(g, 0, 17, 50, 19, '=')
    for c in (6, 18, 30, 42):
        fill(g, c, 1, c + 2, 35, '=')
        for y0 in (2, 6, 10, 21, 25, 29):
            fill(g, c - 4, y0, c - 2, y0 + 2, 'B')
            g[y0 + 1][c - 1] = '+'
            fill(g, c + 4, y0, c + 6, y0 + 2, 'B')
            g[y0 + 1][c + 3] = '+'
    hall_at(g, 25, 18)
    return g


def plan_manor():
    """The rulers: eight fine rooms of 7 by 7 off a main street, a hall behind."""
    g = grid(45, 31)
    fill(g, 0, 14, 44, 16, '=')
    for a in (2, 12, 26, 36):
        room(g, a, 6, a + 6, 12, 'R', a + 3, 13)
        room(g, a, 18, a + 6, 24, 'R', a + 3, 17)
    room(g, 16, 1, 28, 3, 'H', 22, 4)
    fill(g, 22, 5, 22, 13, '=')
    hall_at(g, 22, 15)
    return g


def plan_manor_dining():
    """0.100.348 (owner 2026-12-21 22:13: "add luxurious private dining rooms for each manor resident"): the manor with a
    dining room of 5 by 5 ('D') beside each of its eight fine rooms, both off the main street with a door of their own
    (a door never joins two rooms), a tile of rock between them. The great hall lies behind, up a passage in the middle
    gap; the gap also has room for the northwest stair (layouts.js), 28 west and 7 north of the main stair, which
    stands near the east end of the street."""
    g = grid(67, 31)
    fill(g, 0, 14, 66, 16, '=')
    for a in (2, 16, 38, 52):
        room(g, a, 6, a + 6, 12, 'R', a + 3, 13)
        room(g, a + 8, 8, a + 12, 12, 'D', a + 10, 13)
        room(g, a, 18, a + 6, 24, 'R', a + 3, 17)
        room(g, a + 8, 18, a + 12, 22, 'D', a + 10, 17)
    room(g, 29, 1, 41, 3, 'H', 35, 4)
    fill(g, 35, 5, 35, 13, '=')
    hall_at(g, 59, 15)
    return g


def plan_grand_tavern():
    """0.100.353 (owner 2026-12-21 22:52: "a grand tavern layout with an attached well (fed from above with water into a
    cistern that has an overflow drainage staircase that leads down into a cavern straight down), plus 2x kitchen and
    2x brewery in the same layout and a storage area for food and drink within the tavern"): the tavern hall (35x16,
    'H'), its food and drink piles inside it by the door; the well room ('Q', 7x7) beside it, the well over the cistern
    on the two levels below; on the far side of the main street two kitchens and two breweries ('W', 7x7) with the
    pantry between them and the cellar beside the breweries ('S', 13x7). The water works (intake with a floodgate from
    water above, cistern, overflow through a grate into a drain stair down to the cavern) are claude/tavern-plan.md."""
    g = grid(63, 35)
    fill(g, 0, 21, 62, 23, '=')
    room(g, 14, 4, 48, 19, 'H', 31, 20)
    room(g, 52, 13, 58, 19, 'Q', 55, 20)
    for x0, k in ((2, 'W'), (10, 'W'), (18, 'S'), (32, 'W'), (40, 'W'), (48, 'S')):
        w = 13 if k == 'S' else 7
        room(g, x0, 25, x0 + w - 1, 31, k, x0 + w // 2, 24)
    g[22][36] = 'X'
    return g


def plan_court():
    """The rulers: eight fine rooms round a square walk, a garden hall within."""
    g = grid(47, 47)
    for x in range(10, 37):
        g[10][x] = g[36][x] = '='
    for y in range(10, 37):
        g[y][10] = g[y][36] = '='
    room(g, 12, 12, 34, 34, 'H', 23, 11)
    for x0 in (14, 26):
        room(g, x0, 2, x0 + 6, 8, 'R', x0 + 3, 9)
        room(g, x0, 38, x0 + 6, 44, 'R', x0 + 3, 37)
    for y0 in (14, 26):
        room(g, 2, y0, 8, y0 + 6, 'R', 9, y0 + 3)
        room(g, 38, y0, 44, y0 + 6, 'R', 37, y0 + 3)
    fill(g, 22, 37, 24, 46, '=')  # The way in, between the south rooms.
    hall_at(g, 23, 45)
    return g


def plan_cloister():
    """Any floor of homes: bedrooms round a ring walk, a hall within."""
    g = grid(45, 45)
    for x in range(12, 33):
        g[12][x] = g[32][x] = '='
    for y in range(12, 33):
        g[y][12] = g[y][32] = '='
    room(g, 14, 14, 30, 30, 'H', 22, 13)
    g[31][22] = '+'
    fill(g, 21, 1, 23, 11, '=')
    for x0 in (13, 17, 25, 29):
        room(g, x0, 8, x0 + 2, 10, 'B', x0 + 1, 11)
    for x0 in (13, 17, 21, 25, 29):
        room(g, x0, 34, x0 + 2, 36, 'B', x0 + 1, 33)
    for y0 in (13, 17, 21, 25, 29):
        room(g, 8, y0, 10, y0 + 2, 'B', 11, y0 + 1)
        room(g, 34, y0, 36, y0 + 2, 'B', 33, y0 + 1)
    hall_at(g, 22, 3)
    return g


NEW = {'forum': plan_forum, 'gallery': plan_gallery, 'crossing': plan_crossing, 'parade': plan_parade,
       'guildrow': plan_guildrow, 'vaults': plan_vaults, 'terraces': plan_terraces, 'manor': plan_manor,
       'court': plan_court, 'cloister': plan_cloister, 'manor_dining': plan_manor_dining,
       'grand_tavern': plan_grand_tavern}
NEW_NAMES = {'forum': 'a forum of four great halls', 'gallery': 'a gallery of halls along one street',
             'crossing': 'a crossing with a hall at each end', 'parade': 'a parade hall',
             'guildrow': 'a row of guild workshops', 'vaults': 'a grid of vaults', 'terraces': 'terraces of bedrooms',
             'manor': 'a manor of fine rooms', 'manor_dining': 'a manor of fine rooms, each with its own dining room',
             'grand_tavern': 'a grand tavern with its well, two kitchens, two breweries, a pantry and a cellar', 'court': 'a court of fine rooms round a garden hall',
             'cloister': 'a cloister of cells round a hall', 'necropolis': 'a necropolis of crypt halls'}
WING_PLANS = ('forum', 'gallery', 'crossing')
# Each floor's plans: the new ones, then any approved level plan with room enough (checked by `fits`).
POOLS = {'public': WING_PLANS, 'great': WING_PLANS, 'civic': WING_PLANS, 'guild': WING_PLANS,
         'shops': ('guildrow', 'craftsman', 'C'), 'stores': ('vaults', 'craftsman'),
         'homes': ('terraces', 'B', 'cloister'), 'rulers': ('manor_dining', 'court'), 'drill': ('parade',)}
# 0.100.348: new rulers' floors get the manor with private dining rooms; a floor that chose the old manor keeps it.
NEEDS = {'public': {'wing': 4}, 'great': {'wing': 4}, 'civic': {'wing': 4}, 'guild': {'wing': 4},
         'shops': {'workshops': 25}, 'stores': {'S': 9}, 'homes': {'B': 48}, 'rulers': {'R': 8}, 'drill': {'A': 1}}


def make(key):
    return (NEW.get(key) or PLANS[key])()


def old_plan(key):
    """0.100.225: the plan as it was for a floor laid before the northwest stair: the built-in plan, or the file's
    plan without its stair room."""
    import fortress_levelplan as lp
    built = (globals().get('BUILTIN') or {}).get(key) or lp.BUILTIN.get(key)
    return built() if built else lp.strip_nw(make(key))


def nw_for(skills, floor):
    """0.100.225: a floor whose plan was chosen after the northwest stair came gets it."""
    return bool((((skills.get('floors') or {}).get('plans') or {}).get(floor) or {}).get('nw'))


def name_of(key):
    from fortress_levelplan import NAMES
    return NEW_NAMES.get(key) or NAMES.get(key) or key


def is_wing(s):
    x0, y0, x1, y1 = s['box']
    return x1 - x0 == 12 and y1 - y0 == 12 and len(s['tiles']) == 169


def fits(key, floor):
    from fortress_quarter import fits as shop_spots
    ss = slots(make(key))
    need = NEEDS[floor]
    if 'wing' in need:
        return sum(1 for s in ss if is_wing(s)) >= need['wing']
    if 'workshops' in need:
        return sum(len(shop_spots(s['box'])) for s in ss if s['kind'] in ('W', 'S')) >= need['workshops']
    (kind, count), = need.items()
    return sum(1 for s in ss if s['kind'] == kind) >= count


def pick(floor, leader_key, salt=0):
    """The plan for a floor: among the floor's plans that hold what it needs, the leader of the day's
    temperament (the level plan key fortress_levelplan.choose gives) picks one. Returns (key, why)."""
    pool = [k for k in POOLS[floor] if fits(k, floor)]
    if leader_key in pool:
        return leader_key, 'the leader\'s own plan holds what the floor needs'
    h = int(hashlib.sha1(('%s:%s:%s' % (floor, leader_key, salt)).encode()).hexdigest(), 16)
    key = pool[h % len(pool)]
    return key, 'chosen for a leader of the %s temper' % (leader_key if leader_key not in 'ABC' else 'even')


# --- placing a plan on the map ---------------------------------------------------------------------
class Floor:
    """One plan laid on one level: the stair on `anchor` (the shaft), z its level."""

    def __init__(self, key, anchor, z, g=None, nw=False):
        self.key, self.z, self.nw = key, z, nw
        self.g = g if g is not None else (make(key) if nw else old_plan(key))
        self.at = to_map(self.g, anchor, z)
        self.slots = slots(self.g)
        self.used = set()

    def take(self, kinds, count=1, test=None):
        got = [s for s in self.slots if s['id'] not in self.used and s['kind'] in kinds and (test is None or test(s))][:count]
        if len(got) < count:
            return None
        self.used |= {s['id'] for s in got}
        return got

    def street_tiles(self):
        sx, sy = stair_of(self.g)
        tiles = [(x, y) for x, y in streets(self.g) if (x, y) != (sx, sy)]
        if self.nw:   # 0.100.225: the northwest stair's room and door (its passage is a corridor already)
            from fortress_levelplan import nw_tiles
            got = nw_tiles(self.g)
            if got:
                seen = set(tiles)
                tiles += [t for t in got[1] + got[2] if t not in seen]
        return [self.at(x, y) for x, y in tiles]

    def stairs(self, stack):
        """The main stair (on the shaft, UpDownStair as the mine dug it) and the second stair, its column
        running through every floor of `stack` (top z, bottom z)."""
        sx, sy = stair_of(self.g)
        top, bottom = stack
        dig = 'DownStair' if self.z == top else 'UpStair' if self.z == bottom else 'UpDownStair'
        out = [dict(self.at(sx, sy), dig='UpDownStair'),
               dict(self.at(sx + SECOND_STAIR[0], sy + SECOND_STAIR[1]), dig=dig)]
        if self.nw:   # 0.100.225: the northwest stair, its column through the same floors as the second stair
            from fortress_levelplan import nw_tiles
            got = nw_tiles(self.g)
            if got:
                out.append(dict(self.at(*got[0]), dig=dig))
        return out

    def way(self, s):
        return [self.at(x, y) for x, y in s['way'][1:]] + [self.at(*s['door'])]

    def inside(self, s):
        return [self.at(x, y) for x, y in s['tiles']]

    def area(self, s):
        t = self.inside(s)
        xs, ys = [p['x'] for p in t], [p['y'] for p in t]
        return {'x': min(xs), 'y': min(ys), 'z': self.z, 'w': max(xs) - min(xs) + 1, 'h': max(ys) - min(ys) + 1}

    def wing_at(self, s):
        """(a, b) across and deep from the door to the map, as the old wings were furnished."""
        dx, dy = s['door']
        x0, y0, x1, y1 = s['box']
        o = (0, 1) if dy == y0 - 1 else (0, -1) if dy == y1 + 1 else (1, 0) if dx == x0 - 1 else (-1, 0)
        across = (1, 0) if o[0] == 0 else (0, 1)
        return lambda a, b: self.at(dx + a * across[0] + b * o[0], dy + a * across[1] + b * o[1])

    def wing_record(self, s, name, label, zone=None, furniture=(), pile=None, **extra):
        """A wing hall: its way, door and floor, a zone over it all, furniture at (a, b) or workshops."""
        at = self.wing_at(s)
        rec = {'name': name, 'tiles': self.way(s) + self.inside(s), 'finish': True, 'label': label,
               'furniture': [dict(self.at(*s['door']), type='Door')], 'zones': []}
        area = self.area(s)
        if zone:
            rec['zones'].append(dict(area, code=zone[0], type=zone[1]))
        for f in furniture:
            if f[0] in ('Workshop', 'Furnace'):
                kind, sub, a, b = f[:4]
                c1, c2 = at(a, b), at(a + 2, b + 2)
                rec['furniture'].append({'x': min(c1['x'], c2['x']), 'y': min(c1['y'], c2['y']), 'z': self.z,
                                         'type': kind, 'subtype': sub})
            else:
                kind, a, b = f
                rec['furniture'].append(dict(at(a, b), type=kind))
                if kind == 'Coffin':
                    rec['zones'].append(dict(at(a, b), w=1, h=1, code='T', type='Tomb'))
        if pile:
            rec['stockpiles'] = [dict(area, code=pile)]
        rec.update(extra)
        return rec

    def shops_record(self, rooms, shops, name, label, **extra):
        from fortress_quarter import fits as spots
        rec = {'name': name, 'tiles': [], 'furniture': [], 'finish': True, 'label': label}
        todo = list(shops)
        for s in rooms:
            rec['tiles'] += self.way(s) + self.inside(s)
            rec['furniture'].append(dict(self.at(*s['door']), type='Door'))
            for x, y in spots(s['box']):
                if not todo:
                    break
                shop = todo.pop(0)
                c1, c2 = self.at(x, y), self.at(x + 2, y + 2)
                spec = {'x': min(c1['x'], c2['x']), 'y': min(c1['y'], c2['y']), 'z': self.z, 'type': shop[0], 'subtype': shop[1]}
                if len(shop) > 2:
                    spec['custom'] = shop[2]
                rec['furniture'].append(spec)
        rec.update(extra)
        return rec

    def take_shops(self, count):
        """Rooms enough for `count` 3x3 workshops: workshop rooms first, then storerooms."""
        from fortress_quarter import fits as spots
        got, room_for = [], 0
        for kinds in (('W',), ('S', 'H', 'D', 'M')):
            for s in self.slots:
                if s['id'] in self.used or s['kind'] not in kinds or not spots(s['box']):
                    continue
                got.append(s)
                room_for += len(spots(s['box']))
                if room_for >= count:
                    self.used |= {g['id'] for g in got}
                    return got
        return None

    def bedroom_cells(self, rooms):
        cells_ = []
        for s in rooms:
            inside = self.inside(s)
            door = self.at(*s['door'])
            x0, y0, x1, y1 = s['box']
            mid = self.at((x0 + x1) // 2, (y0 + y1) // 2)
            ring = [self.at(x, y) for x in range(x0 - 1, x1 + 2) for y in range(y0 - 1, y1 + 2)
                    if not (x0 <= x <= x1 and y0 <= y <= y1) and (x, y) != s['door']]
            others = [t for t in inside if (t['x'], t['y']) != (mid['x'], mid['y'])]
            far = sorted(others, key=lambda t: -(abs(t['x'] - door['x']) + abs(t['y'] - door['y'])))
            cells_.append({'tiles': [door] + inside, 'sides': ring, 'zone': dict(mid, w=1, h=1, code='b', type='Bedroom'),
                           'furniture': [dict(door, type='Door'), dict(far[0], type='Bed'),
                                         dict(far[1], type='Cabinet'), dict(far[2], type='Box')]})
        return cells_

    def keep(self):
        """Rock of the plan's ground the floor leaves whole ('x,y,z' keys)."""
        return {'%d,%d,%d' % (self.at(x, y)['x'], self.at(x, y)['y'], self.z)
                for y, row in enumerate(self.g) for x, c in enumerate(row) if c == '#'}


# --- which plan each floor has ---------------------------------------------------------------------
FAMILIES = {
    'city': ('city_streets', 'city_'),
    'great': ('great_streets', 'great'),
    'civic': ('civic_streets', 'civic_', 'guild_streets'),
    'burial': ('burial_',),
    'drill': ('drill_hall',),
}


def begun(skills, family):
    from fortress_rooms import BEGUN
    records = (skills.get('rooms') or {}).get('rooms') or {}
    return any(n.startswith(FAMILIES[family]) and (r or {}).get('status') in BEGUN for n, r in records.items())


def version(skills, family):
    """2 (the approved plans) unless the family's floors were begun the old way before 0.100.97. Kept."""
    memory = skills.setdefault('floors', {})
    v = memory.setdefault('versions', {})
    if family not in v:
        v[family] = 1 if begun(skills, family) else 2
    return v[family]


def leader_key(skills):
    from fortress_levelplan import choose
    city = skills.get('city') or {}
    return choose(city.get('traits') or {}, city.get('values') or {})[0]


def plan_for(skills, floor):
    """The plan key of one floor (chosen once, kept)."""
    memory = skills.setdefault('floors', {})
    plans = memory.setdefault('plans', {})
    if floor not in plans:
        site = ((skills.get('city') or {}).get('site') or {}).get('top_z') or 0
        key, why = pick(floor, leader_key(skills), salt=site)
        plans[floor] = {'plan': key, 'why': why, 'nw': True}   # 0.100.225: laid from now on: the northwest stair
    return plans[floor]['plan']


def stack(skills):
    """The second stair's column: from the drill floor down to the city's lowest floor."""
    site = ((skills.get('city') or {}).get('site') or {})
    if not site.get('top_z'):
        return (0, 0)
    if __import__('fortress_city').stack_above(skills):
        return (site['top_z'] + 5, site['top_z'] - 4)
    # 0.100.157: the stack below the city: its top floor down to the lowest floor laid (0.100.158: none in a cavern).
    import fortress_city as fc
    laid = [z for z in (fc.stack_z(skills, k) for k in range(1, 6)) if z is not None]
    return (site['top_z'], min(laid + [site.get('bottom_z') or site['top_z'] - 4]))


def centre(skills):
    start = __import__('fortress_rooms').deep_start(skills)  # 0.100.156: the stair in use.
    if not start:
        return None
    return {'x': __import__('fortress_rooms').mine_x(skills, start), 'y': start['y']}


def wing_floor(skills, floor, z):
    c = centre(skills)
    return Floor(plan_for(skills, floor), c, z, nw=nw_for(skills, floor)) if c else None


def wings(f):
    """The floor's four wing halls, in the plan's order (the old wing slots 0-3)."""
    return [s for s in f.slots if is_wing(s)][:4]


def streets_record(f, skills, name, label, **extra):
    rec = {'name': name, 'tiles': f.stairs(stack(skills)) + f.street_tiles(), 'finish': True, 'label': label}
    rec.update(extra)
    return rec


# --- the burial floor ------------------------------------------------------------------------------
CRYPTS = 10     # Crypt halls along the street: the catacomb's four, then crypt halls 1-6.


def necropolis(kind):
    """The burial floor's grid for a hall of shape `kind` (fortress_burial.shape): the hall behind its
    door at the street's west end, five crypt halls of 15 by 15 either side of the street east."""
    from fortress_burial import shape
    floor = set(shape(kind)[0]) | {(0, 0)}
    for u, v in sorted(floor):  # Cells touching only at a corner (the sunburst's rays) joined into one hall.
        for a, b in ((1, 1), (1, -1)):
            if (u + a, v + b) in floor and (u + a, v) not in floor and (u, v + b) not in floor:
                floor.add((u + a, v))
    near = [u for u, v in floor if abs(v) <= 2]
    east = max(near)
    us = [u for u, _ in floor]
    vs = [v for _, v in floor]
    west = -min(us)
    reach = max(abs(v) for v in vs)
    H = max(2 * reach + 7, 41)
    sy = H // 2
    hx = west + 3                        # The hall's centre.
    sx = hx + east + 4                   # Its east edge, the door, the street's end, then the stair hall.
    W = sx + 4 + 16 * (CRYPTS // 2) + 2
    g = grid(W, H)
    for u, v in floor:
        g[sy + v][hx + u] = 'G'
    door_row = next(r for r in (0, 1, -1) if (east, r) in floor)
    g[sy + door_row][hx + east + 1] = '+'
    fill(g, hx + east + 2, sy - 1, W - 2, sy + 1, '=')
    for i in range(CRYPTS // 2):
        x0 = sx + 3 + 16 * i
        room(g, x0, sy - 17, x0 + 14, sy - 3, 'T', x0 + 7, sy - 2)
        room(g, x0, sy + 3, x0 + 14, sy + 17, 'T', x0 + 7, sy + 2)
    hall_at(g, sx, sy)
    return g


def burial_floor(skills, kind, z):
    c = centre(skills)
    return Floor('necropolis', c, z, g=necropolis(kind)) if c else None


def crypt_record(f, rooms, name, label):
    rec = {'name': name, 'tiles': [], 'zones': [], 'furniture': [], 'finish': True, 'burial': True, 'urgent': True, 'label': label}
    for s in rooms:
        x0, y0, x1, y1 = s['box']
        rec['tiles'] += f.way(s) + f.inside(s)
        rec['furniture'].append(dict(f.at(*s['door']), type='Door'))
        for gx in range(x0 + 1, x1, 2):
            for gy in range(y0 + 1, y1, 2):
                p = f.at(gx, gy)
                rec['furniture'].append(dict(p, type='Coffin'))
                rec['zones'].append(dict(p, w=1, h=1, code='T', type='Tomb'))
    return rec


def necropolis_centre(kind):
    """The hall's centre (x, y) on the necropolis grid."""
    from fortress_burial import shape
    floor = set(shape(kind)[0]) | {(0, 0)}
    reach = max(abs(v) for _, v in floor)
    return -min(u for u, _ in floor) + 3, max(2 * reach + 7, 41) // 2


# --- the floors' records ---------------------------------------------------------------------------
def city_v2(skills, found, chosen, centre_):
    """The grand city's five floors on the approved plans, by the old room names."""
    from fortress_city import public_halls, WORKSHOPS, STORES, RULERS, FLOORS
    zs = list(range(found['top_z'], found['top_z'] - FLOORS, -1))
    rooms = {}
    tag = {'city': True}
    # Floor 1: the public halls.
    f = Floor(plan_for(skills, 'public'), centre_, zs[0], nw=nw_for(skills, 'public'))
    rooms['city_streets1'] = streets_record(f, skills, 'city_streets1', 'the streets of the grand city\'s public floor (%s)'
                                            % name_of(f.key), **tag)
    public, order = public_halls(chosen)
    for s, kind in zip(wings(f), order):
        code, zone, label, furniture = public[kind]
        rooms['city_' + kind] = f.wing_record(s, 'city_' + kind, label, (code, zone), furniture, **tag)
    if chosen.get('guarded'):
        sx, sy = stair_of(f.g)
        rooms['city_streets1'].setdefault('furniture', []).append(dict(f.at(sx, sy), z=zs[0] + 1, type='Hatch'))
        rooms['city_streets1']['label'] += ', with a hatch over the city stair'
    # Floor 2: workshops, six to a room-set, and the soap maker's.
    f = Floor(plan_for(skills, 'shops'), centre_, zs[1], nw=nw_for(skills, 'shops'))
    rooms['city_streets2'] = streets_record(f, skills, 'city_streets2', 'the streets of the grand city\'s workshop floor (%s)'
                                            % name_of(f.key), **tag)
    for i in range(4):
        got = f.take_shops(6)
        if got:
            rooms['city_shops%d' % (i + 1)] = f.shops_record(got, WORKSHOPS[i * 6:i * 6 + 6], 'city_shops%d' % (i + 1),
                                                             'six workshops of the grand city', **tag)
    got = f.take_shops(1)
    if got:
        rooms['city_soap'] = f.shops_record(got, [('Workshop', 'Custom', 'SOAP_MAKER')], 'city_soap',
                                            'a soap maker\'s workshop', **tag)
    # Floor 3: storage beneath the workshops, and the storeroom for crafts and trinkets.
    f = Floor(plan_for(skills, 'stores'), centre_, zs[2], nw=nw_for(skills, 'stores'))
    rooms['city_streets3'] = streets_record(f, skills, 'city_streets3', 'the streets of the grand city\'s storage floor (%s)'
                                            % name_of(f.key), **tag)
    for i, codes in enumerate(STORES):
        got = f.take(('S',), 2)
        if not got:
            break
        rec = {'name': 'city_store%d' % (i + 1), 'tiles': [], 'furniture': [], 'stockpiles': [], 'finish': True,
               'label': 'two storerooms beneath the workshops', **tag}
        for s, code in zip(got, codes):
            rec['tiles'] += f.way(s) + f.inside(s)
            rec['furniture'].append(dict(f.at(*s['door']), type='Door'))
            rec['stockpiles'].append(dict(f.area(s), code=code))
        rooms[rec['name']] = rec
    got = f.take(('S',), 1)
    if got:
        s = got[0]
        rooms['city_goods'] = {'name': 'city_goods', 'tiles': f.way(s) + f.inside(s), 'finish': True,
                               'furniture': [dict(f.at(*s['door']), type='Door')],
                               'stockpiles': [dict(f.area(s), code='g')],
                               'label': 'a storeroom for crafts and trinkets', **tag}
    # A hen coop (0.100.318; owner 2026-12-21 10:06 "implement everything that is left": nest boxes in a coop) in the
    # next free room of the storage floor (a spare storeroom, or a room the plan drew for a workshop and the floor never
    # used): nest boxes round its walls, away from the door, up to eleven. The hens find them by themselves; the eggs go
    # to the kitchen or hatch. Dug only while hens lay and nest boxes wait (fortress_rooms).
    got = f.take(('S',), 1) or f.take(('W',), 1)
    if got:
        rooms['city_coop'] = coop_record(f, got[0], tag)
    # An apiary (0.100.363; production chains: beekeeping): stone hives round the walls of the next free room, half of
    # them gathered for honeycomb and royal jelly and half left to grow colonies for splitting (gathering ends a
    # colony). Dug only while hives wait in store (fortress_rooms).
    got = f.take(('S',), 1) or f.take(('W',), 1)
    if got:
        rooms['city_apiary'] = apiary_record(f, got[0], tag)
    # Floor 4: homes, twelve bedrooms a set.
    f = Floor(plan_for(skills, 'homes'), centre_, zs[3], nw=nw_for(skills, 'homes'))
    rooms['city_streets4'] = streets_record(f, skills, 'city_streets4', 'the streets of the grand city\'s homes floor (%s)'
                                            % name_of(f.key), **tag)
    for i in range(4):
        got = f.take(('B',), 12)
        if not got:
            break
        ways = [t for s in got for t in f.way(s)[:-1]]
        rooms['city_homes%d' % (i + 1)] = {'name': 'city_homes%d' % (i + 1), 'tiles': ways, 'cells': f.bedroom_cells(got),
                                           'finish': True, 'label': 'twelve private bedrooms in the grand city', **tag}
    # Floor 5: the rulers' fine rooms, two a set, floored in block.
    f = Floor(plan_for(skills, 'rulers'), centre_, zs[4], nw=nw_for(skills, 'rulers'))
    rooms['city_streets5'] = streets_record(f, skills, 'city_streets5', 'the streets of the rulers\' floor (%s)'
                                            % name_of(f.key), **tag)
    for i in range(4):
        got = f.take(('R',), 2)
        if not got:
            break
        rec = {'name': 'city_rulers%d' % (i + 1), 'tiles': [], 'zones': [], 'furniture': [], 'blocks': [], 'for': [],
               'finish': True, 'label': 'two fine rooms for the rulers, floored in one kind of block', **tag}
        for n, s in enumerate(got):
            dining = private_dining(f, s)
            inside = f.inside(s)
            door = f.at(*s['door'])
            x0, y0, x1, y1 = s['box']
            mid = f.at((x0 + x1) // 2, (y0 + y1) // 2)
            far = sorted(inside, key=lambda t: -(abs(t['x'] - door['x']) + abs(t['y'] - door['y'])))
            chair = next(t for t in inside if abs(t['x'] - mid['x']) + abs(t['y'] - mid['y']) == 1)
            rec['tiles'] += f.way(s) + inside
            rec['blocks'] += inside
            rec['furniture'] += [dict(door, type='Door'), dict(far[0], type='Bed'), dict(far[1], type='Cabinet'),
                                 dict(far[2], type='Box'), dict(mid, type='Table'), dict(chair, type='Chair')]
            rec['for'].append(RULERS[(i * 2 + n) % len(RULERS)])
            # 0.100.230: a room given to an officer is their suite: bedroom, office and dining room over the same room,
            # all theirs, with the chests, cabinets, weapon racks and armour stands the post asks for.
            suite = (((skills.get('rooms') or {}).get('noble_suites') or {}).get('city_rulers%d:%d' % (i + 1, n)))
            area = f.area(s)
            owner = suite['unit'] if suite else None
            if dining:
                # 0.100.348: the resident's own dining room beside the fine room, floored in the same block, zoned theirs.
                d_area = f.area(dining)
                d_inside = f.inside(dining)
                rec['tiles'] += f.way(dining) + d_inside
                rec['blocks'] += d_inside
                rec['furniture'] += dining_furniture(f, dining)
                tomb_here = (((skills.get('rooms') or {}).get('noble_tombs') or {}).get('city_rulers%d:%d' % (i + 1, n)))
                if not tomb_here:
                    rec['zones'].append(dict(d_area, code='h', type='DiningHall', **({'owner': owner} if owner else {})))
            if suite:
                rec['zones'] += [dict(area, code='b', type='Bedroom', owner=owner), dict(area, code='o', type='Office', owner=owner)]
                if not dining:
                    rec['zones'].append(dict(area, code='h', type='DiningHall', owner=owner))
                spare = [t for t in far[3:] if t != mid and t != chair]
                extra = (['Box'] * max(0, (suite.get('boxes') or 0) - 1) + ['Cabinet'] * max(0, (suite.get('cabinets') or 0) - 1) +
                         ['Weaponrack'] * (suite.get('racks') or 0) + ['Armorstand'] * (suite.get('stands') or 0))
                rec['furniture'] += [dict(t, type=k) for t, k in zip(spare, extra)]
                rec['for'][-1] = suite.get('code') or rec['for'][-1]
            else:
                tomb = (((skills.get('rooms') or {}).get('noble_tombs') or {}).get('city_rulers%d:%d' % (i + 1, n)))
                if tomb:
                    # 0.100.244: a noble's tomb: the fine engraved room, zoned as her tomb, with a coffin and statues.
                    rec['zones'].append(dict(area, code='T', type='Tomb', owner=tomb['unit']))  # 'T' (0.100.324): 't' is animal training
                    spare = [t for t in far[3:] if t != mid and t != chair]
                    rec['furniture'] += [dict(t, type=k) for t, k in zip(spare, ['Coffin', 'Statue', 'Statue'])]
                    rec['for'][-1] = 'tomb of the ' + (tomb.get('code') or 'noble').lower()
                else:
                    rec['zones'].append(dict(area, code='b', type='Bedroom'))
        rooms[rec['name']] = rec
    return rooms


def private_dining(f, s):
    """0.100.348: the dining room ('D') beside fine room `s` on its own side of the street (the next room east, a tile of
    rock between), taken with it; None on plans without them."""
    x0, y0, x1, y1 = s['box']
    for d in f.slots:
        if d['kind'] != 'D' or d['id'] in f.used:
            continue
        a0, b0, a1, b1 = d['box']
        if a0 == x1 + 2 and (b0 == y0 + 2 or b0 == y0):   # north row: aligned to the street side; south row: same top
            f.used.add(d['id'])
            return d
    return None


def dining_furniture(f, d):
    """A table at the middle with its chair, a statue in each corner, a cabinet for the plate by the door's side wall."""
    x0, y0, x1, y1 = d['box']
    mx, my = (x0 + x1) // 2, (y0 + y1) // 2
    dx, dy = d['door']
    toward = 1 if dy < y0 else -1          # the door is north of the room (south row) or south of it (north row)
    out = [dict(f.at(dx, dy), type='Door'), dict(f.at(mx, my), type='Table'), dict(f.at(mx, my - toward), type='Chair')]
    out += [dict(f.at(x, y), type='Statue') for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))]
    far_y = y1 if toward == 1 else y0
    out.append(dict(f.at(mx, far_y), type='Cabinet'))
    return out


def great_v2(skills, chosen):
    from fortress_greatworks import WORKS
    site = (skills.get('city') or {}).get('site') or {}
    f = wing_floor(skills, 'great', __import__('fortress_city').stack_z(skills, 1))  # 0.100.157
    rooms = {'great_streets': streets_record(f, skills, 'great_streets', 'the streets of the great works floor (%s)'
                                             % name_of(f.key), great=True)}
    halls = wings(f)
    for item in chosen:
        title, _, _, zone, furniture, _ = WORKS[item['key']]
        name = 'great%d' % (item['slot'] + 1)
        rooms[name] = f.wing_record(halls[item['slot']], name, item.get('label') or title, zone, furniture, great=True)
    return rooms


def civic_v2(skills):
    from fortress_civic import floor_z, guild_z, guilds, JAIL_CHAINS, HALL, CRAFT
    f = wing_floor(skills, 'civic', floor_z(skills))
    halls = {0: wings(f)}
    rooms = {'civic_streets': streets_record(f, skills, 'civic_streets', 'the streets of the civic floor (%s)'
                                             % name_of(f.key), civic=True)}
    if not (skills.get('justice') or {}).get('jail_z'):
        rooms['civic_jail'] = f.wing_record(halls[0][0], 'civic_jail', 'the jail', ('j', 'Dungeon'),
                                            [('Chain', a, b) for a, b in JAIL_CHAINS], civic=True)
    rooms['civic_dump'] = f.wing_record(halls[0][1], 'civic_dump', 'the refuse stockpile', pile='y', civic=True)
    gz = guild_z(skills)
    g = wing_floor(skills, 'guild', gz)
    rooms['guild_streets'] = streets_record(g, skills, 'guild_streets', 'the streets of the guild floor (%s)'
                                            % name_of(g.key), civic=True, urgent=True)
    gw = wings(g)
    rooms['civic_dump2'] = g.wing_record(gw[3], 'civic_dump2', 'a second refuse stockpile', pile='y', civic=True, urgent=True)
    for n, profession in enumerate(guilds(skills)):
        fl, hall = (f, halls[0][2 + n]) if n < 2 else (g, gw[n - 2])
        name = 'civic_guild%d' % (n + 1)
        rooms[name] = fl.wing_record(hall, name, 'the guildhall of the %s' % profession.lower().replace('_', ' '),
                                     ('m{location=guildhall profession=%s}' % profession, 'MeetingHall'),
                                     HALL + CRAFT.get(profession, []), civic=True)
    return rooms


def drill_v2(skills, z):
    from fortress_drill import SQUAD
    f = wing_floor(skills, 'drill', z)
    s = f.take(('A',))[0]
    area = f.area(s)
    n = len(s['tiles'])
    return {'drill_hall': {'name': 'drill_hall', 'tiles': f.stairs(stack(skills)) + f.way(s) + f.inside(s),
                           'furniture': [dict(f.at(*s['door']), type='Door')],
                           'zones': [dict(area, code='B', type='Barracks')], 'finish': False, 'urgent': True,
                           'label': 'the drill hall (%d open tiles: room for %d squads of %d)' % (n, n // SQUAD, SQUAD)}}


def burial_v2(skills, kind, z):
    from fortress_burial import shape, NAMES, CRYPT_HALLS
    f = burial_floor(skills, kind, z)
    hx, hy = necropolis_centre(kind)
    _, coffins, statues, slabs = shape(kind)
    hall = f.take(('G',))[0]
    at = lambda p: f.at(hx + p[0], hy + p[1])
    rooms = {'burial_streets': {'name': 'burial_streets', 'tiles': f.stairs(stack(skills)) + f.street_tiles(),
                                'finish': True, 'burial': True, 'urgent': True,
                                'label': 'the street of the floor of the dead (%s)' % name_of('necropolis')},
             'burial_hall': {
        'name': 'burial_hall', 'tiles': f.way(hall) + f.inside(hall),
        'zones': [dict(at(p), w=1, h=1, code='T', type='Tomb') for p in coffins],
        'furniture': [dict(f.at(*hall['door']), type='Door')] + [dict(at(p), type='Coffin') for p in coffins] +
                     [dict(at(p), type='Statue') for p in statues] + [dict(at(p), type='Slab') for p in slabs],
        'finish': True, 'burial': True, 'shape': kind, 'urgent': True,
        'label': '%s behind its own door, the floor of the dead (a necropolis)' % NAMES[kind]}}
    crypts = sorted((s for s in f.slots if s['kind'] == 'T'), key=lambda s: (s['box'][0], s['box'][1]))
    rooms['burial_catacomb'] = crypt_record(f, crypts[:4], 'burial_catacomb',
                                            'the catacomb: four crypt halls beside the hall of the dead, 196 tombs')
    for k in range(1, CRYPT_HALLS + 1):
        rooms['burial_crypt%d' % k] = crypt_record(f, crypts[3 + k:4 + k], 'burial_crypt%d' % k,
                                                   'crypt hall %d of %d, 49 tombs behind one door' % (k, CRYPT_HALLS))
    return rooms


# 0.100.210: deep-floor plans from the layouts file (type "floors"; "levels" plans may serve deep floors too). The
# file's plans replace or add to NEW; each plan's "pools" say which floors it may serve, and when the file holds both
# grid types those tags are the pools. Built-ins stay as builders for floors already laid.
BUILTIN = dict(NEW)
BUILTIN_NAMES = dict(NEW_NAMES)
BUILTIN_POOLS = {k: tuple(v) for k, v in POOLS.items()}


def from_files(path=None):
    from fortress_layout_bundle import grid_entries
    import fortress_levelplan as lp
    lp.from_files(path)
    NEW.clear()
    NEW.update(BUILTIN)
    NEW_NAMES.clear()
    NEW_NAMES.update(BUILTIN_NAMES)
    POOLS.clear()
    POOLS.update(BUILTIN_POOLS)
    floors = grid_entries('floors', path)
    levels = grid_entries('levels', path)
    if floors is None or levels is None:
        return
    pools = {k: [] for k in BUILTIN_POOLS}
    for key, name, rows, tags in floors:
        if lp.grid_problems([list(r) for r in rows]):
            continue
        rows = [''.join(r) for r in lp.reach_edges(rows)[0]]   # 0.100.350: hallways carried to the plan's edges
        NEW[key] = (lambda rows=rows: [list(r) for r in rows])
        NEW_NAMES[key] = name
        for t in tags:
            pools[t].append(key)
    for key, name, rows, tags in levels:
        if key in lp.OFFERED:
            for t in tags:
                pools[t].append(key)
    for floor, keys in pools.items():
        old = [k for k in BUILTIN_POOLS[floor] if k in keys]  # the built-in order first: picks stay as they were
        keys = old + [k for k in keys if k not in old]
        if keys:  # a floor with no plan left keeps the built-in pool, so it can always be built
            POOLS[floor] = tuple(keys)


from_files()

def apiary_record(f, s, tag, most=8):
    """The apiary (0.100.363): the hen coop's shape with hives; every other hive is gathered (`gather`)."""
    rec = coop_record(f, s, tag, most)
    hives = []
    for i, t in enumerate(x for x in rec['furniture'] if x['type'] == 'NestBox'):
        hives.append(dict(t, type='Hive', gather=(i % 2 == 0)))
    rec.update(name='city_apiary', label='an apiary of stone hives',
               furniture=[x for x in rec['furniture'] if x['type'] != 'NestBox'] + hives)
    return rec


def coop_record(f, s, tag, most=11):
    """The hen coop (0.100.318): a storeroom slot with nest boxes on the tiles against its walls, the door's"""
    """neighbours left free."""
    inside = f.inside(s)
    cells = {(t['x'], t['y']) for t in inside}
    door = f.at(*s['door'])
    def walled(t):
        return any((t['x'] + dx, t['y'] + dy) not in cells for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    near = lambda t: max(abs(t['x'] - door['x']), abs(t['y'] - door['y'])) <= 1
    boxes = sorted((t for t in inside if walled(t) and not near(t)),
                   key=lambda t: -(abs(t['x'] - door['x']) + abs(t['y'] - door['y'])))[:most]
    return {'name': 'city_coop', 'tiles': f.way(s) + inside, 'finish': True,
            'furniture': [dict(door, type='Door')] + [dict(t, type='NestBox') for t in boxes],
            'label': 'a hen coop with nest boxes', **tag}
