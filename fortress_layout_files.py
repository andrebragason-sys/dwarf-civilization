"""District layouts as files (0.100.205; owner 2026-12-17 22:47: "create a small program that can be run to load and
save and edit layouts, worth considering marking squares in a layout as connectors?").

Every district layout can live as a JSON file in `layouts/<district>/<id>.json`, edited in `layouts/editor.html`
(open it in Chrome or Edge; "Edit Layouts.cmd"). The harness reads the files at start: a file adds a layout to its
district for the architect to choose from, or replaces the built-in one of the same id. The nine built-in layouts and
the civic centre are written out as files by `export_all()`, so the editor starts from them.

A layout is a 64x31 block (W x H), its main street on rows 13-15 running the whole width: that street is how every
district joins its floor and its neighbours. Connectors (tile 'C') are extra openings marked by hand, on the block's
edge: a lane to a neighbouring district, a stair, a back way. Each must be on the edge and reach the main street.

The file format ("dwarf-civilization-layout/1"):
  tiles       31 strings of 64 characters: R rock, S street or plaza, F room floor, D door, C connector
  rooms       {name, label, x, y, w, h, door [x, y], zone [code, type] or null, pile code or null, shop or null,
               furniture [[kind, x, y], ...]}  (kind: a building type such as Bed, Table, Statue, Weaponrack,
               or 'Workshop:<type>')
  homes       {x, y, door [x, y]}: a 2x2 home with a bed, a cabinet and a chest
  name, gives, traits, values, extra: what the architect tells the local model when it chooses a layout
"""
import json
from pathlib import Path

from fortress_ai import ROOT
from fortress_districts import Grid, W, H, STREET, check

FORMAT = 'dwarf-civilization-layout/1'
FOLDER = ROOT / 'layouts'
HOME_FURNITURE = lambda x, y: [('Bed', x, y), ('Cabinet', x + 1, y + 1), ('Box', x, y + 1)]


def to_json(d, district, layout_id, meta=None):
    meta = dict(meta or {})
    tiles = [''.join(row) for row in d.g]
    rooms = []
    for r in d.rooms:
        x, y, w, h = r['box']
        rooms.append({'name': r['name'], 'label': r['label'], 'x': x, 'y': y, 'w': w, 'h': h, 'door': list(r['door']),
                      'zone': list(r['zone']) if r.get('zone') else None, 'pile': r.get('pile'), 'shop': r.get('shop'),
                      'furniture': [[k, fx, fy] for k, fx, fy in r['furniture'] if not (r.get('shop') and k.startswith('Workshop:'))]})
    homes = [{'x': hm['box'][0], 'y': hm['box'][1], 'door': list(hm['door'])} for hm in d.homes]
    extra = {k: v for k, v in meta.items() if k not in ('name', 'gives', 'traits', 'values')}
    return {'format': FORMAT, 'id': layout_id, 'district': district, 'name': meta.get('name', layout_id),
            'gives': meta.get('gives', ''), 'traits': meta.get('traits', {}), 'values': meta.get('values', {}), 'extra': extra,
            'width': W, 'height': H, 'street_row': STREET, 'tiles': tiles, 'rooms': rooms, 'homes': homes}


def from_json(data):
    """A Grid built from a layout file (connectors become street)."""
    d = Grid()
    for j, row in enumerate(data['tiles'][:H]):
        for i, c in enumerate(row[:W]):
            d.g[j][i] = 'S' if c == 'C' else c
    for r in data.get('rooms') or []:
        furniture = [tuple(f) for f in r.get('furniture') or []]
        if r.get('shop'):
            furniture.append(('Workshop:' + r['shop'], r['x'], r['y'] + 1))
        d.rooms.append({'name': r['name'], 'box': (r['x'], r['y'], r['w'], r['h']), 'door': tuple(r['door']),
                        'label': r.get('label') or r['name'], 'furniture': furniture,
                        'zone': tuple(r['zone']) if r.get('zone') else None, 'pile': r.get('pile'), 'shop': r.get('shop')})
    for hm in data.get('homes') or []:
        d.homes.append({'box': (hm['x'], hm['y'], 2, 2), 'door': tuple(hm['door']), 'furniture': HOME_FURNITURE(hm['x'], hm['y'])})
    return d


