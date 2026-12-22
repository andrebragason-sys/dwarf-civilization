"""Memorials for the restless dead (0.86.0).

Forty-eight of the fort's dwarves had died, twenty-one lay in coffins, and five
ghosts walked the halls. A ghost is laid to rest when a memorial slab for that
dwarf is built anywhere in the fort; no body is needed (Dwarf Fortress wiki,
Slab). Every few game hours `memorial.lua`:

  - finds the ghosts of our people with no memorial built;
  - has a blank slab engraved for each at the mason's (up to three at once);
  - sets each engraved memorial up in the hall of the dead (its inner floor,
    nearest the stair first).

Blank slabs are made at the mason's for the ghosts still waiting. The hall of
the dead is dug first (0.85.0), so the bodies can be buried as well.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'memorial.lua').read_text(encoding='utf-8')
EVERY = 600
PLACES_MOST = 400  # 0.100.203: 120 were all taken after the dust (112 memorials stood); ghosts waited with their slabs carved.


def hall_places(skills):
    """Places in the finished memorial halls (0.100.305), nearest each hall's middle first."""
    from fortress_rooms import memorial_halls
    records = (skills.get('rooms') or {}).get('rooms') or {}
    out = []
    for room in memorial_halls(skills):
        if (records.get(room['name']) or {}).get('status') == 'done':
            out += room['places']
    return out


def places(skills):
    """Where memorials may stand, best first: the memorial halls, then the hall of the dead and the crypts; never the
    temple's, halls' or hallways' edges (0.100.309)."""
    # 0.100.309 (owner 2026-12-20 23:37: "never put memorial slabs into a hallway, if we have to place memorials, make
    # sure a memorial hall gets built for it"): only rooms of the dead: the memorial halls, the hall of the dead and the
    # crypts between their coffins. A carved memorial with nowhere to stand waits for the next memorial hall.
    return hall_places(skills) + hall_of_dead(skills) + crypt_places(skills)


def hall_of_dead(skills):
    from fortress_burial import layout
    hall = layout(skills).get('burial_hall')
    return [{'x': t['x'], 'y': t['y'], 'z': t['z']} for t in (hall or {}).get('tiles', [])[1:]]


