"""Levels laid out by the owner's approved plans (0.100.90; owner 2026-12-13: "it also looks like the
construction of the main fort level has not used any of the new approved layouts and looks bad";
asked to apply them all at once, with rule 6).

The approvals (layout page, 2026-12-10; project doc claude/layout-plan.md):
  Rule 1  every room is walled, entered only by doors.
  Rule 2  corridors three wide (five for a main street) on a fixed grid; a room never shares a tile
          line with a corridor.
  Rule 3  one tile of rock between neighbouring rooms.
  Rule 4  set room sizes: bedroom 3x3, office 3x3, workshop 5x5 and up, hall 7x7 and up.
  Rule 5  stairs line up through the levels.
  Rule 6  each new level follows the leader of the day.
  Plans A (city blocks), B (spine and ribs), C (hub floors), and the leader plans martial, proud,
  orderly, sociable, private, craftsman and nature (wary was not approved).

A plan is a character grid, as the layout page drew them: '#' rock, '=' corridor, '+' door, 'X' the
level's stair, letters rooms (H hall or temple, D dining hall or tavern, M hospital, B bedroom,
O office, W workshop, S stockpile or vault, A barracks, F garden court). `check` is the page's
validator; every plan passes it. `slots` turns a grid into rooms (kind, inside, door, the corridor way
from the stair to the door) and `to_map` puts them on the map around a stair.
"""
from collections import deque


def grid(w, h, ch='#'):
    return [[ch] * w for _ in range(h)]


def fill(g, x0, y0, x1, y1, c):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if 0 <= y < len(g) and 0 <= x < len(g[0]):
                g[y][x] = c


def room(g, x0, y0, x1, y1, k, dx=None, dy=None):
    fill(g, x0, y0, x1, y1, k)
    if dx is not None:
        g[dy][dx] = '+'


def cells(g, x0, y0, x1, y1, k, side):
    """Rooms three wide (rock between) along the side that faces the street, up to three deep."""
    if side in ('N', 'S'):
        d = min(3, y1 - y0 + 1)
        ya = y0 if side == 'N' else y1 - d + 1
        x = x0
        while x + 2 <= x1:
            fill(g, x, ya, x + 2, ya + d - 1, k)
            g[y0 - 1 if side == 'N' else y1 + 1][x + 1] = '+'
            x += 4
    else:
        d = min(3, x1 - x0 + 1)
        xa = x0 if side == 'W' else x1 - d + 1
        y = y0
        while y + 2 <= y1:
            fill(g, xa, y, xa + d - 1, y + 2, k)
            g[y + 1][x0 - 1 if side == 'W' else x1 + 1] = '+'
            y += 4


def plan_a():
    W, H = 51, 39
    g = grid(W, H)
    for s in (0, 12, 24, 36, 48):
        fill(g, s, 0, s + 2, H - 1, '=')
    for s in (0, 12, 24, 36):
        fill(g, 0, s, W - 1, s + 2, '=')
    blocks = [(3, 3, 'H'), (15, 3, 'D'), (27, 3, 'M'), (39, 3, 'O4'), (3, 15, 'B4'), (15, 15, 'B4'), (27, 15, 'W'),
              (39, 15, 'S'), (3, 27, 'B4'), (15, 27, 'B4'), (27, 27, 'H'), (39, 27, 'B4')]
    for x, y, k in blocks:
        if k in ('B4', 'O4'):
            c = k[0]
            for dx, dy in ((1, 1), (5, 1), (1, 5), (5, 5)):
                fill(g, x + dx, y + dy, x + dx + 2, y + dy + 2, c)
            for px, py in ((x + 2, y), (x + 6, y), (x + 2, y + 8), (x + 6, y + 8)):
                g[py][px] = '+'
            for px, py in ((x + 2, y + 1), (x + 6, y + 1), (x + 2, y + 7), (x + 6, y + 7)):
                g[py][px] = c
        else:
            fill(g, x + 1, y + 1, x + 7, y + 7, k)
            g[y][x + 4] = '+'
            g[y + 8][x + 4] = '+'
    g[13][13] = 'X'
    return g


