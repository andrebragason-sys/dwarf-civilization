"""The floor centre cores (0.100.360; owner 2026-12-22 00:23: "the floor center core layout must be a new unique set of
layouts for the center of each floor, this layout should include a large 2x2 staircase at the center (a round or diamond
or square shaped room), it should have 3 offices per floor, bedrooms along its south and north sides, and either hallways
going from north to south + east to west or diagonally (4x wide). make 5 variations on the center core layout, the center
core is what the dwarves dig down to start with and build layouts out from").

A core is 30 by 46 (the owner, 2026-12-23 21:23: "the center layouts feel like they are too large, lets decrease their long axis by
half, and make their center rooms half as large as well"; 62 by 46 before): the great stair (2x2 'X') stands in the middle of a stair
hall of open floor ten or twelve wide, square, round or diamond; four-wide hallways run from it north-south and east-west, or to the four
corners, or both; the offices ('O') stand closest round the hall; bedrooms ('B', 3x3) line lanes along the north and the south side,
three to a side of the hallway. Every other layout on a floor keeps its stairs in its frame's top-left and bottom-left corners
(fortress_floor_grid), out of the hallways. The grids lie in core_grids.json and, for the owner to edit, in layouts/layouts.js.
"""
import json

import fortress_levelplan as lp


W, H = 30, 46


def _grids():
    from pathlib import Path
    return json.loads((Path(__file__).resolve().parent / 'core_grids.json').read_text(encoding='utf-8'))


GRIDS = _grids()
# The cores as they were until 0.100.475, 62 by 46: the floors of a fort begun on them keep them (fortress_quarter), for a dug hall
# does not shrink.
LARGE = GRIDS['large']


NAMES = {
    'core_square_cross': 'a square stair hall with four-wide hallways north-south and east-west',
    'core_round_cross': 'a round stair hall with four-wide hallways north-south and east-west',
    'core_diamond_cross': 'a diamond stair hall with four-wide hallways north-south and east-west',
    'core_diamond_diagonal': 'a diamond stair hall with four-wide hallways to the four corners',
    'core_round_star': 'a round stair hall with eight four-wide hallways, straight and to the corners',
}
BUILTIN = {}
for _key, _rows in GRIDS['halved'].items():
    BUILTIN[_key] = (lambda rows=_rows: [list(r) for r in rows])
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

