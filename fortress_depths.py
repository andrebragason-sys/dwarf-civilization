"""Depths and directions as the dwarves would say them (owner, 2026-12-09: "what is outward? maybe we
should be saying cardinal directions ... taking the total amount of z-levels, and dividing them into
in-world depths as the dwarves might describe them, come up with a naming convention that will work
across different embarks (they dont all start at the same elevation)").

The naming convention is built from what lies under each embark, not from fixed numbers, so it works
however high or low a fort begins. depth_observe.lua (read-only, the live-page syncer) writes
<fort>/depth.json: for every level, which great underground feature it belongs to (each cavern layer,
the magma sea, the underworld), whether its stone holds water (an aquifer), whether it is open to the
sky, and whether the dwarves have seen any of it. From the gate down, the levels fall into bands:

  the open air       above the gate's level
  the surface        the gate's level
  the upper halls    from below the surface to the first water-bearing stone or cavern
  the wet stone      each aquifer band ("the upper wet stone", "the lower wet stone" when two)
  the deep halls     from below the wet stone to the first cavern
  the first cavern   the first cavern layer (and so on: "the second cavern", "the third cavern")
  the middle deep    between the first and second caverns
  the lower deep     between the second and third caverns
  the hot stone      between the last cavern and the magma sea
  the magma sea, and below it the bottom of the world

A band the dwarves have never seen is not named: everything from the first unseen band down is
"the unknown deep" (fair play: nobody knows the second cavern is there until they break into it).
Within a band a level is "the Nth floor of" a short band, or "high in", "midway down" or "low in"
a long one. Across, a place is told from the gate: "near the gate", "north of the gate", "far to the
south-east" (the game's map has north at the top).
"""
import json
import re
from pathlib import Path

ORDINALS = ('first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth', 'tenth')
NUMBER_WORDS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9,
                'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14, 'fifteen': 15, 'sixteen': 16,
                'seventeen': 17, 'eighteen': 18, 'nineteen': 19, 'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50}
BETWEEN = ('the middle deep', 'the lower deep', 'the lowest deep')


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return default


def runs(zs):
    """Contiguous runs of levels, top first: [(top, bottom)]."""
    out = []
    for z in sorted(set(zs), reverse=True):
        if out and out[-1][1] - 1 == z:
            out[-1][1] = z
        else:
            out.append([z, z])
    return [tuple(r) for r in out]


def bands(reading, gate_z):
    """[{name, top, bottom, known}] from the gate down, for one embark."""
    levels = {r['z']: r for r in reading.get('levels') or []}
    if not levels or gate_z is None:
        return []
    bottom = min(levels)
    feature = lambda z, key: any(k.startswith(key) for k in (levels.get(z) or {}).get('features') or {})
    seen = lambda top, low: any((levels.get(z) or {}).get('seen') for z in range(low, top + 1))
    # The great features, top first.
    caverns = []
    for layer in sorted({k for r in levels.values() for k in (r.get('features') or {}) if k.startswith('cavern')}):
        zs = [z for z, r in levels.items() if layer in (r.get('features') or {})]
        caverns.append((max(zs), min(zs)))
    caverns.sort(reverse=True)
    magma = [z for z in levels if feature(z, 'magma sea')]
    under = [z for z in levels if feature(z, 'underworld')]
    first_cavern = caverns[0][0] if caverns else None
    wet = [r for r in runs([z for z, r in levels.items() if r.get('aquifer') and z < gate_z
                            and (first_cavern is None or z > first_cavern)])]
    out = [{'name': 'the surface', 'top': gate_z, 'bottom': gate_z, 'known': True}]
    z = gate_z - 1
    for i, (top, low) in enumerate(wet):
        if z > top:
            out.append({'name': 'the upper halls' if i == 0 else 'the halls between the waters', 'top': z, 'bottom': top + 1})
        name = 'the wet stone' if len(wet) == 1 else ('the upper wet stone' if i == 0 else 'the lower wet stone')
        out.append({'name': name, 'top': top, 'bottom': low})
        z = low - 1
    hall = 'the deep halls' if wet else 'the upper halls'
    for i, (top, low) in enumerate(caverns):
        if z > top:
            out.append({'name': hall if i == 0 else BETWEEN[min(i - 1, len(BETWEEN) - 1)], 'top': z, 'bottom': top + 1})
        out.append({'name': 'the %s cavern' % ORDINALS[i], 'top': top, 'bottom': low})
        z = low - 1
    if magma:
        top = max(magma)
        if z > top:
            out.append({'name': 'the hot stone' if caverns else 'the deep halls', 'top': z, 'bottom': top + 1})
        out.append({'name': 'the magma sea', 'top': top, 'bottom': min(magma)})
        z = min(magma) - 1
    if z >= bottom:
        out.append({'name': 'the bottom of the world' if under else 'the deepest stone', 'top': z, 'bottom': bottom})
    # Fair play: from the first band nobody has seen, it is all "the unknown deep".
    unknown = False
    for b in out:
        if b['name'] != 'the surface':
            unknown = unknown or not seen(b['top'], b['bottom'])
        b['known'] = not unknown
    return out


