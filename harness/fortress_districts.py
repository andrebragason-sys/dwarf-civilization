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


def furn(at, k, fx, fy):
    if k.startswith('Workshop:'):
        return dict(at(fx, fy), type='Workshop', subtype=k.split(':', 1)[1])
    return dict(at(fx, fy), type=k)


def records(name, d, x0, y0, z, label, mirror=False):
    """Room records for the rooms service: the district's streets, each feature room, and the homes in one record.
    (x0, y0) is where the district's top-left lies on the map; its main street meets the floor's at row y0 + 13.
    Mirrored (a district west of its floor), the layout is turned east to west so its street meets the floor's."""
    at = (lambda x, y: {'x': x0 + (W - 1 - x), 'y': y0 + y, 'z': z}) if mirror else (lambda x, y: {'x': x0 + x, 'y': y0 + y, 'z': z})
    out = {}
    streets = [at(x, y) for y in range(H) for x in range(W) if d.g[y][x] == 'S']
    out['%s_streets' % name] = {'name': '%s_streets' % name, 'tiles': streets, 'finish': True, 'district': name,
                                'label': 'the streets of %s (z%d)' % (label, z)}
    for r in d.rooms:
        x, y, w, h = r['box']
        rec = {'name': '%s_%s' % (name, r['name']), 'finish': True, 'district': name, 'label': '%s, in %s' % (r['label'], label),
               'tiles': [at(i, j) for j in range(y, y + h) for i in range(x, x + w)] + [at(*r['door'])],
               'furniture': [dict(at(*r['door']), type='Door')] + [furn(at, k, fx, fy) for k, fx, fy in r['furniture']
                                                                     if k != 'UpDownStair']}
        for k, fx, fy in r['furniture']:   # 0.100.225: the northwest stair is dug, not built
            if k == 'UpDownStair':
                spot = at(fx, fy)
                for t in rec['tiles']:
                    if t == spot:
                        t['dig'] = 'UpDownStair'
        corner = at(x + w - 1, y) if mirror else at(x, y)
        area = dict(corner, w=w, h=h)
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
        homes['zones'].append(dict(at(x + 1, y) if mirror else at(x, y), w=2, h=2, code='b', type='Bedroom'))
    out[homes['name']] = homes
    return out


def strip_nw(d):
    """0.100.225: a district laid before the northwest stair keeps its layout as laid: the stair room, its door and
    its passage go back to rock."""
    for r in [r for r in d.rooms if r['name'] == 'nw_stair']:
        x, y, w, h = r['box']
        for j in range(y, y + h):
            for i in range(x, x + w):
                d.g[j][i] = 'R'
        for i, j in [r['door']] + list(r.get('way') or []):
            d.g[j][i] = 'R'
        d.rooms.remove(r)
    return d


ORDER = (('guilds', 2, 'the guild halls'), ('temple', 3, 'the temple district'), ('barracks', 4, 'the barracks'))
MAP_MARGIN = 2


def where(skills, z, map_w=None, stair_y=35):
    """Where a district goes on level z: (x0, y0, mirror, connector tiles). East of the floor if it fits on the map,
    else west of it (turned east to west). Its main street (3 rows) lines up with three rows of the floor's own street
    and a straight connector runs from the district to that street through rock, never through a room of the floor;
    of the rows that allow it, the nearest the stair's row is taken."""
    import fortress_rules
    map_w = map_w or fortress_rules.MAP_W
    from fortress_rooms import city_rooms
    rooms = city_rooms(skills)
    tiles = [(t['x'], t['y']) for r in rooms.values() for t in r.get('tiles') or [] if t.get('z') == z]
    if not tiles:
        return None
    street = {(t['x'], t['y']) for n, r in rooms.items() if 'streets' in n for t in r.get('tiles') or [] if t.get('z') == z}
    roomy = set(tiles) - street
    lo, hi = min(x for x, _ in tiles), max(x for x, _ in tiles)
    sides = []
    if hi + 1 + W <= map_w - MAP_MARGIN:
        sides.append(('east', hi + 1, False))
    if lo - W >= MAP_MARGIN:
        sides.append(('west', lo - W, True))
    for side, x0, mirror in sides:
        best = None
        for r in range(STREET, H * 4):
            rows = (r, r + 1, r + 2)
            ends = []
            for y in rows:
                xs = [x for x, yy in street if yy == y]
                if not xs:
                    break
                ends.append(min(xs) if side == 'west' else max(xs))
            if len(ends) < 3:
                continue
            path = []
            for y, e in zip(rows, ends):
                span = range(x0 + W, e) if side == 'west' else range(e + 1, x0)
                path += [(x, y) for x in span]
            if any(t in roomy for t in path):
                continue
            # one rock between the connector and any room beside it
            near = {(x, y + d) for x, y in path for d in (-1, 1)} - set(path)
            if any(t in roomy for t in near):
                continue
            d = abs(r + 1 - stair_y)
            if best is None or d < best[0]:
                best = (d, x0, r - STREET, mirror, path)
        if best:
            return {'x0': best[1], 'y0': best[2], 'mirror': best[3], 'connector': [{'x': x, 'y': y, 'z': z} for x, y in best[4]]}
    return None