def connectors(data):
    return [(i, j) for j, row in enumerate(data['tiles']) for i, c in enumerate(row) if c == 'C']


def validate(data):
    """Problems with a layout file, in words (none: it may be built)."""
    out = []
    if data.get('format') != FORMAT:
        out.append('not a layout file')
        return out
    tiles = data.get('tiles') or []
    if len(tiles) != H or any(len(r) != W for r in tiles):
        out.append('the grid must be %d x %d' % (W, H))
        return out
    bad = sorted({c for r in tiles for c in r} - set('RSFDC'))
    if bad:
        out.append('unknown tiles: %s' % ''.join(bad))
    if any(tiles[y][x] not in 'SC' for y in range(STREET, STREET + 3) for x in (0, W - 1)):
        out.append('the main street (rows %d-%d) must reach both ends of the block' % (STREET, STREET + 2))
    for x, y in connectors(data):
        if x not in (0, W - 1) and y not in (0, H - 1):
            out.append('connector at %d,%d is not on the edge' % (x, y))
    d = from_json(data)
    names = set()
    for r in d.rooms:
        x, y, w, h = r['box']
        dx, dy = r['door']
        if r['name'] in names:
            out.append('two rooms are called %s' % r['name'])
        names.add(r['name'])
        if not (x - 1 <= dx <= x + w and y - 1 <= dy <= y + h) or (x <= dx < x + w and y <= dy < y + h):
            out.append('%s: its door is not on its wall' % r['name'])
        for k, fx, fy in r['furniture']:
            if not (x <= fx < x + w and y <= fy < y + h):
                out.append('%s: %s at %d,%d is outside the room' % (r['name'], k, fx, fy))
    cut = check(d)
    if cut:
        out.append('%d tiles cannot be reached from the main street (first at %d,%d)' % (len(cut), cut[0][0], cut[0][1]))
    return out


def export_all(folder=None):
    """Write the built-in layouts (and the civic centre) as files, where none exists yet."""
    folder = Path(folder or FOLDER)
    from fortress_architect import DISTRICTS
    from fortress_district_layouts import LAYOUTS
    from fortress_districts import civic
    written = []
    items = [('civic', 'civic', civic, {'name': 'Civic centre', 'gives': 'the jail, the sheriff, the refuse room, two guildhalls'})]
    for district, layouts in LAYOUTS.items():
        for key, make in layouts.items():
            items.append((district, key, make, DISTRICTS[district]['layouts'][key]))
    for district, key, make, meta in items:
        path = folder / district / ('%s.json' % key)
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(to_json(make(), district, key, meta), indent=1), encoding='utf-8')
        written.append(str(path))
    return written


def load_all(folder=None):
    """{district: {id: data}} for every valid layout file."""
    folder = Path(folder or FOLDER)
    out = {}
    for path in sorted(folder.glob('*/*.json')):
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except Exception:
            continue
        if data.get('format') == FORMAT and not validate(data):
            out.setdefault(data['district'], {})[data['id']] = data
    return out


_installed = False


def install(force=False):
    """Add the layout files to the architect's choices and the districts' builders (once a run; the harness restarts
    to pick up edits)."""
    global _installed
    if _installed and not force:
        return
    _installed = True
    from fortress_architect import DISTRICTS
    from fortress_district_layouts import LAYOUTS
    for district, layouts in load_all().items():
        if district not in DISTRICTS:
            continue
        for key, data in layouts.items():
            meta = dict(data.get('extra') or {}, name=data.get('name', key), gives=data.get('gives', ''),
                        traits=data.get('traits') or {}, values=data.get('values') or {})
            DISTRICTS[district]['layouts'][key] = meta
            LAYOUTS.setdefault(district, {})[key] = (lambda data=data: from_json(data))


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['export']:
        print('\n'.join(export_all()) or 'nothing new to write')
    else:
        for district, layouts in load_all().items():
            print(district, ', '.join(layouts))
