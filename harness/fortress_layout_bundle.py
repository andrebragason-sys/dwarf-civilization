"""The layouts file, read without the rest of the harness (0.100.210).

`layouts/layouts.js` holds every layout the owner can edit in `layouts/editor.html`, by type: JSON after
`window.DC_LAYOUTS = `, so the page can load it by itself. This module only reads and writes that file, so the plan
modules (fortress_levelplan, fortress_floorplans) can take their plans from it as they load, with no import loops.

Grid types (`levels`: the main fortress's level plans; `floors`: the deep floors' plans) keep a plan as the layout
page drew it: rows of characters ('#' rock, '=' corridor, '+' door, 'X' the main stair, 'F' garden court, capital
letters rooms). Each entry: {"id": number within the type, "key": the name the harness keeps, "name", "grid": [rows],
"pools": [the deep floors it may serve, e.g. "homes", "shops"]}.

0.100.365 (owner 2026-12-22 09:25, agreeing that the main-fortress levels and the deep floors are one kind of thing now
that the floor grid puts several layouts on each floor): the file keeps both in one type, `layouts`, each entry with a
`role` ('level' for a main-fortress level plan, chosen by the leader's temperament; 'floor' for a deep-floor plan).
read_bundle still hands the harness `levels` and `floors`, split by role, and save_bundle joins them again, so the plan
modules are unchanged. A file of the older shape (separate `levels` and `floors`) still reads.
"""
import json
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / 'layouts'
BUNDLE = FOLDER / 'layouts.js'
BUNDLE_FORMAT = 'dwarf-civilization-layouts/1'
BUNDLE_PREFIX = 'window.DC_LAYOUTS = '
GRID_TYPES = ('levels', 'floors', 'cores', 'layouts')   # 0.100.360: the floor centre cores; 0.100.365: levels and floors kept as layouts
ROLES = (('level', 'levels'), ('floor', 'floors'))
OTHER_TYPES = ('greatworks', 'burial', 'civichalls', 'works3d')   # 0.100.212 (civichalls 0.100.213): great works (furniture in a 13x13 hall), burial hall shapes
LEANINGS = ('splendour', 'arms', 'faith', 'ways', 'depth', 'company', 'learning')
NEEDS = ('iron', 'fuel', 'dead', 'gods', 'water_works', 'soil', 'glass', 'tame_animals', 'sky_shaft')
HALL_ACROSS, HALL_DEEP = 6, 13
FLOOR_KINDS = ('public', 'great', 'civic', 'guild', 'shops', 'stores', 'homes', 'rulers', 'drill')


def read_bundle(path=None):
    """{type: [entry, ...]} (empty if there is no file or it cannot be read)."""
    path = Path(path or BUNDLE)
    try:
        text = path.read_text(encoding='utf-8').strip()
        if not text.startswith('{'):
            text = text[text.index('=') + 1:].strip().rstrip(';')
        data = json.loads(text)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get('format') != BUNDLE_FORMAT:
        return {}
    return split_layouts({t: list(v) for t, v in (data.get('types') or {}).items() if isinstance(v, list)})


def split_layouts(types):
    """0.100.365: the one `layouts` type as `levels` and `floors` by each entry's role (no role: a floor)."""
    if 'layouts' not in types:
        return types
    out = {k: v for k, v in types.items() if k != 'layouts'}
    for role, kind in ROLES:
        got = [dict(e) for e in types['layouts'] if isinstance(e, dict) and (e.get('role') or 'floor') == role]
        lst = out.setdefault(kind, [])
        for e in got:
            e.pop('role', None)
            e['id'] = len(lst)
            lst.append(e)
    return out


def join_layouts(types):
    """0.100.365: `levels` and `floors` written back as the one `layouts` type, each entry with its role."""
    if 'levels' not in types and 'floors' not in types:
        return types
    out = {k: v for k, v in types.items() if k not in ('levels', 'floors', 'layouts')}
    joined = [dict(e) for e in types.get('layouts') or []]
    for role, kind in ROLES:
        joined += [dict(e, role=role) for e in types.get(kind) or []]
    for i, e in enumerate(joined):
        e['id'] = i
    out['layouts'] = joined
    return out


def save_bundle(types, path=None):
    path = Path(path or BUNDLE)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(BUNDLE_PREFIX + json.dumps({'format': BUNDLE_FORMAT, 'types': join_layouts(types)}, indent=1) + ';\n',
                    encoding='utf-8')


