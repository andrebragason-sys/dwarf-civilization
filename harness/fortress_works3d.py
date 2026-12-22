"""Layouts of several floors with a digging order (0.100.371; owner 2026-12-22 10:09: "a mode ... for complex 3d layouts
... where we can assign numbers also to the tiles ... we should be able to design wells and cisterns and liquid systems, so
that things can be dug in the right order without dwarves dying or the fort getting flooded ... a special gold tile marker
for 'continue digging staircase downward' to create water outlets").

A work (type `works3d` in layouts/layouts.js, drawn in the editor's 3D tab) is a list of floors, the top one first, each a
character grid of one size with a table of numbers: the step each tile is dug or built at. This module reads them, finds
what would drown a dwarf or flood the fort (`problems`), and gives the steps in order (`steps`). The editor holds the same
rules in JavaScript; tests/test_fortress_works3d.py keeps the two in step.

Tiles
  # rock       . floor        + door         X stair up and down     v channel: open to the floor below
  O cistern    W well (over a hole)          l lever                 E the way in from the fort (already dug)
  B a wall built up again at its number      f floodgate (the same)  g grate at its number: water passes, creatures do not
  S the tap: the last rock between the works and the water, dug last, from beside it or from the floor above
  G gold: the drain. A stair dug on down from here, past the fort, then sideways and down to a cavern

A channel, a well's hole, a wall, a floodgate and a grate are all dug out as floor with the tiles round them and become what
they are at their number, so a crew can stand in the middle of a pit before it is channelled.

Water in these rules runs along open tiles, slantwise too, and falls through holes and stairs. It rises to the floor above
while no drain is wet, and never above the floor its tap is on. Water that came down from a tap on a higher floor is under
pressure (0.100.374) and climbs back to the tap's floor whatever the drain takes, unless its way holds a place it can only
pass slantwise: that breaks the pressure, as in the game.
"""
OPEN = set('.+XvOWlESGBfg')
WALK = set('.+XOlEGBfgvW')
SHUTS = set('Bf')            # open until their number, shut after it
LATE = set('BfgvW')          # dug as floor with the tiles round them, what they are from their number on
HOLES = set('gvW')           # nobody walks there once they are done
FAR = 10 ** 9
DOWN = set('XGvW')           # water and (stairs) dwarves pass to the floor below
KINDS = {'#': 'rock', '.': 'floor', '+': 'door', 'X': 'stair', 'v': 'channel', 'O': 'cistern', 'W': 'well', 'l': 'lever',
         'E': 'way in', 'B': 'wall built again', 'f': 'floodgate', 'g': 'grate', 'S': 'tap', 'G': 'drain stair'}


