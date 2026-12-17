"""The layouts file, read without the rest of the harness (0.100.210).

`layouts/layouts.js` holds every layout the owner can edit in `layouts/editor.html`, by type: JSON after
`window.DC_LAYOUTS = `, so the page can load it by itself. This module only reads and writes that file, so the plan
modules (fortress_levelplan, fortress_floorplans) can take their plans from it as they load, with no import loops.

Grid types (`levels`: the main fortress's level plans; `floors`: the deep floors' plans) keep a plan as the layout
page drew it: rows of characters ('#' rock, '=' corridor, '+' door, 'X' the main stair, 'F' garden court, capital
letters rooms). Each entry: {"id": number within the type, "key": the name the harness keeps, "name", "grid": [rows],
"pools": [the deep floors it may serve, e.g. "homes", "shops"]}.
"""
import json
from pathlib import Path

FOLDER = Path(__file__).resolve().parent / 'layouts'
BUNDLE = FOLDER / 'layouts.js'
BUNDLE_FORMAT = 'dwarf-civilization-layouts/1'
BUNDLE_PREFIX = 'window.DC_LAYOUTS = '
GRID_TYPES = ('levels', 'floors')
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
    return {t: list(v) for t, v in (data.get('types') or {}).items() if isinstance(v, list)}


def save_bundle(types, path=None):
    path = Path(path or BUNDLE)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(BUNDLE_PREFIX + json.dumps({'format': BUNDLE_FORMAT, 'types': types}, indent=1) + ';\n',
                    encoding='utf-8')


def grid_of(entry):
    """The entry's plan as a fresh list of lists, or None when it is not a rectangle of known characters."""
    rows = entry.get('grid')
    if not isinstance(rows, list) or not rows or not all(isinstance(r, str) for r in rows):
        return None
    if len({len(r) for r in rows}) != 1 or len(rows[0]) < 5:
        return None
    if any(not (c in '#=+X' or (c.isalpha() and c.isupper())) for r in rows for c in r):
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
