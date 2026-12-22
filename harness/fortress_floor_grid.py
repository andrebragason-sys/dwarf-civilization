"""Floors as grids of layouts: the frames (0.100.356; floor grid step 2 of claude/floor-grid-plan.md; owner 2026-12-21
22:52: "floor layouts that are at least 3-6 layouts in each direction ... accessible below or above through a staircase").

A floor is a grid of frames with a 3-wide avenue round every frame; the centre frame holds a centre core
(fortress_cores: the great 2x2 stair, three offices, bedrooms), the one the dwarves dig down first and build out from.
Each column of frames is as wide as the widest layout in it (plus room for its stairs where a layout's corner is not
rock), each row as deep as the deepest. 0.100.360 (owner 2026-12-22 00:23: "the stairs are taking up too much space in the
hallway ... the staircases are always in the bottom left and top left corner of the individual layout, instead of in the
hallway, ... except for the center layout"): a layout's own main stair becomes plain street and its northwest stair room
goes; instead each frame but the core's has two stair rooms ('V', 3x3, the stair in the middle, a door onto the avenue
on its left) in its top-left and bottom-left corners. Layouts stand at their frame's top-left, so a stack of floors laid
with the same columns and rows has its corner stairs over each other. The rock left between a layout's edge and the
avenue is crossed by carrying its edge hallways on (fortress_levelplan.reach_edges).
compose() lays a floor out as one plan; reachable() checks every door can be walked to from the great stair.
"""
import fortress_levelplan as lp

AVENUE = 3


def plans():
    """{key: grid} of every layout that may stand in a frame (main levels, deep floors and centre cores; file versions)."""
    import fortress_floorplans as fp
    import fortress_cores as fc
    out = {k: f() for k, f in lp.PLANS.items()}
    out.update({k: fp.make(k) for k in fp.NEW})
    out.update({k: f() for k, f in fc.CORES.items()})
    return out


def is_core(key):
    import fortress_cores as fc
    return key in fc.CORES


def outer_plan(key, grids):
    """A layout as it stands in a frame: a core as drawn; any other with its main stair turned to street and its
    northwest stair room taken away (its stairs are the frame's corner rooms)."""
    g = grids[key]
    if is_core(key):
        return [list(r) for r in g]
    return [['=' if c == 'X' else c for c in row] for row in lp.strip_nw(g)]


STAIR_ROOM = 5   # a 3x3 stair room with a tile of rock round it: the corner a frame keeps free


def corner_shift(plan, row_height):
    """0 when the layout, set at its frame's top-left in a row `row_height` deep, leaves both left corners (5x5) rock;
    else 5: the layout stands five tiles in from the frame's left side."""
    h = len(plan)
    for y in list(range(STAIR_ROOM)) + list(range(row_height - STAIR_ROOM, row_height)):
        if 0 <= y < h and any(c != '#' for c in plan[y][:STAIR_ROOM]):
            return STAIR_ROOM
    return 0


def sizes(placement, rows, cols, grids):
    """(column widths, row heights): the widest layout of each column (with its corner shift) and the deepest of each
    row (an empty one takes the narrowest layout's size)."""
    least_w = min(len(g[0]) for g in grids.values())
    least_h = min(len(g) for g in grids.values())
    heights = [max([len(grids[k]) for (r, c), k in placement.items() if r == row] or [least_h]) for row in range(rows)]
    widths = []
    for col in range(cols):
        need = [len(grids[k][0]) + (0 if is_core(k) else corner_shift(outer_plan(k, grids), heights[r]))
                for (r, c), k in placement.items() if c == col]
        widths.append(max(need or [least_w]))
    return widths, heights