def load(directory):
    """The bands of a fort, from <fort>/depth.json and the gate in progress.json."""
    directory = Path(directory)
    reading = read_json(directory / 'depth.json', {}) or {}
    skills = ((read_json(directory / 'progress.json', {}) or {}).get('autonomy') or {}).get('skills') or {}
    gate = ((skills.get('rooms') or {}).get('gate') or {})
    return bands(reading, gate.get('z')), gate


def depth(z, table):
    """'the second floor of the upper halls', 'low in the middle stone', 'the surface'..."""
    if z is None or not table:
        return None
    if z > table[0]['top']:
        return 'up in the open air above the hold'
    for b in table:
        if b['bottom'] <= z <= b['top']:
            if not b['known']:
                return 'in the unknown deep'
            if b['name'] == 'the surface':
                return 'on the surface'
            size = b['top'] - b['bottom'] + 1
            n = b['top'] - z  # Floors counted from the band's top.
            if size == 1:
                return 'in %s' % b['name']
            if size <= 6 and 'cavern' not in b['name'] and 'sea' not in b['name']:  # A cavern has no floors.
                return 'on the %s floor of %s' % (ORDINALS[min(n, 9)], b['name'])
            third = n * 3 // size
            return '%s %s' % (('high in', 'midway down', 'low in')[third], b['name'])
    return 'in the unknown deep'


def direction(x, y, gate):
    """Across the map from the gate: north is the top of the game's map."""
    if x is None or y is None or gate.get('x') is None:
        return None
    dx, dy = x - gate['x'], y - gate['y']
    far = max(abs(dx), abs(dy))
    if far <= 8:
        return 'near the gate'
    ns = 'north' if dy < 0 else 'south'
    ew = 'east' if dx > 0 else 'west'
    if abs(dx) < far * 0.4:
        way = ns
    elif abs(dy) < far * 0.4:
        way = ew
    else:
        way = '%s-%s' % (ns, ew)
    return ('far to the %s of the gate' if far > 40 else '%s of the gate') % way


def where(directory, z, x=None, y=None, table=None, gate=None):
    if table is None:
        table, gate = load(directory)
    words = depth(z, table)
    across = direction(x, y, gate or {})
    if words and across and across != 'near the gate' and words not in ('in the unknown deep',):
        return '%s, %s' % (words, across)
    return words or across


LEVELS_BELOW = re.compile(r'\b(\d+|%s)(?:-(\w+))? levels? below the gate' % '|'.join(NUMBER_WORDS), re.I)


def rewrite(text, directory, table=None, gate=None):
    """'6 levels below the gate' -> 'on the third floor of the deep halls', in any text."""
    if not isinstance(text, str) or 'below the gate' not in text:
        return text
    if table is None:
        table, gate = load(directory)
    if not table or (gate or {}).get('z') is None:
        return text

    def sub(m):
        n = m.group(1).lower()
        count = int(n) if n.isdigit() else NUMBER_WORDS.get(n, 0) + NUMBER_WORDS.get((m.group(2) or '').lower(), 0)
        return depth(gate['z'] - count, table) or m.group(0)
    return LEVELS_BELOW.sub(sub, text)


def rewrite_all(value, directory):
    table, gate = load(directory)
    if not table:
        return value

    def walk(v):
        if isinstance(v, str):
            return rewrite(v, directory, table, gate)
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        return v
    return walk(value)


def legend(directory):
    """The bands, for the writers: so they know what each name means in this hold."""
    table, gate = load(directory)
    if not table:
        return None
    rows = []
    for b in table:
        if b['known']:
            size = b['top'] - b['bottom'] + 1
            rows.append('%s: %d %s' % (b['name'], size, 'floor' if size == 1 else 'floors'))
    if any(not b['known'] for b in table):
        rows.append('below that, the unknown deep: nobody has been there')
    return rows
