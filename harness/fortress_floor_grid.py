"""Floors as grids of layouts: the frames (0.100.356; floor grid step 2 of claude/floor-grid-plan.md; owner 2026-12-21
22:52: "floor layouts that are at least 3-6 layouts in each direction ... accessible below or above through a staircase").

A floor is a grid of frames with a 3-wide avenue round every frame. Each column of frames is as wide as the widest layout
in it, each row as deep as the deepest, so a floor of three columns of the 57-wide layouts is 186 tiles across and fits
Brassvessels' 192-tile map. A layout stands in the middle of its frame; the rock left between its edge and the avenue is
crossed by carrying its edge hallways on to the avenue (fortress_levelplan.reach_edges). A stair stands at every crossing
of the avenues, and the crossings of a stack of floors laid with the same columns and rows stand over each other, so the
next floor up or down is one stair from any frame's corner. Each layout keeps its own main stair as well.
compose() lays a floor out as one plan; reachable() checks every door can be walked to from a crossing's stair.
"""
import fortress_levelplan as lp

AVENUE = 3


def plans():
    """{key: grid} of every layout that may stand in a frame (main levels and deep floors, the file's versions)."""
    import fortress_floorplans as fp
    out = {k: f() for k, f in lp.PLANS.items()}
    out.update({k: fp.make(k) for k in fp.NEW})
    return out


def sizes(placement, rows, cols, grids):
    """(column widths, row heights): the widest and deepest layout standing in each column and row (an empty one takes
    the narrowest layout's size)."""
    least_w = min(len(g[0]) for g in grids.values())
    least_h = min(len(g) for g in grids.values())
    widths = [max([len(grids[k][0]) for (r, c), k in placement.items() if c == col] or [least_w]) for col in range(cols)]
    heights = [max([len(grids[k]) for (r, c), k in placement.items() if r == row] or [least_h]) for row in range(rows)]
    return widths, heights


def compose(placement, rows, cols, grids=None, widths=None, heights=None):
    """One plan for a floor: `placement` maps (row, col) to a layout key. Returns (grid, crossings: the avenue crossings'
    stair tiles, columns: x where each frame starts, rows: y where each frame starts). `widths`/`heights` fix the frame
    sizes (a stack of floors uses the same ones, so their stairs line up)."""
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
    for (r, c), key in placement.items():
        plan = grids[key]
        ox = xs[c] + (widths[c] - len(plan[0])) // 2
        oy = ys[r] + (heights[r] - len(plan)) // 2
        for y, row in enumerate(plan):
            for x, ch in enumerate(row):
                g[oy + y][ox + x] = ch
        x0, y0 = xs[c] - AVENUE, ys[r] - AVENUE          # the frame and the avenues round it
        x1, y1 = xs[c + 1], ys[r + 1]
        window = [row[x0:x1] for row in g[y0:y1]]
        carried, _ = lp.reach_edges(window)
        for y, row in enumerate(carried):
            g[y0 + y][x0:x1] = row
    crossings = [(x - AVENUE + 1, y - AVENUE + 1) for x in xs for y in ys]
    return g, crossings, xs[:-1], ys[:-1]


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