def compose(placement, rows, cols, grids=None, widths=None, heights=None):
    """One plan for a floor: `placement` maps (row, col) to a layout key. Returns (grid, stairs: the stair tiles (the
    corner rooms' middles and the core's great stair), columns: x where each frame starts, rows: y where each starts).
    `widths`/`heights` fix the frame sizes (a stack of floors uses the same ones, so their corner stairs line up)."""
    grids = grids or plans()
    if widths is None or heights is None:
        widths, heights = sizes(placement, rows, cols, grids)
    xs, ys = [AVENUE], [AVENUE]
    for w in widths:
        xs.append(xs[-1] + w + AVENUE)
    for h in heights:
        ys.append(ys[-1] + h + AVENUE)
    W, H = xs[-1], ys[-1]
    g = [['#'] * W for _ in range(H)]
    for y0 in [y - AVENUE for y in ys]:
        for y in range(y0, y0 + AVENUE):
            for x in range(W):
                g[y][x] = '='
    for x0 in [x - AVENUE for x in xs]:
        for x in range(x0, x0 + AVENUE):
            for y in range(H):
                g[y][x] = '='
    stairs = []
    for (r, c), key in placement.items():
        plan = outer_plan(key, grids)
        if is_core(key):
            ox = xs[c] + (widths[c] - len(plan[0])) // 2
            oy = ys[r] + (heights[r] - len(plan)) // 2
        else:
            ox, oy = xs[c] + corner_shift(plan, heights[r]), ys[r]
        for y, row in enumerate(plan):
            for x, ch in enumerate(row):
                g[oy + y][ox + x] = ch
                if ch == 'X':
                    stairs.append((ox + x, oy + y))
        if not is_core(key):
            for top in (ys[r] + 1, ys[r] + heights[r] - 4):            # the top-left and bottom-left stair rooms
                for y in range(top, top + 3):
                    for x in range(xs[c] + 1, xs[c] + 4):
                        g[y][x] = 'V'
                g[top + 1][xs[c]] = '+'
                stairs.append((xs[c] + 2, top + 1))
        if is_core(key):
            # A core's curved stair hall is not a row of dead ends: only the hallways at its edges go on to the avenue.
            ph, pw = len(plan), len(plan[0])
            for (px_, py_), (dx, dy) in ([((x, 0), (0, -1)) for x in range(pw)] + [((x, ph - 1), (0, 1)) for x in range(pw)] +
                                          [((0, y), (-1, 0)) for y in range(ph)] + [((pw - 1, y), (1, 0)) for y in range(ph)]):
                if not lp.is_open(plan[py_][px_]):
                    continue
                cx, cy = ox + px_ + dx, oy + py_ + dy
                while 0 <= cx < W and 0 <= cy < H and g[cy][cx] == '#':
                    g[cy][cx] = '='
                    cx, cy = cx + dx, cy + dy
            continue
        x0, y0 = xs[c] - AVENUE, ys[r] - AVENUE          # the frame and the avenues round it
        x1, y1 = xs[c + 1], ys[r + 1]
        window = [row[x0:x1] for row in g[y0:y1]]
        carried, _ = lp.reach_edges(window)
        for y, row in enumerate(carried):
            g[y0 + y][x0:x1] = row
    return g, stairs, xs[:-1], ys[:-1]


def reachable(g, start):
    """(doors reached, doors not reached): walking open tiles ('=', 'X', 'n', 'F') from `start`."""
    H, W = len(g), len(g[0])
    seen, todo = {start}, [start]
    while todo:
        x, y = todo.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p, q = x + dx, y + dy
            if 0 <= p < W and 0 <= q < H and (p, q) not in seen and (lp.is_open(g[q][p]) or g[q][p] == 'n'):
                seen.add((p, q))
                todo.append((p, q))
    reached, missed = [], []
    for y in range(H):
        for x in range(W):
            if g[y][x] == '+':
                near = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
                (reached if any(n in seen for n in near) else missed).append((x, y))
    return reached, missed


def fits(origin, size, map_size, hazards=()):
    """Whether a floor of `size` (w, h) laid at map `origin` (x, y) lies inside the map and clear of `hazards` (a set of
    (x, y) map tiles: aquifer, cavern, lake, rooms already dug). The turning of plans onto the map is to_map's."""
    (ox, oy), (w, h), (mw, mh) = origin, size, map_size
    if ox < 0 or oy < 0 or ox + w > mw or oy + h > mh:
        return False
    return not any(ox <= x < ox + w and oy <= y < oy + h for x, y in hazards)