def grid_of(entry):
    """The entry's plan as a fresh list of lists, or None when it is not a rectangle of known characters."""
    rows = entry.get('grid')
    if not isinstance(rows, list) or not rows or not all(isinstance(r, str) for r in rows):
        return None
    if len({len(r) for r in rows}) != 1 or len(rows[0]) < 5:
        return None
    if any(not (c in '#=+Xn' or (c.isalpha() and c.isupper())) for r in rows for c in r):  # n: the NW stair's passage
        return None
    return [list(r) for r in rows]


def grid_entries(kind, path=None):
    """[(key, name, rows, pools)] of a grid type, in the file's order; None when the file has no such type."""
    types = read_bundle(path)
    if kind not in types:
        return None
    out = []
    for e in types[kind]:
        g = grid_of(e)
        if g is None:
            continue
        key = str(e.get('key') or '%s%s' % (kind, e.get('id')))
        pools = [p for p in (e.get('pools') or []) if p in FLOOR_KINDS]
        out.append((key, e.get('name') or key, [''.join(r) for r in g], pools))
    return out


def entries(kind, path=None):
    """The raw entries of one type, or None when the file has no such type."""
    types = read_bundle(path)
    return list(types[kind]) if kind in types else None


def hall_problems(furniture):
    """A great work's furniture: every piece inside the 13x13 hall (a -6..6 across, b 1..13 deep), workshops
    and furnaces 3x3 from their corner, nothing on top of anything else."""
    out, used = [], {}
    for f in furniture or []:
        if not isinstance(f, (list, tuple)) or len(f) not in (3, 4):
            out.append('a piece is not [type, a, b] or [Workshop|Furnace, kind, a, b]')
            continue
        big = len(f) == 4
        a, b = f[-2], f[-1]
        if not (isinstance(a, int) and isinstance(b, int)):
            out.append('%s has no place' % f[0])
            continue
        cells = [(a + i, b + j) for i in range(3) for j in range(3)] if big else [(a, b)]
        for x, y in cells:
            if not (-HALL_ACROSS <= x <= HALL_ACROSS and 1 <= y <= HALL_DEEP):
                out.append('%s at %d,%d is outside the hall' % (f[1] if big else f[0], a, b))
                break
            if (x, y) in used:
                out.append('%s at %d,%d overlaps %s' % (f[1] if big else f[0], a, b, used[(x, y)]))
                break
            used[(x, y)] = f[1] if big else f[0]
    return out


def shape_of(entry):
    """A burial shape from its grid: (floor cells, coffins, statues, slabs) as offsets from the stair 'X', or None.
    Grid characters: '#' rock, '.' floor, 'X' the stair, 'C' coffin, 'S' statue, 'L' slab (all but rock are floor)."""
    rows = entry.get('grid')
    if not isinstance(rows, list) or not rows or len({len(r) for r in rows}) != 1:
        return None
    xs = [(x, y) for y, r in enumerate(rows) for x, c in enumerate(r) if c == 'X']
    if len(xs) != 1 or any(c not in '#.XCSL' for r in rows for c in r):
        return None
    sx, sy = xs[0]
    floor, items = set(), {'C': [], 'S': [], 'L': []}
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            if c in '.CSL':
                floor.add((x - sx, y - sy))
            if c in items:
                items[c].append((x - sx, y - sy))
    return floor, items['C'], items['S'], items['L']


def shape_problems(entry):
    got = shape_of(entry)
    if got is None:
        return ['the shape needs one stair X and only the characters # . X C S L']
    floor, coffins, _, _ = got
    out = []
    if any(p not in floor for p in ((0, 1), (0, -1), (1, 0), (-1, 0))):
        out.append('the four tiles beside the stair must be open floor')
    seen, todo = {(0, 0)}, [(0, 0)]
    while todo:
        u, v = todo.pop()
        for du, dv in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):  # dwarves walk diagonally
            p = (u + du, v + dv)
            if p in floor and p not in seen:
                seen.add(p)
                todo.append(p)
    cut = len(floor - seen)
    if cut:
        out.append('%d floor tiles cannot be reached from the stair' % cut)
    if not coffins:
        out.append('a hall of the dead needs at least one coffin')
    return out
