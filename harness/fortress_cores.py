"""The floor centre cores (0.100.360; owner 2026-12-22 00:23: "the floor center core layout must be a new unique set of
layouts for the center of each floor, this layout should include a large 2x2 staircase at the center (a round or diamond
or square shaped room), it should have 3 offices per floor, bedrooms along its south and north sides, and either hallways
going from north to south + east to west or diagonally (4x wide). make 5 variations on the center core layout, the center
core is what the dwarves dig down to start with and build layouts out from").

A core is 62 by 46: the great stair (2x2 'X') stands in the middle of a stair hall of open floor, square, round or
diamond; four-wide hallways run from it north-south and east-west, or to the four corners, or both; three offices ('O',
5x5) stand closest round the hall; bedrooms ('B', 3x3) line lanes along the north and the south side. Every other layout
on a floor keeps its stairs in its frame's top-left and bottom-left corners (fortress_floor_grid), out of the hallways.
"""
import fortress_levelplan as lp


W, H = 62, 46
CX, CY = 30.5, 22.5            # centre between the four stair tiles


def blank():
    return [['#'] * W for _ in range(H)]


def carve(g, test):
    for y in range(H):
        for x in range(W):
            if test(x - CX, y - CY):
                g[y][x] = '='


def hall(shape, r):
    if shape == 'square':
        return lambda dx, dy: abs(dx) <= r and abs(dy) <= r
    if shape == 'diamond':
        return lambda dx, dy: abs(dx) + abs(dy) <= r + 3
    return lambda dx, dy: dx * dx + dy * dy <= (r + 1.2) ** 2      # round


def cross(dx, dy):
    return abs(dx) <= 2 or abs(dy) <= 2                            # four wide (half-integer offsets)


def diagonals(dx, dy):
    k = W / H
    return abs(dx - dy * k) <= 3.2 or abs(dx + dy * k) <= 3.2        # corner to corner, about four wide


def lanes(g, ys):
    for y0 in ys:
        for y in range(y0, y0 + 3):
            for x in range(0, W):
                g[y][x] = '='


def free(g, x0, y0, x1, y1):
    for y in range(y0 - 1, y1 + 2):
        for x in range(x0 - 1, x1 + 2):
            if not (0 <= x < W and 0 <= y < H) or g[y][x] != '#':
                return False
    return True


def door_for(g, x0, y0, x1, y1):
    """A door tile on the room's ring, beside an open tile, not touching another room."""
    ring = [(x, y0 - 1) for x in range(x0, x1 + 1)] + [(x, y1 + 1) for x in range(x0, x1 + 1)] + \
           [(x0 - 1, y) for y in range(y0, y1 + 1)] + [(x1 + 1, y) for y in range(y0, y1 + 1)]
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    ring.sort(key=lambda t: abs(t[0] - mx) + abs(t[1] - my))
    for x, y in ring:
        nb = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
        if any(0 <= p < W and 0 <= q < H and lp.is_open(g[q][p]) for p, q in nb):
            return x, y
    return None


def place(g, kind, w, h, spots, count):
    n = 0
    for x0, y0 in spots:
        if n >= count:
            break
        x1, y1 = x0 + w - 1, y0 + h - 1
        if not free(g, x0, y0, x1, y1):
            continue
        d = door_for(g, x0, y0, x1, y1)
        if not d:
            continue
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                g[y][x] = kind
        g[d[1]][d[0]] = '+'
        n += 1
    return n


def core(shape, ways, r=9):
    g = blank()
    if 'cross' in ways:
        carve(g, cross)
    if 'diagonal' in ways:
        carve(g, diagonals)
    carve(g, hall(shape, r))
    lanes(g, (6, H - 9))                                            # bedroom lanes, north and south
    for x in (30, 31):
        for y in (22, 23):
            g[y][x] = 'X'                                           # the great stair, two by two
    # Three offices close round the stair hall.
    spots = sorted(((x, y) for x in range(2, W - 6) for y in range(10, H - 14)),
                   key=lambda t: abs(t[0] + 2 - CX) + abs(t[1] + 2 - CY))
    offices = place(g, 'O', 5, 5, spots, 3)
    # Bedrooms (3x3) along the north and south sides: above and below each lane.
    beds = 0
    for y0 in (2, 10, H - 13, H - 5):
        beds += place(g, 'B', 3, 3, [(x, y0) for x in range(1, W - 3)], 99)
    return g, offices, beds