def fit(keys, rows, cols, map_size, hazards=(), centre=None, grids=None, core=None):
    """0.100.357 (floor grid step 2a): a floor of `keys` that fits the map. Tries the travel-score placement, then the same
    layouts with the widest ones sharing columns and the deepest sharing rows, each laid as drawn and turned a quarter
    (to_map lays plan x north-south, so a floor too wide one way may fit the other), at every origin that keeps clear of
    `hazards` (map tiles known to be aquifer, water, cavern or rooms already dug), nearest `centre` first.
    Returns {placement, score, size, origin, turned} or None when no arrangement fits."""
    import fortress_layout_catalog as cat
    grids = grids or plans()
    tries = []
    mid = (rows // 2, cols // 2)
    fixed = {(0,) + mid: core} if core else {}
    placed, _ = cat.place(keys, rows, cols, fixed=fixed)
    tries.append({(i, j): k for (z, i, j), k in placed.items()})
    cells = [(i, j) for j in range(cols) for i in range(rows) if not (core and (i, j) == mid)]
    by_width = sorted(keys, key=lambda k: -len(grids[k][0]))
    tries.append(dict(zip(cells, by_width), **({} if not core else {})))           # columns filled widest first
    cells_rows = sorted(cells, key=lambda c: (c[0], c[1]))
    by_depth = sorted(keys, key=lambda k: -len(grids[k]))
    tries.append(dict(zip(cells_rows, by_depth)))                                  # rows filled deepest first
    if core:
        for t in tries[1:]:
            t[mid] = core
    mw, mh = map_size
    cx, cy = centre or (mw // 2, mh // 2)
    best = None
    for placement in tries:
        widths, heights = sizes(placement, rows, cols, grids)
        w = sum(widths) + AVENUE * (cols + 1)
        h = sum(heights) + AVENUE * (rows + 1)
        total = cat.score({(0, i, j): k for (i, j), k in placement.items()})[0]
        for turned, (fw, fh) in ((False, (w, h)), (True, (h, w))):
            if fw > mw or fh > mh:
                continue
            origins = sorted(((x, y) for x in range(0, mw - fw + 1, 4) for y in range(0, mh - fh + 1, 4)),
                             key=lambda o: abs(o[0] + fw // 2 - cx) + abs(o[1] + fh // 2 - cy))
            origin = next((o for o in origins if fits(o, (fw, fh), map_size, hazards)), None)
            if origin is None:
                continue
            arranged, arranged_score = improve(placement, rows, cols, (mw, mh) if not turned else (mh, mw), grids, total,
                                               keep=[mid] if core else [])
            found = {'placement': arranged, 'score': arranged_score, 'size': (fw, fh), 'origin': origin, 'turned': turned}
            if best is None or arranged_score < best['score']:
                best = found
    return best


def outer(placement, rows, cols, grids):
    widths, heights = sizes(placement, rows, cols, grids)
    return sum(widths) + AVENUE * (cols + 1), sum(heights) + AVENUE * (rows + 1)


def improve(placement, rows, cols, room, grids, total, keep=()):
    """Swap pairs of cells while the travel score falls and the floor still fits within `room` (w, h), so the frames
    that bound a floor to the map do not cost more travel than they must."""
    import fortress_layout_catalog as cat
    cells = sorted(c for c in placement if c not in keep)
    better = True
    while better:
        better = False
        for a in range(len(cells)):
            for b in range(a + 1, len(cells)):
                trial = dict(placement)
                trial[cells[a]], trial[cells[b]] = placement[cells[b]], placement[cells[a]]
                w, h = outer(trial, rows, cols, grids)
                if w > room[0] or h > room[1]:
                    continue
                s = cat.score({(0, i, j): k for (i, j), k in trial.items()})[0]
                if s < total:
                    placement, total, better = trial, s, True
    return placement, total


HAZARDS = None   # the lua source, read when first wanted


def hazard_tiles(level):
    """The map tiles of one level of lua/hazards.lua's result ({'blocks': [[bx, by], ...]}): every tile of each block."""
    return {(bx * 16 + i, by * 16 + j) for bx, by in level.get('blocks') or [] for i in range(16) for j in range(16)}


def read_hazards(steward, snapshot, zs):
    """{z: set of map tiles} for the levels `zs`, from lua/hazards.lua (known ground only; hidden tiles count as rock)."""
    import json
    from fortress_ai import ROOT
    from fortress_autonomy import lua_string
    global HAZARDS
    if HAZARDS is None:
        HAZARDS = (ROOT / 'lua' / 'hazards.lua').read_text(encoding='utf-8')
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'zs': list(zs)}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + HAZARDS)
    result = json.JSONDecoder().raw_decode(output.split('HAZARDS_RESULT:', 1)[1].lstrip())[0]
    return {int(z): hazard_tiles(level) for z, level in (result.get('levels') or {}).items()}, tuple(result.get('size') or (0, 0))


# --- step 4: a floor of frames as room records (0.100.359) -----------------------------------------------------------
def floor_plan(placement, rows, cols, grids=None):
    """The floor as one plan for fortress_floorplans.Floor: its main stair 'X' is the centre core's great stair; a floor
    without a core (tests, old plans) gets one at the avenue crossing nearest the middle. Returns (grid, stairs)."""
    g, stairs, xs, ys = compose(placement, rows, cols, grids)
    if not any('X' in row for row in g):
        crossings = [(x - AVENUE + 1, y - AVENUE + 1) for x in xs + [len(g[0])] for y in ys + [len(g)]]
        mid = (len(g[0]) / 2, len(g) / 2)
        cx, cy = min(crossings, key=lambda c: abs(c[0] - mid[0]) + abs(c[1] - mid[1]))
        g[cy][cx] = 'X'
        stairs.append((cx, cy))
    return g, stairs


def laid(fitted, rows, cols, grids=None):
    """(plan, anchor) for a floor found by fit(): to_map lays a plan's x north-south, so a floor fit() keeps as drawn
    (w along the map's x) is transposed first; the anchor puts the floor's corner on fit()'s origin."""
    g, stairs = floor_plan(fitted['placement'], rows, cols, grids)
    if not fitted.get('turned'):
        g = [list(col) for col in zip(*g)]
        stairs = [(y, x) for x, y in stairs]
    sx, sy = lp.stair_of(g)
    ox, oy = fitted['origin']
    return g, stairs, {'x': ox + sy, 'y': oy + sx}


def records(placement, rows, cols, anchor, z, store_codes=(), name='grid', grids=None, plan=None):
    """Room records for one floor of frames: `anchor` is the map tile (x, y dict) of the floor's main stair. The streets
    record digs every avenue, street and passage, with a stair at every avenue crossing (so the floors above and below,
    laid with the same frames, meet them); storerooms ('S') get the stockpile codes in turn (`store_codes`, quickfort
    keys, the kinds short of room first); bedrooms ('B') come as cells of twelve. Other rooms wait for their builders."""
    import fortress_floorplans as fp
    g, stair_xy = plan if plan else floor_plan(placement, rows, cols, grids)
    f = fp.Floor('grid', anchor, z, g=g)
    out = {}
    stairs = [dict(f.at(x, y), dig='UpDownStair') for x, y in stair_xy]
    out['%s_streets%d' % (name, z)] = {'name': '%s_streets%d' % (name, z), 'finish': True,
                                        'tiles': [dict(f.at(x, y), dig='UpDownStair') for x, y in stair_xy if g[y][x] == 'X']
                                                 + f.street_tiles(),
                                        'label': 'the avenues and streets of a floor of layouts'}
    # 0.100.360: the corner stair rooms, each a walled 3x3 room with its stair in the middle and a door onto the avenue.
    rooms = [s for s in f.slots if s['kind'] == 'V']
    if rooms:
        middles = {(t['x'], t['y']) for t in stairs}
        tiles, doors = [], []
        for s in rooms:
            for t in f.way(s)[-1:] + f.inside(s):
                tiles.append(dict(t, dig='UpDownStair') if (t['x'], t['y']) in middles else t)
            doors.append(dict(f.at(*s['door']), type='Door'))
        out['%s_stairs%d' % (name, z)] = {'name': '%s_stairs%d' % (name, z), 'tiles': tiles, 'furniture': doors,
                                           'finish': True, 'label': 'the corner stair rooms of a floor of layouts'}
    codes = list(store_codes) or ['g']
    for n, s in enumerate([s for s in f.slots if s['kind'] == 'S']):
        rec_name = '%s_store%d_%d' % (name, z, n + 1)
        out[rec_name] = {'name': rec_name, 'tiles': f.way(s) + f.inside(s), 'finish': True,
                         'furniture': [dict(f.at(*s['door']), type='Door')],
                         'stockpiles': [dict(f.area(s), code=codes[n % len(codes)])],
                         'label': 'a storeroom on a floor of layouts'}
    beds = [s for s in f.slots if s['kind'] == 'B']
    for n in range(0, len(beds), 12):
        group = beds[n:n + 12]
        rec_name = '%s_homes%d_%d' % (name, z, n // 12 + 1)
        out[rec_name] = {'name': rec_name, 'tiles': [t for s in group for t in f.way(s)[:-1]],
                         'cells': f.bedroom_cells(group), 'finish': True, 'label': 'bedrooms on a floor of layouts'}
    return out


def floor_records(fitted, rows, cols, z, store_codes=(), name='grid', grids=None):
    """Records for a floor fit() found, laid on the map at its origin."""
    g, stairs, anchor = laid(fitted, rows, cols, grids)
    return records(None, rows, cols, anchor, z, store_codes, name, grids, plan=(g, stairs))