def placed(skills, map_w=None):
    """The districts laid on the map, each east (or west) of its host floor, its main street meeting the floor's at the
    stair's row: the civic centre (the workshop floor, top - 1), then one at a time, each once the one before is built
    and its layout chosen (fortress_architect): guild halls (the stores floor, top - 2), temple (homes, top - 3),
    barracks (rulers, top - 4). All above the cavern: the city's floors are."""
    site = ((skills.get('city') or {}).get('site') or {})
    top = site.get('top_z')
    start = __import__('fortress_rooms').deep_start(skills)
    if not (top and start):
        return {}
    out = {}
    # The civic centre, as first laid (0.100.186): east of the workshop floor, its street on the stair's row.
    from fortress_rooms import city_rooms
    xs = [t['x'] for r in city_rooms(skills).values() for t in r.get('tiles') or [] if t.get('z') == top - 1]
    if not xs:
        return {}
    d = civic()
    records_ = ((skills.get('rooms') or {}).get('rooms') or {})
    nw = skills.setdefault('district_nw', {})   # 0.100.225: which districts are laid with the northwest stair
    if 'civic' not in nw:
        nw['civic'] = not any(n.startswith('dcivic_') for n in records_)
    if nw['civic']:   # laid from now on: the civic centre as the layouts file has it, with its northwest stair
        try:
            from fortress_layout_files import load_all, from_json
            data = (load_all().get('civic') or {}).get('civic')
            if data:
                d = from_json(data)
        except Exception:
            pass
    if check(d):
        return {}
    # 'dcivic': apart from the old deep civic floor's records (civic_streets, civic_jail ...), never laid here.
    out.update(records('dcivic', d, max(xs) + 1, start['y'] - STREET - 1, top - 1, DISTRICTS['civic']['label']))
    records_ = ((skills.get('rooms') or {}).get('rooms') or {})
    chosen = skills.get('districts') or {}
    before = 'dcivic'
    for kind, down, label in ORDER:
        if not all((records_.get(n) or {}).get('status') == 'done' for n in out if n.startswith(before + '_')):
            break
        layout = (chosen.get(kind) or {}).get('layout')
        if not layout:
            break
        from fortress_district_layouts import LAYOUTS
        from fortress_layout_files import install  # 0.100.205: layouts edited as files
        install()
        if (chosen.get(kind) or {}).get('nw'):
            d = LAYOUTS[kind][layout]()
        else:   # laid before the northwest stair: the layout as it was built
            from fortress_district_layouts import BUILTIN
            make = (BUILTIN.get(kind) or {}).get(layout)
            d = make() if make else strip_nw(LAYOUTS[kind][layout]())
        w = where(skills, top - down, map_w, start['y'])
        if check(d) or not w:
            break
        name = 'd' + kind
        recs = records(name, d, w['x0'], w['y0'], top - down, label, w['mirror'])
        recs[name + '_streets']['tiles'] += w['connector']
        out.update(recs)
        before = name
    return out


def next_choice(skills):
    """The district whose layout must be chosen now (the one before it built), or None."""
    laid = placed(skills)
    records_ = ((skills.get('rooms') or {}).get('rooms') or {})
    chosen = skills.get('districts') or {}
    before = 'dcivic'
    for kind, _, _ in ORDER:
        if not laid or not all((records_.get(n) or {}).get('status') == 'done' for n in laid if n.startswith(before + '_')):
            return None
        if not (chosen.get(kind) or {}).get('layout'):
            return kind
        before = 'd' + kind
    return None