VARIANTS = {
    'core_square_cross': ('square', ('cross',)),
    'core_round_cross': ('round', ('cross',)),
    'core_diamond_cross': ('diamond', ('cross',)),
    'core_diamond_diagonal': ('diamond', ('diagonal',)),
    'core_round_star': ('round', ('cross', 'diagonal')),
}
NAMES = {
    'core_square_cross': 'a square stair hall with four-wide hallways north-south and east-west',
    'core_round_cross': 'a round stair hall with four-wide hallways north-south and east-west',
    'core_diamond_cross': 'a diamond stair hall with four-wide hallways north-south and east-west',
    'core_diamond_diagonal': 'a diamond stair hall with four-wide hallways to the four corners',
    'core_round_star': 'a round stair hall with eight four-wide hallways, straight and to the corners',
}
BUILTIN = {}
for _key, (_shape, _ways) in VARIANTS.items():
    BUILTIN[_key] = (lambda shape=_shape, ways=_ways: core(shape, ways)[0])
CORES = dict(BUILTIN)
CORE_NAMES = dict(NAMES)


def stair_tiles(g):
    return [(x, y) for y, row in enumerate(g) for x, c in enumerate(row) if c == 'X']


def problems(g):
    """The centre core standard: the layout rules (rooms walled, doors only, rock between rooms), one great stair of 2x2
    'X' with open floor all round it, at least three offices ('O'), bedrooms ('B') on both the north and the south side,
    every door reached from the stair, and the hallways carried to the edges."""
    out = list(lp.check(g, stair=False))
    xs = stair_tiles(g)
    if len(xs) != 4 or len({x for x, y in xs}) != 2 or len({y for x, y in xs}) != 2 or \
            max(x for x, y in xs) - min(x for x, y in xs) != 1 or max(y for x, y in xs) - min(y for x, y in xs) != 1:
        out.append('the great stair must be one 2x2 block of X')
        return out
    x0, y0 = min(x for x, y in xs), min(y for x, y in xs)
    ring = [(x, y) for x in range(x0 - 1, x0 + 3) for y in range(y0 - 1, y0 + 3) if (x, y) not in xs]
    if any(not lp.is_open(g[y][x]) for x, y in ring):
        out.append('the great stair needs open floor all round it')
    kinds = [s['kind'] for s in lp.slots(g)]
    if kinds.count('O') < 3:
        out.append('a core holds three offices (%d)' % kinds.count('O'))
    mid = len(g) // 2
    rows = [y for y, row in enumerate(g) for c in row if c == 'B']
    if not any(y < mid for y in rows) or not any(y >= mid for y in rows):
        out.append('a core has bedrooms on its north and its south side')
    from fortress_floor_grid import reachable
    if reachable(g, (x0, y0))[1]:
        out.append('doors the stair does not reach: %d' % len(reachable(g, (x0, y0))[1]))
    H_, W_ = len(g), len(g[0])
    sides = {'north': g[0], 'south': g[H_ - 1], 'west': [r[0] for r in g], 'east': [r[W_ - 1] for r in g]}
    shut = [k for k, line in sides.items() if not any(lp.is_open(c) for c in line)]
    if shut:
        out.append('hallways do not reach the %s edge' % ', '.join(shut))
    return out


def from_files(path=None):
    """The cores of the layouts file (type 'cores'), in place of the built-in ones of the same key; others added."""
    from fortress_layout_bundle import grid_entries
    CORES.clear()
    CORES.update(BUILTIN)
    CORE_NAMES.clear()
    CORE_NAMES.update(NAMES)
    for key, name, rows, _pools in grid_entries('cores', path) or []:
        g = [list(r) for r in rows]
        if problems(g):
            continue
        CORES[key] = (lambda rows=rows: [list(r) for r in rows])
        CORE_NAMES[key] = name


from_files()

