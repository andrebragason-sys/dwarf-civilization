"""Districts grown sideways from the floors we have (0.100.186; owner 2026-12-16 23:53, approved 2026-12-17 00:37).

"we should never be building more below the cavern ... we should be extending the floor layouts we already have, for
example, a civic center layout for a floor, could and should have living quarter layouts out from it". The layouts are
those of the districts page (claude/districts-plan.md): a 64x31 block east of a floor, its 3-wide main street carrying
the floor's own street on east, the feature rooms north of it and compact 2x2 homes on side streets south of it.

Every room is walled (the rock round it), entered by one door, with a tile of rock between rooms; `check` proves that
every room is reached from the street before anything is planned. Barracks, guild halls and temple come in three
layouts each, chosen by fortress_architect for the dwarves who will use them; the civic centre has one.
"""
W, H, STREET = 64, 31, 13     # the district's size and the top row of its main street (rows 13-15)

# Floor -> (district name, the district kinds it may hold). z129 is the city's workshop floor at Brassvessels.
DISTRICTS = {'civic': {'floor_offset': -1, 'label': 'the civic centre'}}


class Grid:
    def __init__(self):
        self.g = [['R'] * W for _ in range(H)]
        self.rooms, self.homes = [], []

    def fill(self, x, y, w, h, c):
        for j in range(y, y + h):
            for i in range(x, x + w):
                if 0 <= j < H and 0 <= i < W:
                    self.g[j][i] = c

    def street(self, x, y, w, h):
        self.fill(x, y, w, h, 'S')

    def room(self, name, x, y, w, h, door, label, furniture=(), zone=None, pile=None):
        self.fill(x, y, w, h, 'F')
        self.g[door[1]][door[0]] = 'D'
        self.rooms.append({'name': name, 'box': (x, y, w, h), 'door': door, 'label': label, 'furniture': list(furniture),
                           'zone': zone, 'pile': pile})

    def home(self, x, y, door):
        self.fill(x, y, 2, 2, 'F')
        self.g[door[1]][door[0]] = 'D'
        self.homes.append({'box': (x, y, 2, 2), 'door': door,
                           'furniture': [('Bed', x, y), ('Cabinet', x + 1, y + 1), ('Box', x, y + 1)]})

    def side_street(self, sx, y0, rows, sides='both'):
        self.street(sx, y0, 3, rows * 3 + 1)
        for r in range(rows):
            y = y0 + 1 + r * 3
            if sides != 'e':
                self.home(sx - 3, y, (sx - 1, y))
            if sides != 'w':
                self.home(sx + 4, y, (sx + 3, y))


def civic():
    """The civic centre: the jail, the sheriff's office, the refuse room, two guildhalls; homes south of the street."""
    d = Grid()
    d.street(0, STREET, W, 3)
    d.room('jail', 3, 3, 13, 9, (9, 12), 'the jail', [('Chain', x, 3) for x in range(4, 15, 2)], zone=('j', 'Dungeon'))
    d.room('sheriff', 19, 7, 5, 5, (21, 12), "the sheriff's office", [('Table', 20, 8), ('Chair', 21, 8), ('Box', 23, 7)],
           zone=('o', 'Office'))
    d.room('refuse', 27, 5, 11, 7, (32, 12), 'the refuse room', pile='y')
    d.room('guild1', 41, 3, 9, 9, (45, 12), 'a guildhall', [('Table', 42, 5), ('Chair', 43, 5), ('Table', 47, 9),
                                                            ('Chair', 48, 9), ('Statue', 45, 4), ('Box', 41, 3)])
    d.room('guild2', 53, 3, 9, 9, (57, 12), 'a guildhall', [('Table', 54, 5), ('Chair', 55, 5), ('Table', 59, 9),
                                                            ('Chair', 60, 9), ('Statue', 57, 4), ('Box', 53, 3)])
    for sx in (8, 24, 40, 56):
        d.side_street(sx, STREET + 3, 4)
    return d


LAYOUTS = {'civic': civic}


def check(d):
    """Tiles not reached from the main street's west end through doors (should be none)."""
    seen = {(0, STREET + 1)}
    todo = [(0, STREET + 1)]
    while todo:
        x, y = todo.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < W and 0 <= ny < H and d.g[ny][nx] != 'R' and (nx, ny) not in seen:
                seen.add((nx, ny))
                todo.append((nx, ny))
    return [(x, y) for y in range(H) for x in range(W) if d.g[y][x] != 'R' and (x, y) not in seen]


def records(name, d, x0, y0, z, label):
    """Room records for the rooms service: the district's streets, each feature room, and the homes in one record.
    (x0, y0) is where the district's top-left lies on the map; its main street meets the floor's at row y0 + 13."""
    at = lambda x, y: {'x': x0 + x, 'y': y0 + y, 'z': z}
    out = {}
    streets = [at(x, y) for y in range(H) for x in range(W) if d.g[y][x] == 'S']
    out['%s_streets' % name] = {'name': '%s_streets' % name, 'tiles': streets, 'finish': True, 'district': name,
                                'label': 'the streets of %s (z%d)' % (label, z)}
    for r in d.rooms:
        x, y, w, h = r['box']
        rec = {'name': '%s_%s' % (name, r['name']), 'finish': True, 'district': name, 'label': '%s, in %s' % (r['label'], label),
               'tiles': [at(i, j) for j in range(y, y + h) for i in range(x, x + w)] + [at(*r['door'])],
               'furniture': [dict(at(*r['door']), type='Door')] + [dict(at(fx, fy), type=k) for k, fx, fy in r['furniture']]}
        area = dict(at(x, y), w=w, h=h)
        if r['zone']:
            rec['zones'] = [dict(area, code=r['zone'][0], type=r['zone'][1])]
        if r['pile']:
            rec['stockpiles'] = [dict(area, code=r['pile'])]
        out[rec['name']] = rec
    homes = {'name': '%s_homes' % name, 'finish': True, 'district': name, 'tiles': [], 'furniture': [], 'zones': [],
             'label': 'the homes of %s (%d)' % (label, len(d.homes))}
    for hm in d.homes:
        x, y, w, h = hm['box']
        homes['tiles'] += [at(i, j) for j in range(y, y + h) for i in range(x, x + w)] + [at(*hm['door'])]
        homes['furniture'] += [dict(at(*hm['door']), type='Door')] + [dict(at(fx, fy), type=k) for k, fx, fy in hm['furniture']]
        homes['zones'].append(dict(at(x, y), w=2, h=2, code='b', type='Bedroom'))
    out[homes['name']] = homes
    return out


def placed(skills):
    """The districts laid on the map: east of each host floor, its main street meeting the floor's at the stair's row.
    Only the civic centre for now (z129 at Brassvessels: the city's workshop floor, which stands over the cavern)."""
    site = ((skills.get('city') or {}).get('site') or {})
    top = site.get('top_z')
    start = __import__('fortress_rooms').deep_start(skills)
    if not (top and start):
        return {}
    from fortress_rooms import city_rooms
    out = {}
    z = top - 1   # the workshop floor
    edge = max((t['x'] for r in city_rooms(skills).values() for t in r.get('tiles') or [] if t.get('z') == z), default=None)
    if edge is None:
        return {}
    d = civic()
    if check(d):
        return {}
    # 'dcivic': apart from the old deep civic floor's records (civic_streets, civic_jail ...), never laid here.
    out.update(records('dcivic', d, edge + 1, start['y'] - STREET - 1, z, DISTRICTS['civic']['label']))
    return out