class Work:
    def __init__(self, entry):
        self.name = entry.get('name') or entry.get('key')
        self.floors = [f['grid'] for f in entry['floors']]
        self.h, self.w = len(self.floors[0]), len(self.floors[0][0])
        self.order = {}
        for z, f in enumerate(entry['floors']):
            for key, n in (f.get('order') or {}).items():
                x, y = (int(v) for v in key.split(','))
                self.order[(z, x, y)] = int(n)
        self.tiles = {(z, x, y): c for z, g in enumerate(self.floors) for y, row in enumerate(g) for x, c in enumerate(row) if c != '#'}
        for t, c in self.tiles.items():
            if c == 'E':
                self.order[t] = 0
        self.last = max(self.order.values() or [0]) if self.order else 0
        self.redug()

    def redug(self):
        """When each tile is first dug out: its number, or for the LATE ones as soon as a tile beside it is."""
        self.dug = {t: self.order.get(t) for t, c in self.tiles.items() if c not in LATE}
        todo = [t for t, n in self.dug.items() if n is not None]
        while todo:
            t = todo.pop()
            for q in self.beside(t):
                if self.tiles[q] in LATE:
                    n = min(self.dug[t], self.order.get(q, FAR))
                    if self.dug.get(q) is None or n < self.dug[q]:
                        self.dug[q] = n
                        todo.append(q)
        for t, c in self.tiles.items():      # a shaft with rock all round is opened from the channel above it
            if c in LATE and self.dug.get(t) is None and t in self.order:
                self.dug[t] = self.order[t]

    def done(self, t, n):
        return self.order.get(t, FAR) <= n

    def beside(self, t, corners=False):
        z, x, y = t
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) + (((1, 1), (1, -1), (-1, 1), (-1, -1)) if corners else ()):
            if (z, x + dx, y + dy) in self.tiles:
                yield (z, x + dx, y + dy)

    def is_open(self, t, n):
        d = self.dug.get(t)
        return d is not None and d <= n and not (self.tiles[t] in SHUTS and self.done(t, n))

    def water(self, n):
        """The wet tiles once step n is done."""
        wet = {t for t, c in self.tiles.items() if c == 'S' and self.order.get(t) is not None and self.order[t] <= n}
        if not wet:
            return wet
        taps = list(wet)
        top = min(t[0] for t in wet)
        todo = list(wet)
        while True:
            while todo:
                t = todo.pop()
                go = list(self.beside(t, True))
                if self.tiles[t] in DOWN and self.done(t, n):
                    go.append((t[0] + 1, t[1], t[2]))
                for q in go:
                    if q in self.tiles and q not in wet and self.is_open(q, n):
                        wet.add(q)
                        todo.append(q)
            drained = any(self.tiles[t] == 'G' for t in wet)
            for t in (self.pressed(taps, wet, n) if drained else list(wet)):      # no drain, or pressure: it rises
                q = (t[0] - 1, t[1], t[2])
                if q[0] >= top and q in self.tiles and self.tiles[q] in DOWN and q not in wet and self.done(q, n):
                    todo.append(q)
            if not todo:
                return wet
            wet.update(todo)

    def pressed(self, taps, wet, n):
        """The wet tiles joined to a tap by straight steps only: there the water pushes back up to the tap's floor."""
        seen, todo = set(taps), list(taps)
        while todo:
            t = todo.pop()
            go = [q for q in self.beside(t) if q in wet]
            for d, hole in ((1, t), (-1, (t[0] - 1, t[1], t[2]))):
                if self.tiles.get(hole) in tuple(DOWN) and self.done(hole, n) and (t[0] + d, t[1], t[2]) in wet:
                    go.append((t[0] + d, t[1], t[2]))
            for q in go:
                if q not in seen:
                    seen.add(q)
                    todo.append(q)
        return seen

    def walk(self, n, wet=()):
        """Where the crew can stand, from the ways in, once step n is done."""
        seen = {t for t, c in self.tiles.items() if c == 'E' and t not in wet}
        todo = list(seen)
        while todo:
            t = todo.pop()
            go = list(self.beside(t, True))
            for dz in (1, -1):
                q = (t[0] + dz, t[1], t[2])
                if q in self.tiles and self.tiles[q] in 'XG' and self.tiles[t] in 'XG':
                    go.append(q)
            for q in go:
                c = self.tiles[q]
                if q in seen or q in wet or c not in WALK or not self.is_open(q, n) or (c in HOLES and self.done(q, n)):
                    continue
                seen.add(q)
                todo.append(q)
        return seen

    def can_work(self, t, stood):
        """Whether a dwarf standing on one of `stood` can dig or build tile t."""
        z, x, y = t
        if any(q in stood for q in self.beside(t, True)) or t in stood:
            return True
        up = (z - 1, x, y)
        if self.tiles[t] in 'XG' and up in stood and self.tiles[up] in 'XG':
            return True
        if self.tiles[t] == 'X' and self.tiles.get((z + 1, x, y)) == 'X' and (z + 1, x, y) in stood:
            return True       # a stair is dug upwards too
        if up in self.tiles and self.tiles[up] in 'vW' and up in self.order and self.order[up] <= self.order.get(t, FAR):
            return True       # the channel above opens it
        return self.tiles[t] == 'S' and any((z - 1, x + dx, y + dy) in stood for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)


def at(t):
    return '%d,%d on floor %d' % (t[1], t[2], t[0] + 1)