def old_places(skills):
    """Free floor in the hall of the dead for memorials: nearest the stair first."""
    from fortress_burial import layout
    hall = layout(skills).get('burial_hall')
    if not hall:
        return elsewhere(skills) + crypt_places(skills)
    stair = hall['tiles'][0]
    used = {(f['x'], f['y']) for f in hall.get('furniture') or []}
    near = {(stair['x'] + dx, stair['y'] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}  # Keep the landing clear.
    out = [t for t in hall['tiles'][1:] if (t['x'], t['y']) not in used and (t['x'], t['y']) not in near]
    out.sort(key=lambda t: (abs(t['x'] - stair['x']) + abs(t['y'] - stair['y']), t['y'], t['x']))
    return [{'x': t['x'], 'y': t['y'], 'z': t['z']} for t in out[:60]] + crypt_places(skills)


def crypt_places(skills):
    """Memorials in the finished overflow crypts (0.100.302): between the coffins of each coffin row, the aisles between
    the rows kept clear. At Brassvessels all 363 places in the halls were taken after the thirst (342 memorials stood)
    and nine carved memorials waited with nowhere to go while eight of the dead had no rest."""
    rooms = skills.get('rooms') or {}
    records = rooms.get('rooms') or {}
    quarry = (skills.get('quarry') or {}).get('plan') or {}
    top = rooms.get('quarter_top')
    if not (quarry.get('start') and top):
        return []
    from fortress_rooms import overflow_crypt
    crypts = []
    if (records.get('ocrypt2') or {}).get('status') == 'done':
        crypts.append(overflow_crypt(quarry, 2, top))
    for name, slot in sorted((rooms.get('overflow_slots') or {}).items()):
        if name.startswith('mcrypt') and (records.get(name) or {}).get('status') == 'done':
            crypts.append(overflow_crypt(quarry, slot[0], top, side=slot[1], name=name))
    out = []
    for c in crypts:
        graves = {(f['x'], f['y']) for f in c.get('furniture') or []}
        xs, ys = {g[0] for g in graves}, {g[1] for g in graves}
        out += [{'x': t['x'], 'y': t['y'], 'z': t['z']} for t in c['tiles']
                if t['x'] in xs and t['y'] not in ys and (t['x'], t['y']) not in graves]
    return out


def elsewhere(skills):
    """Until the hall of the dead stands (0.100.131): the edges of a finished temple, else great hall, library or tavern of
    the main fortress, corners first, never a door or a piece of furniture. Brassvessels had nine memorial slabs carved and
    eight ghosts haunting, for the hall of the dead waits for the grand city."""
    rooms = skills.get('rooms') or {}
    records = rooms.get('rooms') or {}
    quarry = (skills.get('quarry') or {}).get('plan') or {}
    if not (rooms.get('quarter') and quarry.get('start') and rooms.get('quarter_top')):
        return []
    try:
        from fortress_quarter import quarter_of
        from fortress_rooms import quarter_stair_top
        plans = quarter_of(rooms).records(quarry['start'], rooms['quarter_top'], quarter_stair_top(quarry, rooms['quarter_top']))
    except Exception:
        return []
    out = []
    for name in ('temple', 'hall2', 'library', 'tavern'):
        if (records.get(name) or {}).get('status') != 'done' or name not in plans:
            continue
        room = plans[name]
        zones = room.get('zones') or []
        if not zones:
            continue
        z0 = zones[0]
        x1, y1, x2, y2 = z0['x'], z0['y'], z0['x'] + z0.get('w', 1) - 1, z0['y'] + z0.get('h', 1) - 1
        used = {(f['x'], f['y']) for f in room.get('furniture') or []}
        edge = [(x, y) for x in range(x1, x2 + 1) for y in range(y1, y2 + 1)
                if (x in (x1, x2) or y in (y1, y2)) and (x, y) not in used]
        edge.sort(key=lambda t: -((t[0] in (x1, x2)) + (t[1] in (y1, y2))))   # Corners first.
        out += [{'x': x, 'y': y, 'z': z0['z']} for x, y in edge[::2]]          # Every other tile: room to pass.
    # 0.100.171: 44 unburied dead and only 36 such places, all but six already taken: the great hall (hall3, a
    # thousand tiles and bare) lines its walls with memorials, every other tile, never beside its stairs.
    hall = plans.get('hall3') if (records.get('hall3') or {}).get('status') == 'done' else None
    if hall:
        tiles = [t for t in hall.get('tiles') or [] if not t.get('dig')]
        inside = {(t['x'], t['y']) for t in tiles}
        stairs = {(t['x'], t['y']) for t in hall.get('tiles') or [] if t.get('dig')}
        edge = [t for t in tiles
                if any((t['x'] + dx, t['y'] + dy) not in inside for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                and not any(abs(t['x'] - sx) <= 1 and abs(t['y'] - sy) <= 1 for sx, sy in stairs)]
        edge.sort(key=lambda t: (t['y'], t['x']))
        out += [{'x': t['x'], 'y': t['y'], 'z': t['z']} for t in edge[::2]]
    return out[:PLACES_MOST]


def run(steward, snapshot, act, where, most=3):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'places': where, 'most': most}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'MEMORIAL_RESULT:' not in output:
        raise RuntimeError('No memorial receipt')
    result = json.JSONDecoder().raw_decode(output.split('MEMORIAL_RESULT:', 1)[1].lstrip())[0]
    for key in ('ghosts', 'placed'):
        if result.get(key) == {}:
            result[key] = []
    return result


def wants(controller):
    """Blank slabs for the ghosts still waiting for one."""
    skills = controller.a.get('skills') or {}
    last = (skills.get('memorial') or {}).get('last') or {}
    from fortress_mourning import memorials_at_once
    most = memorials_at_once(skills)   # 0.100.300: up to twelve in mourning, as the council chose; else three.
    waiting = len([g for g in last.get('ghosts') or [] if not g.get('queued')])
    waiting += min(last.get('unrested') or 0, most)   # 0.100.170: the unburied dead, before they rise.
    need = waiting - (last.get('blank') or 0)
    return {'slab': min(need, most)} if need > 0 else {}


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('memorial', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), EVERY):
        return None
    # A guard (0.86.1): if memorials are carved but carry no name, stop carving and say so.
    act = not memory.get('halted')
    try:
        from fortress_mourning import memorials_at_once
        result = run(controller.steward, snapshot, act, places(skills), memorials_at_once(skills))
    except Exception as exc:
        controller.loop.event('memorial_failed', error=str(exc))
        return None
    memory['last'] = {k: result.get(k) for k in ('ghosts', 'unrested', 'blank', 'memorials', 'built', 'engraving', 'ready', 'nameless')}
    # 0.100.305: memorials carved and waiting with none set up this pass: nowhere to stand; the rooms pass lays a memorial hall.
    # 0.100.309: and ahead of need: fewer than ten free places while any of the dead wait for a memorial.
    memory['short'] = (bool(result.get('ready')) and not result.get('placed')) or \
        ((result.get('free_places') or 0) < 10 and bool(result.get('unrested') or result.get('ghosts')))
    nameless_before = memory.get('nameless')
    memory['nameless'] = result.get('nameless', 0)
    if nameless_before is not None and result.get('nameless', 0) > nameless_before and not memory.get('halted'):
        memory['halted'] = True
        controller.loop.event('memorials_halted', nameless=result.get('nameless'))
        controller.loop.save()
        return 'The dead: a memorial was carved with no name on it; the carving stops until the overseer learns how.'
    controller.loop.save()
    messages = []
    if result.get('queued'):
        controller.loop.event('memorials_queued', count=result['queued'], ghosts=result.get('ghosts'))
    for p in result.get('placed') or []:
        controller.loop.event('memorial_placed', **p)
        messages.append('The dead: a memorial to %s is set up in the hall of the dead; may their ghost rest.' % (
            (p.get('name') or 'one of the fallen').split(',')[0]))
    ghosts = len(result.get('ghosts') or [])
    if ghosts != memory.get('ghosts_seen'):
        before = memory.get('ghosts_seen')
        memory['ghosts_seen'] = ghosts
        if ghosts and (before is None or ghosts > before):
            messages.append('The dead: %d ghost%s walk%s the fort; memorial slabs are being carved for them.' % (
                ghosts, '' if ghosts == 1 else 's', 's' if ghosts == 1 else ''))
    return ' '.join(messages) or None