def plan_b():
    W, H = 51, 39
    g = grid(W, H)
    fill(g, 0, 17, W - 1, 21, '=')
    ribs = (5, 17, 29, 41)
    for r in ribs:
        fill(g, r, 1, r + 2, 16, '=')
        fill(g, r, 22, r + 2, 37, '=')
        for y in (2, 5, 8, 29, 32, 35):
            fill(g, r - 4, y, r - 2, y + 1, 'B')
            fill(g, r + 4, y, r + 6, y + 1, 'B')
            g[y][r - 1] = '+'
            g[y][r + 3] = '+'
    for i, r in enumerate(ribs[:3]):
        fill(g, r + 4, 11, r + 10, 15, 'HDM'[i])
        g[16][r + 7] = '+'
        fill(g, r + 4, 23, r + 10, 27, 'WSO'[i])
        g[22][r + 7] = '+'
    g[19][25] = 'X'
    return g


def plan_c():
    W = H = 47
    g = grid(W, H)
    fill(g, 21, 0, 25, H - 1, '=')
    fill(g, 0, 21, W - 1, 25, '=')
    g[23][23] = 'X'
    for x, y, k in ((3, 3, 'H'), (27, 3, 'D'), (3, 27, 'M'), (27, 27, 'W')):
        fill(g, x, y, x + 16, y + 16, k)
    for x, y in ((20, 11), (11, 20), (26, 11), (35, 20), (20, 35), (11, 26), (26, 35), (35, 26)):
        g[y][x] = '+'
    return g