def problems(entry):
    """What is wrong with a work, in words; [] when it can be dug as numbered."""
    try:
        floors = [f['grid'] for f in entry['floors']]
        if not floors or len({(len(g), len(r)) for g in floors for r in g}) != 1:
            return ['Every floor must be the same size.']
    except (KeyError, TypeError):
        return ['This is not a layout of several floors.']
    w = Work(entry)
    out = []
    odd = sorted({c for c in w.tiles.values() if c not in OPEN})
    if odd:
        return ['Unknown tiles: %s.' % ' '.join(odd)]
    if 'E' not in w.tiles.values():
        out.append('There is no way in from the fort (E).')
    bare = [t for t, c in w.tiles.items() if c != 'E' and t not in w.order]
    if bare:
        return out + ['%d tiles have no dig number (first at %s).' % (len(bare), at(min(bare)))]
    for t, c in sorted(w.tiles.items()):
        below = (t[0] + 1, t[1], t[2])
        if c in 'vW' and below not in w.tiles:
            out.append('The %s at %s has rock under it.' % (KINDS[c], at(t)))
        if c == 'X' and not any(w.tiles.get((t[0] + d, t[1], t[2]), '') in ('X', 'G') for d in (1, -1)):
            out.append('The stair at %s leads nowhere: put a stair above or below it.' % at(t))
    taps = [t for t, c in w.tiles.items() if c == 'S']
    drains = [t for t, c in w.tiles.items() if c == 'G']
    first_water = min([w.order[t] for t in taps] or [FAR])
    # Step by step: can the crew get to each tile, and are they dry?
    for n in sorted(set(w.order.values()) - {0}):
        group = [t for t in w.order if w.order[t] == n and w.tiles[t] != 'E']
        wet = w.water(n - 1)
        left = set(group)
        stood = w.walk(n - 1, wet)
        while left:
            ready = {t for t in left if w.can_work(t, stood)}
            if not ready:
                break
            left -= ready
            stood |= {t for t in ready if w.tiles[t] in WALK and w.tiles[t] not in LATE and t not in wet}
        if left:
            t = min(left)
            out.append('Step %d: nobody can %sreach %s at %s.' % (
                n, 'safely ' if n > first_water else '', KINDS[w.tiles[t]], at(t)))
        soaked = [t for t in group if t in wet]
        if soaked:
            out.append('Step %d is dug under water (%s at %s): dwarves would drown. Give the tap a later number.' % (
                n, KINDS[w.tiles[min(soaked)]], at(min(soaked))))
    if taps:
        wet = w.water(w.last)
        entry_wet = [t for t in wet if w.tiles[t] == 'E']
        if entry_wet:
            out.append('The water reaches the way in at %s: the fort would flood. Wall it off (B) or hold it with a floodgate '
                       '(f) before the tap is opened.' % at(min(entry_wet)))
        dry_shod = w.walk(w.last)
        foot = [t for t in wet if w.tiles[t] == 'X' and t in dry_shod]      # a stair walled off from the fort is a water shaft
        if foot and not entry_wet:
            out.append('The water reaches the stair at %s, and only the drain keeps it from climbing to the fort: wall the way '
                       'off (B) before the tap is opened.' % at(min(foot)))
        wells = [t for t in wet if w.tiles[t] == 'W']
        if wells:
            out.append('The water climbs out of the well at %s and floods the room: it comes down from a higher floor under '
                       'pressure. Break the pressure with a step it can only pass slantwise.' % at(min(wells)))
        dry = w.walk(w.last, wet)
        for t in taps:
            if not w.can_work(t, dry):
                out.append('Whoever opens the tap at %s would be caught by the water: open it from the floor above, or from '
                           'behind a wall.' % at(t))
        if not drains:
            out.append('The water has no way out: add a drain (gold) so the cistern cannot run over.')
        elif not any(t in wet for t in drains):
            out.append('The water never reaches the drain at %s.' % at(min(drains)))
        for t in drains:
            if w.order[t] >= first_water:
                out.append('The drain at %s must be dug before the tap is opened.' % at(t))
        for t, c in sorted(w.tiles.items()):
            if c == 'W' and (t[0] + 1, t[1], t[2]) not in wet:
                out.append('The well at %s has no water under it.' % at(t))
    elif any(c in 'WO' for c in w.tiles.values()):
        out.append('There is no tap (S), so no water comes in.')
    return out


