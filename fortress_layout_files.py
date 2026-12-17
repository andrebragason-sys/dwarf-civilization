"""District layouts as files (0.100.205; owner 2026-12-17 22:47: "create a small program that can be run to load and
save and edit layouts, worth considering marking squares in a layout as connectors?").

0.100.207 (owner 23:03: "give a list of the layouts by type, giving each an id number starting from zero, then on the
webpage we can save and edit layouts by type and add and remove"): every layout lives in one file, `layouts/layouts.js` (0.100.208: JSON after `window.DC_LAYOUTS = `)
({"format": "dwarf-civilization-layouts/1", "types": {"barracks": [layout, ...], ...}}), each layout numbered from 0
within its type ("id") and carrying a "key" the harness remembers it by. It is edited in `layouts/editor.html`
("Edit Layouts.cmd"). At start the harness makes the file the list the architect chooses from for each type it holds.

A layout is a 64x31 block (W x H), its main street on rows 13-15 running the whole width: that street is how every
district joins its floor and its neighbours. Connectors (tile 'C') are extra openings marked by hand, on the block's
edge: a lane to a neighbouring district, a stair, a back way. Each must be on the edge and reach the main street.

A layout ("dwarf-civilization-layout/1" when read singly):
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
BUNDLE = FOLDER / 'layouts.js'  # 0.100.208: a script, so the editor page loads it by itself
BUNDLE_PREFIX = 'window.DC_LAYOUTS = '
BUNDLE_FORMAT = 'dwarf-civilization-layouts/1'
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


def _entry(data, number):
    """A layout as kept in the list: numbered, without the per-file fields."""
    e = {k: v for k, v in data.items() if k not in ('format', 'district')}
    e['key'] = str(data.get('key') or data['id'])
    e['id'] = number
    return e


def export_all(path=None):
    """Write the built-in layouts (and the civic centre) into the one layouts file, if it does not exist yet."""
    path = Path(path or BUNDLE)
    if path.exists():
        return []
    from fortress_architect import DISTRICTS
    from fortress_district_layouts import LAYOUTS
    from fortress_districts import civic
    types = {}
    items = [('civic', 'civic', civic, {'name': 'Civic centre', 'gives': 'the jail, the sheriff, the refuse room, two guildhalls'})]
    for district, layouts in LAYOUTS.items():
        for key, make in layouts.items():
            items.append((district, key, make, DISTRICTS[district]['layouts'][key]))
    for district, key, make, meta in items:
        lst = types.setdefault(district, [])
        lst.append(_entry(to_json(make(), district, key, meta), len(lst)))
    save_bundle(types, path)
    return [str(path)]


def save_bundle(types, path=None):
    path = Path(path or BUNDLE)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(BUNDLE_PREFIX + json.dumps({'format': BUNDLE_FORMAT, 'types': types}, indent=1) + ';\n', encoding='utf-8')


def read_bundle(path=None):
    """{type: [layout, ...]} as kept in layouts/layouts.json (empty if there is no such file)."""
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
    return {t: list(v) for t, v in (data.get('types') or {}).items()}


def as_layout(kind, entry):
    """One list entry as a full layout (the form validate, from_json and install read)."""
    data = dict(entry, format=FORMAT, district=kind)
    data['number'] = entry.get('id')
    data['id'] = str(entry.get('key') or '%s%s' % (kind, entry.get('id')))
    return data


def load_all(path=None):
    """{district: {key: data}} for every valid layout in the file, in its order."""
    out = {}
    for kind, entries in read_bundle(path).items():
        out[kind] = {}
        for entry in entries:
            data = as_layout(kind, entry)
            if not validate(data):
                out[kind][data['id']] = data
    return out


_installed = False


def install(force=False):
    """Make the layouts file the list the architect chooses from, per district type it holds (once a run; the harness
    restarts to pick up edits). A removed layout stops being offered; a district already built from it keeps its
    builder, so nothing half-built is lost."""
    global _installed
    if _installed and not force:
        return
    _installed = True
    from fortress_architect import DISTRICTS
    from fortress_district_layouts import LAYOUTS
    for district, layouts in load_all().items():
        if district not in DISTRICTS or not layouts:
            continue
        choices = {}
        for key, data in layouts.items():
            choices[key] = dict(data.get('extra') or {}, name=data.get('name', key), gives=data.get('gives', ''),
                                traits=data.get('traits') or {}, values=data.get('values') or {})
            LAYOUTS.setdefault(district, {})[key] = (lambda data=data: from_json(data))
        DISTRICTS[district]['layouts'] = choices


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['export']:
        print('\n'.join(export_all()) or 'layouts.js already exists')
    else:
        for district, layouts in load_all().items():
            print(district + ':', ', '.join('%s %s' % (d['number'], d['name']) for d in layouts.values()))