def plan_orderly():
    g = grid(41, 41)
    for s in (7, 19, 31):
        fill(g, s, 0, s + 2, 40, '=')
        fill(g, 0, s, 40, s + 2, '=')
    R = ((1, 5), (11, 17), (23, 29), (35, 39))
    for i in range(4):
        for j in range(4):
            (x0, x1), (y0, y1) = R[i], R[j]
            if i in (1, 2) and j in (1, 2):
                k = {(1, 1): 'H', (2, 1): 'D', (1, 2): 'M', (2, 2): 'W'}[(i, j)]
                room(g, x0, y0, x1, y1, k, x1 + 1 if i == 1 else x0 - 1, (y0 + y1) // 2)
            else:
                k = 'O' if j == 0 and i in (1, 2) else 'B'
                side = 'E' if i == 0 else 'W' if i == 3 else 'S' if j == 0 else 'N'
                cells(g, x0, y0, x1, y1, k, side)
    g[20][20] = 'X'
    return g


def plan_sociable():
    g = grid(41, 41)
    fill(g, 10, 10, 30, 30, '=')
    fill(g, 13, 13, 27, 27, '#')
    room(g, 14, 14, 26, 26, 'H')
    for x, y in ((20, 13), (13, 20), (27, 20), (20, 27)):
        g[y][x] = '+'
    fill(g, 19, 0, 21, 9, '=')
    fill(g, 19, 31, 21, 40, '=')
    fill(g, 0, 19, 9, 21, '=')
    fill(g, 31, 19, 40, 21, '=')
    room(g, 13, 1, 17, 8, 'D', 15, 9)
    room(g, 23, 1, 27, 8, 'H', 25, 9)
    room(g, 13, 32, 17, 39, 'M', 15, 31)
    cells(g, 23, 32, 27, 39, 'B', 'N')
    cells(g, 1, 13, 8, 17, 'B', 'E')
    cells(g, 1, 23, 8, 27, 'O', 'E')
    room(g, 32, 13, 39, 17, 'W', 31, 15)
    room(g, 32, 23, 39, 27, 'S', 31, 25)
    g[11][11] = 'X'
    return g


def plan_private():
    g = grid(47, 41)
    fill(g, 0, 19, 46, 21, '=')
    for r in (6, 22, 38):
        fill(g, r, 1, r + 2, 18, '=')
        fill(g, r, 22, r + 2, 39, '=')
        for y in (2, 7, 31, 36):
            fill(g, r - 4, y, r - 2, y + 2, 'B')
            g[y + 1][r - 1] = '+'
            fill(g, r + 4, y, r + 6, y + 2, 'B')
            g[y + 1][r + 3] = '+'
    for r, a, b in ((6, 'H', 'M'), (22, 'D', 'W')):
        room(g, r + 5, 13, r + 11, 17, a, r + 8, 18)
        room(g, r + 5, 23, r + 11, 27, b, r + 8, 22)
    g[20][30] = 'X'
    return g


def plan_proud():
    g = grid(47, 41)
    fill(g, 0, 18, 36, 22, '=')
    room(g, 38, 10, 45, 30, 'O', 37, 20)
    fill(g, 2, 4, 33, 6, '=')
    fill(g, 2, 34, 33, 36, '=')
    for l in (11, 23):
        fill(g, l, 4, l + 2, 36, '=')
    B = ((2, 9), (15, 21), (27, 33))
    for i, (a, b) in enumerate(B):
        room(g, a, 8, b, 16, 'HDH'[i], (a + b) // 2, 17)
        room(g, a, 24, b, 32, 'MWS'[i], (a + b) // 2, 23)
    cells(g, 2, 1, 33, 2, 'B', 'S')
    cells(g, 2, 38, 33, 39, 'B', 'N')
    g[20][5] = 'X'
    return g


def plan_martial():
    g = grid(41, 41)
    fill(g, 18, 0, 22, 40, '=')
    fill(g, 0, 18, 40, 22, '=')
    for x0, y0, dx, dy in ((8, 8, 17, 12), (24, 8, 23, 12), (8, 24, 17, 28), (24, 24, 23, 28)):
        room(g, x0, y0, x0 + 8, y0 + 8, 'A', dx, dy)
    cells(g, 14, 1, 16, 6, 'B', 'E')
    cells(g, 24, 1, 26, 6, 'B', 'W')
    cells(g, 14, 34, 16, 39, 'B', 'E')
    cells(g, 24, 34, 26, 39, 'B', 'W')
    cells(g, 1, 14, 6, 16, 'B', 'S')
    cells(g, 34, 14, 39, 16, 'O', 'S')
    cells(g, 1, 24, 6, 26, 'B', 'N')
    room(g, 34, 24, 39, 26, 'D', 36, 23)
    g[20][20] = 'X'
    return g


def plan_craftsman():
    g = grid(41, 37)
    fill(g, 0, 9, 40, 11, '=')
    fill(g, 0, 27, 40, 29, '=')
    fill(g, 19, 9, 21, 29, '=')
    X = ((1, 5), (7, 11), (13, 17), (23, 27), (29, 33), (35, 39))
    for i, (a, b) in enumerate(X):
        k = 'S' if i % 2 else 'W'
        room(g, a, 3, b, 7, k, (a + b) // 2, 8)
        room(g, a, 13, b, 17, 'W' if i % 2 else 'S', (a + b) // 2, 12)
        room(g, a, 21, b, 25, k, (a + b) // 2, 26)
    cells(g, 1, 31, 39, 33, 'B', 'N')
    g[19][20] = 'X'
    return g


def plan_nature():
    g = grid(43, 21)
    for o in (0, 22):
        fill(g, o + 5, 5, o + 15, 15, '=')
        fill(g, o + 8, 8, o + 12, 12, 'F')
        cells(g, o + 5, 1, o + 15, 3, 'B', 'S')
        cells(g, o + 5, 17, o + 15, 19, 'B', 'N')
    cells(g, 1, 5, 3, 15, 'O', 'E')
    room(g, 39, 5, 41, 15, 'M', 38, 10)
    fill(g, 16, 9, 26, 11, '=')
    room(g, 17, 5, 20, 7, 'D', 18, 8)
    room(g, 17, 13, 20, 15, 'H', 18, 12)
    room(g, 23, 5, 25, 7, 'W', 24, 8)
    room(g, 23, 13, 25, 15, 'S', 24, 12)
    g[10][21] = 'X'
    return g


# Wings (0.100.140; owner 2026-12-15: "in our current fort layout design we never seem to extend the hallways and build
# another layout connected to the previous, lets make that happen, also we need more layouts with compact 2x2 rooms").
# A level's main street is carried out past its edge (a connector three tiles long) into a wing laid against it; the
# wing's own main street continues the level's. The compact layouts hold 2x2 bedrooms (bed, cabinet and chest in three
# corners, the fourth tile free), each with its own door, one tile of rock between rooms, on 3-wide side corridors.
CONNECTOR = 3


def compact_wing(h, y0, y1, w=41):
    """A wing of 2x2 bedrooms, h tall, its main street on rows y0..y1 running edge to edge; side corridors three wide
    every ten tiles, rooms on both sides of each, above and below the main street."""
    g = grid(w, h)
    fill(g, 0, y0, w - 1, y1, '=')
    for r in range(4, w - 6, 10):
        fill(g, r, 1, r + 2, h - 2, '=')
        tops = list(range(1, y0 - 2, 3)) + list(range(y1 + 2, h - 2, 3))
        for y in tops:
            if y + 1 >= y0 - 1 and y <= y1 + 1:
                continue
            if r - 3 >= 1:
                fill(g, r - 3, y, r - 2, y + 1, 'B')
                g[y][r - 1] = '+'
            if r + 5 <= w - 2:
                fill(g, r + 4, y, r + 5, y + 1, 'B')
                g[y][r + 3] = '+'
    return g


def plan_compact():
    """A whole level of 2x2 bedrooms: the compact wing with its stair hall on the main street."""
    g = compact_wing(41, 19, 21)
    g[20][20] = 'X'
    return g


def plan_compact_rows():
    """2x2 bedrooms in rows along two long streets, the stair between them (a second compact layout)."""
    g = grid(41, 41)
    fill(g, 0, 19, 40, 21, '=')                 # The main street.
    for c in (8, 30):
        fill(g, c, 1, c + 2, 39, '=')           # Two long streets crossing it.
        for y in list(range(1, 17, 3)) + list(range(23, 39, 3)):
            fill(g, c - 3, y, c - 2, y + 1, 'B'); g[y][c - 1] = '+'
            fill(g, c + 4, y, c + 5, y + 1, 'B'); g[y][c + 3] = '+'
    fill(g, 19, 1, 21, 39, '=')                 # The middle street, and a row each side of it.
    for y in list(range(1, 17, 3)) + list(range(23, 39, 3)):
        fill(g, 16, y, 17, y + 1, 'B'); g[y][18] = '+'
        fill(g, 23, y, 24, y + 1, 'B'); g[y][22] = '+'
    g[20][20] = 'X'
    return g


WINGS = {'compact': compact_wing}


def exit_band(g, side):
    """The rows (y0, y1) where the level's streets reach its east ('E') or west ('W') edge: three of them, the middle
    of the band nearest the stair's row. None when no street reaches that edge."""
    x = len(g[0]) - 1 if side == 'E' else 0
    rows = [y for y in range(len(g)) if g[y][x] == '=']
    bands, cur = [], []
    for y in rows:
        if cur and y != cur[-1] + 1:
            bands.append(cur)
            cur = []
        cur.append(y)
    if cur:
        bands.append(cur)
    bands = [b for b in bands if len(b) >= 3]
    if not bands:
        return None
    sy = stair_of(g)[1]
    b = min(bands, key=lambda b: abs((b[0] + b[-1]) / 2 - sy))
    mid = (b[0] + b[-1]) // 2
    mid = min(max(mid, b[0] + 1), b[-1] - 1)
    return mid - 1, mid + 1


def compose(base, wings):
    """The level with its wings: [{'plan': 'compact', 'side': 'E'|'W'}, ...], at most one a side. Returns the grid
    and, for each wing in order, its first column in the grid."""
    g = [row[:] for row in base]
    starts = []
    for wing in wings:
        band = exit_band(g, wing['side'])
        if band is None:
            starts.append(None)
            continue
        y0, y1 = band
        h = len(g)
        part = WINGS[wing['plan']](h, y0, y1)
        conn = grid(CONNECTOR, h)
        fill(conn, 0, y0, CONNECTOR - 1, y1, '=')
        if wing['side'] == 'E':
            starts.append(len(g[0]) + CONNECTOR)
            g = [g[y] + conn[y] + part[y] for y in range(h)]
        else:
            shift = len(part[0]) + CONNECTOR
            starts = [s + shift if s is not None else None for s in starts]
            starts.append(0)
            g = [part[y] + conn[y] + g[y] for y in range(h)]
    return g, starts


PLANS = {'A': plan_a, 'B': plan_b, 'C': plan_c, 'orderly': plan_orderly, 'sociable': plan_sociable,
         'private': plan_private, 'proud': plan_proud, 'martial': plan_martial, 'craftsman': plan_craftsman,
         'nature': plan_nature, 'compact': plan_compact, 'compact_rows': plan_compact_rows}
NAMES = {'A': 'city blocks (plan A)', 'B': 'spine and ribs (plan B)', 'C': 'hub floors (plan C)',
         'orderly': 'a mirrored grid (the orderly plan)', 'sociable': 'a ring round the great hall (the sociable plan)',
         'private': 'quiet branches (the private plan)', 'proud': 'a grand avenue (the proud plan)',
         'martial': 'barracks first (the martial plan)', 'craftsman': 'a workshop quarter (the craftsman plan)',
         'nature': 'garden courts (the nature plan)', 'compact': 'compact homes (2x2 bedrooms on side corridors)',
         'compact_rows': 'compact rows (2x2 bedrooms along long streets)'}


def is_room(c):
    return c.isalpha() and c.isupper() and c not in ('X', 'F')


def is_open(c):
    return c in ('=', 'F', 'X', 'n')


# The northwest stair (0.100.225; owner 2026-12-18 08:29: "include one staircase always in the north west end in the
# center of a 3x3 room 3 tiles away from the main hallway"; the stairs line up on every floor, for future builds only).
# 'N' is the 3x3 stair room, its stair at the centre, which is always NW_STAIR from the main stair 'X', so the stair
# lines up through every floor laid from now on; 'n' is its passage to the plan's streets (dug like a corridor), a door
# '+' between. Floors laid before keep their plans as they were: strip_nw() takes the room and its passage away.
# to_map turns a plan as it lays it (plan x runs north-south, plan y east-west), so (-28, -7) in the plan is 28 north and
# 7 west of the main stair in the game: up and left in the plan are the northwest either way.
NW_STAIR = (-28, -7)


def nw_centre(g):
    sx, sy = stair_of(g)
    return sx + NW_STAIR[0], sy + NW_STAIR[1]


def strip_nw(g):
    """The plan as it was before the northwest stair: its room, door and passage turned back to rock."""
    H, W = len(g), len(g[0])
    out = [list(r) for r in g]
    for y in range(H):
        for x in range(W):
            if out[y][x] in 'Nn':
                out[y][x] = '#'
    for y in range(H):
        for x in range(W):
            if out[y][x] == '+' and any(0 <= x + a < W and 0 <= y + b < H and g[y + b][x + a] == 'N'
                                        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                out[y][x] = '#'
    return out


def nw_tiles(g):
    """(stair centre, the room's other tiles, its door and passage) of a plan, or None without a stair room."""
    H, W = len(g), len(g[0])
    room = [(x, y) for y in range(H) for x in range(W) if g[y][x] == 'N']
    if not room:
        return None
    cx, cy = nw_centre(g)
    way = [(x, y) for y in range(H) for x in range(W) if g[y][x] == 'n']
    doors = [(x, y) for y in range(H) for x in range(W) if g[y][x] == '+' and
             any(0 <= x + a < W and 0 <= y + b < H and g[y + b][x + a] == 'N' for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
    return (cx, cy), [t for t in room if t != (cx, cy)], doors + way


def nw_problems(g):
    """The northwest stair standard: one 3x3 room of 'N' centred NW_STAIR from the main stair, with a door."""
    H, W = len(g), len(g[0])
    room = {(x, y) for y in range(H) for x in range(W) if g[y][x] == 'N'}
    try:
        cx, cy = nw_centre(g)
    except ValueError:
        return []
    want = {(cx + a, cy + b) for a in (-1, 0, 1) for b in (-1, 0, 1)}
    if room != want:
        return ['the northwest stair room must be the 3x3 of N centred at %d,%d in the plan (%d left and %d up from the main '
                'stair; laid on the map that is %d north and %d west)' % (cx, cy, -NW_STAIR[0], -NW_STAIR[1], -NW_STAIR[0], -NW_STAIR[1])]
    return []


def components(g):
    H, W = len(g), len(g[0])
    comp = [[-1] * W for _ in range(H)]
    found = []
    for y in range(H):
        for x in range(W):
            if is_room(g[y][x]) and comp[y][x] < 0:
                k, tiles, stack = g[y][x], [], [(x, y)]
                comp[y][x] = len(found)
                while stack:
                    a, b = stack.pop()
                    tiles.append((a, b))
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        p, q = a + dx, b + dy
                        if 0 <= p < W and 0 <= q < H and g[q][p] == k and comp[q][p] < 0:
                            comp[q][p] = len(found)
                            stack.append((p, q))
                found.append({'kind': k, 'tiles': sorted(tiles)})
    return comp, found


def check(g, stair=True):
    """The layout page's validator: rooms never touch another room or a corridor; each room has a door
    from a corridor, and no door joins two rooms."""
    H, W = len(g), len(g[0])
    comp, rooms = components(g)
    bad, doors = [], [0] * len(rooms)
    for y in range(H):
        for x in range(W):
            c = g[y][x]
            nb = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= x + dx < W and 0 <= y + dy < H]
            if is_room(c):
                for p, q in nb:
                    d = g[q][p]
                    if is_room(d) and comp[q][p] != comp[y][x]:
                        bad.append('rooms touch %d,%d' % (x, y))
                    if is_open(d):
                        bad.append('room open to street %d,%d' % (x, y))
            if c == '+':
                rs = {comp[q][p] for p, q in nb if is_room(g[q][p])}
                street = any(is_open(g[q][p]) for p, q in nb)
                if len(rs) == 1 and street:
                    doors[next(iter(rs))] += 1
                elif len(rs) > 1:
                    bad.append('door joins two rooms %d,%d' % (x, y))
                elif not rs and not street:
                    bad.append('door in rock %d,%d' % (x, y))
    bad += ['room without door #%d' % i for i, d in enumerate(doors) if not d]
    if stair:
        bad += stair_breaches(g)
    return bad


def stair_breaches(g):
    """The stair standard (owner 2026-12-14, "a proper plan for staircases that will work with other designs"):
    one main stair 'X' in a 3x3 hall of open floor, so a floor of any plan stands on a floor of any other plan with
    the main stair on the shaft and the second stair (SECOND_STAIR from it) lined up in every hall."""
    xs = [(x, y) for y, row in enumerate(g) for x, c in enumerate(row) if c == 'X']
    if len(xs) != 1:
        return ['plan has %d main stairs (one wanted)' % len(xs)]
    sx, sy = xs[0]
    out = []
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            x, y = sx + dx, sy + dy
            if not (0 <= y < len(g) and 0 <= x < len(g[0])) or not is_open(g[y][x]):
                out.append('stair hall closed at %d,%d' % (x, y))
    return out


SECOND_STAIR = (1, 1)   # Grid offset from the main stair; inside the 3x3 hall on every plan.


def second_stair(g):
    sx, sy = stair_of(g)
    return sx + SECOND_STAIR[0], sy + SECOND_STAIR[1]


def stair_of(g):
    for y, row in enumerate(g):
        for x, c in enumerate(row):
            if c == 'X':
                return x, y
    raise ValueError('plan without a stair')


def slots(g):
    """Rooms of a grid: kind, inside tiles, door, and the corridor way (tiles) from the stair to the door."""
    H, W = len(g), len(g[0])
    comp, rooms = components(g)
    sx, sy = stair_of(g)
    # Corridor distances from the stair, to find each door's way.
    prev, seen, queue = {}, {(sx, sy)}, deque([(sx, sy)])
    while queue:
        a, b = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p, q = a + dx, b + dy
            if 0 <= p < W and 0 <= q < H and (p, q) not in seen and is_open(g[q][p]):
                seen.add((p, q))
                prev[(p, q)] = (a, b)
                queue.append((p, q))
    out = []
    for i, r in enumerate(rooms):
        door = None
        for x, y in ((x, y) for y in range(H) for x in range(W) if g[y][x] == '+'):
            near = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
            if any(0 <= p < W and 0 <= q < H and comp[q][p] == i for p, q in near):
                street = next(((p, q) for p, q in near if (p, q) in seen), None)
                if street:
                    door = (x, y, street)
                    break
        if door is None:
            continue
        way, at = [], door[2]
        while at != (sx, sy):
            way.append(at)
            at = prev[at]
        way.append((sx, sy))
        xs = [t[0] for t in r['tiles']]
        ys = [t[1] for t in r['tiles']]
        out.append({'id': i, 'kind': r['kind'], 'tiles': r['tiles'], 'door': door[:2], 'way': list(reversed(way)),
                    'box': (min(xs), min(ys), max(xs), max(ys))})
    return out


def streets(g):
    """Every corridor tile reachable from the stair (and the stair)."""
    H, W = len(g), len(g[0])
    sx, sy = stair_of(g)
    seen, queue = {(sx, sy)}, deque([(sx, sy)])
    while queue:
        a, b = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p, q = a + dx, b + dy
            if 0 <= p < W and 0 <= q < H and (p, q) not in seen and is_open(g[q][p]):
                seen.add((p, q))
                queue.append((p, q))
    return sorted(seen)


def _choose(traits, values, level_index=0):
    """The plan for a level, after the leader of the day (rule 6). Precedence martial, proud, orderly,
    sociable, private, craftsman, nature (the doc's triggers; wary was not approved); otherwise plans
    A, B and C in turn by level. Returns (plan key, why)."""
    t = lambda k: (traits or {}).get(k, 50)
    v = lambda k: (values or {}).get(k, 0)
    if v('MARTIAL_PROWESS') >= 25:
        return 'martial', 'the leader values martial prowess'
    if t('IMMODESTY') >= 60 or t('VANITY') >= 60 or t('AMBITION') >= 65:
        return 'proud', 'the leader is proud'
    if t('ORDERLINESS') >= 60:
        return 'orderly', 'the leader is orderly'
    if t('GREGARIOUSNESS') >= 60:
        return 'sociable', 'the leader is sociable'
    if t('PRIVACY') >= 60 or t('BASHFUL') >= 60:
        return 'private', 'the leader keeps to themselves'
    if v('CRAFTSMANSHIP') >= 25:
        return 'craftsman', 'the leader values craftsmanship'
    if v('NATURE') >= 25:
        return 'nature', 'the leader loves nature'
    key = 'ABC'[level_index % 3]
    return key, 'an even-tempered leader: %s' % NAMES[key]


def choose(traits, values, level_index=0):
    """0.100.210: as `_choose`, but only among the level plans the layouts file still offers (a plan the owner
    removed in the editor gives way to the next of A, B and C, then to the file's first plan)."""
    key, why = _choose(traits, values, level_index)
    if not OFFERED or key in OFFERED:
        return key, why
    for k in ('ABC'[(level_index + i) % 3] for i in range(3)):
        if k in OFFERED:
            return k, why + '; that plan was removed, so %s' % NAMES.get(k, k)
    return OFFERED[0], why + '; that plan was removed, so %s' % NAMES.get(OFFERED[0], OFFERED[0])


def to_map(g, anchor, z):
    """A function from grid (x, y) to map tiles: the grid's stair lands on `anchor` (x, y)."""
    sx, sy = stair_of(g)

    def at(x, y, zz=None):
        return {'x': anchor['x'] + (y - sy), 'y': anchor['y'] + (x - sx), 'z': z if zz is None else zz}
    return at


# 0.100.210: the owner edits the level plans in layouts/editor.html (type "levels" in layouts/layouts.js). The file's
# plans replace the built-in ones of the same key and add new ones; the built-ins stay as builders, so a level already
# laid out by a plan later removed from the file can still be finished. OFFERED: the keys the file offers.
def unjoined(g):
    """Corridor, court and door tiles no walk from the main stair reaches."""
    H, W = len(g), len(g[0])
    sx, sy = stair_of(g)
    seen, todo = {(sx, sy)}, [(sx, sy)]
    while todo:
        a, b = todo.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p, q = a + dx, b + dy
            if 0 <= p < W and 0 <= q < H and (p, q) not in seen and (is_open(g[q][p]) or g[q][p] == '+'):
                seen.add((p, q))
                todo.append((p, q))
    return [(x, y) for y in range(H) for x in range(W) if (is_open(g[y][x]) or g[y][x] == '+') and (x, y) not in seen]


def grid_problems(g):
    """Everything that keeps a plan from the file out of use: the layout page's checks, the stair standard, and
    corridors cut off from the stair."""
    bad = check(g) + nw_problems(g)
    if not bad and unjoined(g):
        bad.append('%d corridor tiles are not joined to the stair' % len(unjoined(g)))
    return bad


BUILTIN = dict(PLANS)
BUILTIN_NAMES = dict(NAMES)
OFFERED = []


def reach_edges(rows):
    """0.100.350 (owner 2026-12-21 22:16: "for all layouts, make sure the hallways coming from the center reach the edges of
    the layout so they can connect with other layout hallways"): every corridor run that ends in rock short of the plan's
    edge is carried straight on to the edge, as wide as it is, unless that would bring a corridor against a room (the
    layout rules, check()); the northwest stair's passage may be crossed. A run that ends at a door serves its room and is
    left. Returns (the new grid, the bands carved: (first tip, direction, width))."""
    g = [list(r) for r in rows]
    H, W = len(g), len(g[0])
    carved = []

    def corridor(x, y):
        return 0 <= x < W and 0 <= y < H and g[y][x] in ('=', 'X')

    def tips_toward(dx, dy):
        px, py = -dy, dx
        found = set()
        for ty in range(H):
            for tx in range(W):
                ax, ay = tx + dx, ty + dy
                if g[ty][tx] != '=' or not (0 <= ax < W and 0 <= ay < H) or not corridor(tx - dx, ty - dy):
                    continue
                if g[ay][ax] == '#' or (g[ay][ax] == 'n' and any(
                        0 <= tx + k * px < W and 0 <= ty + k * py < H and g[ty + k * py][tx + k * px] == '='
                        and 0 <= ty + k * py + dy < H and 0 <= tx + k * px + dx < W
                        and g[ty + k * py + dy][tx + k * px + dx] == '#' for k in (1, -1))):
                    found.add((tx, ty))
        return found

    def try_band(band, dx, dy):
        tiles = []
        for bx, by in band:
            cx, cy = bx + dx, by + dy
            while 0 <= cx < W and 0 <= cy < H:
                if g[cy][cx] in ('=', 'X'):
                    break                      # 0.100.356: it meets another corridor (a frame's avenue): joined
                if g[cy][cx] not in '#n':
                    return False
                if g[cy][cx] == '#':
                    tiles.append((cx, cy))
                cx, cy = cx + dx, cy + dy
        if not tiles:
            return False
        before = len(check(g, stair=False))
        for cx, cy in tiles:
            g[cy][cx] = '='
        if len(check(g, stair=False)) > before:
            for cx, cy in tiles:
                g[cy][cx] = '#'
            return False
        return True

    grew = True
    while grew:
        grew = False
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            px, py = -dy, dx
            tips = tips_toward(dx, dy)
            done = set()
            for tip in sorted(tips):
                if tip in done:
                    continue
                band = [tip]
                for k in (1, -1):
                    bx, by = tip
                    while (bx + k * px, by + k * py) in tips:
                        bx, by = bx + k * px, by + k * py
                        band.append((bx, by))
                done.update(band)
                if try_band(band, dx, dy):
                    carved.append((band[0], (dx, dy), len(band)))
                    grew = True
    return g, carved


def from_files(path=None):
    from fortress_layout_bundle import grid_entries
    PLANS.clear()
    PLANS.update(BUILTIN)
    NAMES.clear()
    NAMES.update(BUILTIN_NAMES)
    del OFFERED[:]
    entries = grid_entries('levels', path)
    if entries is None:
        return
    for key, name, rows, _pools in entries:
        if grid_problems([list(r) for r in rows]):
            continue
        rows = [''.join(r) for r in reach_edges(rows)[0]]   # 0.100.350: hallways carried to the plan's edges
        PLANS[key] = (lambda rows=rows: [list(r) for r in rows])
        NAMES[key] = name
        OFFERED.append(key)


from_files()