def steps(entry):
    """[{n, tiles: [{dz, x, y, kind, do}]}] in digging order. do: dig, stair, channel, build."""
    w = Work(entry)
    out = {}
    def add(n, t, do):
        out.setdefault(n, []).append({'dz': -t[0], 'x': t[1], 'y': t[2], 'kind': KINDS[w.tiles[t]], 'do': do})
    for t, c in sorted(w.tiles.items()):
        if c == 'E':
            continue
        n = w.order[t]
        if c in LATE:
            add(w.dug[t], t, 'dig')
            if c in 'vW':
                add(n, t, 'channel')
            if c != 'v':
                add(n, t, 'build')
        else:
            add(n, t, 'stair' if c in 'XG' else 'dig')
    return [{'n': n, 'tiles': out[n]} for n in sorted(out)]


def number(entry):
    """Give every tile a step: patch by patch outward from the way in, holes and drains next, then grates, wells, walls, and the
    tap last. The floors marked `late` (a water shaft dug upwards) wait until the holes, drains and wells are made. Returns a copy."""
    import copy
    e = copy.deepcopy(entry)
    for f in e['floors']:
        f['order'] = {}
    w = Work(e)
    rank = {'.': 0, '+': 0, 'X': 0, 'O': 0, 'l': 0, 'G': 1, 'v': 2, 'g': 3, 'W': 4, 'B': 5, 'f': 5, 'S': 6}
    w.order = {t: 0 for t, c in w.tiles.items() if c == 'E'}
    left = {t for t in w.tiles if t not in w.order}
    n = 0
    while left:
        w.redug()
        stood = w.walk(n)
        ready = [t for t in left if w.can_work(t, stood)]
        if not ready:
            break
        lead = min(ready, key=lambda t: (4.5 if e['floors'][t[0]].get('late') and rank[w.tiles[t]] < 4 else rank[w.tiles[t]], t))
        n += 1
        patch, todo = {lead}, [lead]                           # the whole patch of one kind on one floor
        while todo:
            t = todo.pop()
            for q in w.beside(t):
                if q in left and q not in patch and w.tiles[q] == w.tiles[lead]:
                    patch.add(q)
                    todo.append(q)
        if w.tiles[lead] in 'vW':                              # a channel opens what is under it
            patch |= {(z + 1, x, y) for z, x, y in patch if (z + 1, x, y) in left and w.tiles[(z + 1, x, y)] not in 'vW'}
        for t in patch:
            w.order[t] = n
        left -= patch
    for z, f in enumerate(e['floors']):
        f['order'] = {'%d,%d' % (x, y): k for (zz, x, y), k in sorted(w.order.items()) if zz == z and k}
    return e


def well_work(wells=1):
    """A well room over a cistern two floors deep, fed from a tap, with a drained overflow; the owner's grand tavern has two."""
    wide = 5 + 4 * (wells - 1)
    W = 18 + wide
    H = 14
    def blank():
        return [['#'] * W for _ in range(H)]
    def fill(g, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                g[y][x] = c
    a, b, c = blank(), blank(), blank()
    x1 = 8 + wide - 1
    fill(a, 8, 3, x1, 7, '.')
    for i in range(wells):
        a[5][10 + 4 * i] = 'W'
    a[8][10] = '+'
    tap = x1 + 6
    fill(a, 3, 9, tap, 9, '.')
    a[9][2] = 'E'
    fill(a, tap, 6, tap, 8, '.')
    a[10][5], a[11][5] = '.', 'X'
    b[11][5] = 'X'
    fill(b, 5, 5, 5, 10, '.')
    b[5][6] = '.'
    b[5][7] = 'B'
    fill(b, 8, 3, x1, 7, 'O')
    fill(b, 9, 4, x1 - 1, 6, 'v')
    fill(b, x1 + 1, 5, tap - 1, 5, '.')
    b[5][tap] = 'S'
    fill(b, x1 - 1, 8, x1 - 1, 9, '.')
    b[10][x1 - 1], b[11][x1 - 1] = 'g', 'G'
    fill(c, 9, 4, x1 - 1, 6, 'O')
    rows = lambda g: [''.join(r) for r in g]
    return number({'key': 'well_cistern' if wells == 1 else 'tavern_cistern',
                   'name': 'a well over a cistern with a drain' if wells == 1 else 'two wells over a tavern cistern with a drain',
                   'floors': [{'name': 'the well room', 'grid': rows(a)}, {'name': 'the cistern and its feed', 'grid': rows(b)},
                              {'name': 'the deep of the cistern', 'grid': rows(c)}]})


def river_work():
    """The well and cistern far below a river: tapped at the river's floor, down a shaft, and past a corner step that takes
    the pressure off before the cistern."""
    low = [[list(r) for r in f['grid']] for f in well_work(1)['floors']]
    W, H = len(low[0][0]), len(low[0])
    low[0][5][18] = 'v'                    # the shaft goes by the well room behind rock
    for y in (6, 7, 8):
        low[0][y][18] = '#'
    low[1][5][18] = '.'
    top, river, brk = ([['#'] * W for _ in range(H)] for _ in range(3))
    top[2][2] = 'E'
    for x in range(3, 17):
        top[2][x] = '.'
    top[3][12] = river[3][12] = brk[3][12] = 'X'
    river[3][13] = river[3][14] = river[3][16] = river[2][17] = river[3][17] = '.'
    river[3][15], river[1][17], river[4][17] = 'B', 'S', 'v'
    brk[3][13] = brk[4][13] = brk[4][14] = brk[4][16] = brk[4][17] = '.'
    brk[4][15], brk[5][18] = 'B', 'v'       # 17,4 and 18,5 touch only at the corner
    names = ('the gallery beside the river', 'the river tap and the shaft', 'the corner that breaks the pressure', 'the well room',
             'the cistern and its feed', 'the deep of the cistern')
    return number({'key': 'river_cistern', 'name': 'a well fed by a river high above, with a pressure break',
                   'floors': [{'name': n, 'grid': [''.join(r) for r in g]} for n, g in zip(names, [top, river, brk] + low)]})


def bank_work(shaft=1):
    """The river-fed well dug wholly from inside the fort (0.100.375): the drain first, then the cistern, then the water shaft
    upwards, so what seeps in from wet stone runs off as the crew climbs; the shaft's foot touches the feed only at a corner,
    which takes the pressure off. The crew leaves, the way is walled, and the tap is cut from the riverbank above. `shaft`:
    how many levels lie between the river's and the corner; the site finder stretches it to the ground."""
    low = [[list(r) for r in f['grid']] for f in well_work(1)['floors']]
    W, H = len(low[0][0]), len(low[0])
    for x in range(11, W):
        low[0][9][x] = '#'
    for y in (6, 7, 8):
        low[0][y][18] = '#'
    low[0][5][18] = low[1][5][18] = 'X'
    bank, river, corner = ([['#'] * W for _ in range(H)] for _ in range(3))
    bank[3][16] = 'E'
    river[3][17], river[4][17] = 'S', 'X'
    corner[4][17] = corner[5][18] = 'X'          # they touch only at the corner
    pipe = [['#'] * W for _ in range(H)]
    pipe[4][17] = 'X'
    floors = [('the riverbank', bank, {}), ('the tap beside the river', river, {'late': True})]
    floors += [('the water shaft', pipe, {'late': True, 'stretch': True})] * shaft
    floors += [('the corner that breaks the pressure', corner, {'late': True})]
    floors += [(n, g, {}) for n, g in zip(('the well room', 'the cistern and its feed', 'the deep of the cistern'), low)]
    return number({'key': 'bank_cistern', 'name': 'a well fed by a river, dug from inside the fort',
                   'floors': [dict({'name': n, 'grid': [''.join(r) for r in g]}, **more) for n, g, more in floors]})


def builtin():
    return [dict(well_work(1), id=0), dict(well_work(2), id=1), dict(river_work(), id=2), dict(bank_work(), id=3)]


def entries(path=None):
    """The works in the layouts file, or the built-in ones when it has none."""
    from fortress_layout_bundle import read_bundle
    return read_bundle(path).get('works3d') or builtin()


# --- the drain on the real map -----------------------------------------------------------------------------------------
def cavern_top(directory, below):
    """The highest floor of the first cavern the fort has found below level `below`, or None (nothing is looked up that the
    dwarves have not seen)."""
    import fortress_depths
    tops = [b['top'] for b in fortress_depths.load(directory)[0] if b['name'].endswith('cavern') and b['top'] < below]
    return max(tops) if tops else None


def wet_levels(directory):
    """[[top, bottom]] of the aquifers the fort has met."""
    import fortress_depths
    return [[b['top'], b['bottom']] for b in fortress_depths.load(directory)[0] if 'wet stone' in b['name']]


def drain_route(steward, snapshot, start, top, keep=(), margin=2, wet=()):
    """The way a gold drain takes: straight down some levels, sideways, and down to the cavern (lua/drain.lua). Read only."""
    import json
    from fortress_ai import ROOT
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'from': start, 'cavern_top': top, 'keep': list(keep), 'margin': margin,
               'wet': [list(w) for w in wet]}
    source = (ROOT / 'lua' / 'drain.lua').read_text(encoding='utf-8')
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + source)
    if 'DRAIN_RESULT:' not in output:
        raise RuntimeError('No drain receipt')
    return json.JSONDecoder().raw_decode(output.split('DRAIN_RESULT:', 1)[1].lstrip())[0]


# --- a place for the river-fed well --------------------------------------------------------------------------------------
def turned(entry):
    """The work's floors turned and mirrored eight ways, as lua/worksite.lua wants them."""
    w = Work(entry)
    out = []
    for flip in (False, True):
        for turn in range(4):
            def move(x, y):
                x = w.w - 1 - x if flip else x
                for _ in range(turn):
                    x, y = -y, x
                return [x, y]
            tap = next(t for t, c in w.tiles.items() if c == 'S')
            doors = {z: next(t for t, c in w.tiles.items() if c == 'E' and t[0] == z) for z in (0, 4)}
            out.append({'tap': move(tap[1], tap[2]), 'river': move(tap[1], tap[2] - 1), 'bank': move(*doors[0][1:]),
                        'door': move(*doors[4][1:]), 'drain': move(*next(t for t, c in w.tiles.items() if c == 'G')[1:]),
                        'tiles': [move(x, y) + [z + 1] for z, x, y in sorted(w.tiles)]})
    return out


def sites(steward, snapshot, river, levels, cavern, wet=(), reach=70, most=8):
    """Places beside the river where bank_work fits, each with its corridor to the halls and its drain's way. Read only."""
    import json
    from fortress_ai import ROOT
    from fortress_autonomy import lua_string
    turns = turned(bank_work())
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'river': river, 'levels': list(levels), 'turns': turns,
               'reach': reach, 'most': most}
    source = (ROOT / 'lua' / 'worksite.lua').read_text(encoding='utf-8')
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + source)
    if 'SITE_RESULT:' not in output:
        raise RuntimeError('No site receipt: %s' % output.strip()[:160])
    got = json.JSONDecoder().raw_decode(output.split('SITE_RESULT:', 1)[1].lstrip())[0]
    good = []
    for s in got.get('sites') or []:
        t = turns[s['turn'] - 1]
        at = {'x': s['ox'] + t['drain'][0], 'y': s['oy'] + t['drain'][1], 'z': s['level'] - 1}
        s['drain'] = drain_route(steward, snapshot, at, cavern, wet=wet)
        s['tiles'] = [[s['ox'] + x, s['oy'] + y, f] for x, y, f in t['tiles']]
        if s['drain'].get('ok'):
            good.append(s)
    return {'tried': got.get('tried'), 'sites': good, 'without_drain': len(got.get('sites') or []) - len(good)}
