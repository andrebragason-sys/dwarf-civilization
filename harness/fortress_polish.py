"""Rooms polished, one at a time (0.100.166; owner 2026-12-16 08:54: "Lets create mechanism (post creation of a room of
any type), that will polish it up, via digging out the wall segments, then building out of rock "blocks" (of one type per
room), this necessitates calculating how many blocks are needed and checking how many we have, it can be any block type
as long as we have enough, then probably we need to put in a new door again as it will drop out place without any wall
support. Once the walls are fully in place they should all be designated for engraving. This mechanism should keep a
backlog of rooms to polish up like this, in priority order based on how valuable the room is / important to the fort,
and update one room at a time.").

The backlog: every finished room not yet polished, most important first (the rulers' rooms and offices, then the
temple, tavern, library and great halls, the hospital, the great works and the dead, bedrooms, barracks, workshops,
stores; mines, drifts, streets and farm plots are not polished), fewest blocks first among equals. One room at a time:
  plan    - its ring (natural rock touching its inside; not beside water or aquifer rock) and the most valuable kind of
            stone block the fort holds enough of for the whole ring; too few of every kind: the next room that fits, and
            the masons are asked for more (blocks_wanted);
  dig     - the ring dug out;
  build   - the ring walled again in that one kind of block (a door left without walls is put back by the rooms'
            own furnishing, which re-places any missing furniture of the room);
  engrave - every new wall marked for engraving (v50 engraves constructed walls); done when all are engraved, or after
            ten game days.
"""
import json

from fortress_ai import ROOT
from fortress_rules import game_now

SOURCE = (ROOT / 'lua' / 'polish.lua').read_text(encoding='utf-8')
PACE = 600
ENGRAVE_DAYS = 10
SKIP = ('quarryway', 'mine', 'drift', 'widen', 'deep', 'farm', 'gate', 'prospect', 'cross', 'core', 'quarry')
RANKS = ((100, ('rulers', 'office', 'noble', 'manager', 'mayor', 'baron', 'count', 'duke')),
         (90, ('temple', 'tavern', 'library', 'hall2', 'hall3', 'great_hall', 'dining', 'hall')),
         (85, ('hospital',)),
         (80, ('great', 'crypt', 'catacomb', 'tomb', 'burial', 'memorial')),
         (60, ('homes', 'bedroom', 'dorm', 'odorm')),
         (50, ('barracks', 'drill')),
         (40, ('shops', 'works', 'smithy', 'foundry', 'kitchen', 'brewery', 'leather', 'cloth', 'crafts', 'array',
               'kilns', 'bowyer', 'ashery', 'jewel', 'forge')),
         (20, ('store', 'larder', 'goods', 'stock', 'pile', 'soap')))


def rank(name):
    if name.startswith(SKIP) or 'streets' in name:
        return 0
    for value, words in RANKS:
        if any(w in name for w in words):
            return value
    return 30


def inside(room):
    """The room's inside: its tiles (not its stairs) and its bedrooms' tiles."""
    tiles = [t for t in room.get('tiles') or [] if 'dig' not in t]
    for cell in room.get('cells') or []:
        tiles += [t for t in cell.get('tiles') or [] if 'dig' not in t]
    seen, out = set(), []
    for t in tiles:
        k = (t['x'], t['y'], t['z'])
        if k not in seen:
            seen.add(k)
            out.append({'x': t['x'], 'y': t['y'], 'z': t['z']})
    return out


PASSAGES = ('quarryway', 'mine', 'drift', 'widen', 'deep', 'cross', 'prospect')


def own_inside(plan, name):
    """0.100.176: the room's inside without tiles it shares with another room (the city tavern's tiles ran up the street
    to the central stair), and the tiles of other rooms and streets beside it, which are never walled across (a
    passage's gallery may be: it gets a door)."""
    mine = inside(plan[name])
    others, keep = set(), []
    for other, rec in plan.items():
        if other == name or not rec:
            continue
        tiles = [(t['x'], t['y'], t['z']) for t in rec.get('tiles') or []] + \
            [(t['x'], t['y'], t['z']) for c in rec.get('cells') or [] for t in c.get('tiles') or []]
        if not other.startswith(PASSAGES):   # A mine's gallery may run through a room; it is still the room.
            others.update(tiles)
            keep += tiles
    room = [t for t in mine if (t['x'], t['y'], t['z']) not in others]
    zs = {t['z'] for t in room}
    near = {(t['x'] + dx, t['y'] + dy, t['z']) for t in room for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    keep = [{'x': x, 'y': y, 'z': z} for x, y, z in set(keep) if z in zs and (x, y, z) in near]
    return room, keep


def backlog(plan, records, memory):
    done, skipped = set(memory.get('done') or []), memory.get('skipped') or {}
    names = [n for n, r in plan.items() if (records.get(n) or {}).get('status') == 'done' and rank(n) > 0
             and n not in done and n not in skipped and inside(r) and not r.get('mine')]
    return sorted(names, key=lambda n: (-rank(n), len(inside(plan[n]))))


def run(steward, snapshot, phase, **extra):
    from fortress_autonomy import lua_string
    payload = dict(extra, save=snapshot['save'], site=snapshot['site'], act=True, phase=phase)
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'POLISH_RESULT:' not in output:
        raise RuntimeError('No polish receipt: ' + output.strip()[:300])
    got = json.JSONDecoder().raw_decode(output.split('POLISH_RESULT:', 1)[1].lstrip())[0]
    if got.get('ring') == {}:
        got['ring'] = []
    return got


def step(controller, snapshot, plan, records):
    """One look at the room being polished, or the next room begun. Returns a message or None."""
    memory = controller.a.setdefault('skills', {}).setdefault('polish', {})
    now = game_now(snapshot)
    if now - memory.get('checked_at', -PACE) < PACE:
        return None
    memory['checked_at'] = now
    if not memory.get('fix_176'):
        # 0.100.176: rooms polished before their open sides were closed are looked at once more; their own walls are
        # built already, so only the openings are walled (a door in each run of them).
        memory['fix_176'] = True
        memory['done'] = []
    cur = memory.get('current')
    try:
        if not cur:
            queue = backlog(plan, records, memory)
            memory['queue'] = queue[:12]
            for name in queue[:6]:   # The most important room whose ring the blocks in hand can wall.
                room, keep = own_inside(plan, name)
                got = run(controller.steward, snapshot, 'plan', room=room, keep=keep)
                ring = got.get('ring') or []
                if not ring:
                    memory.setdefault('done', []).append(name)
                    continue
                if not got.get('mat'):
                    memory['blocks_wanted'] = max(memory.get('blocks_wanted') or 0, len(ring))
                    memory.setdefault('waiting', {})[name] = {'need': len(ring), 'most': got.get('most')}
                    continue
                memory['current'] = {'room': name, 'ring': ring, 'mat': got['mat'], 'phase': 'dig', 'since': now}
                memory.get('waiting', {}).pop(name, None)
                controller.loop.event('polish_begun', room=name, walls=len(ring), blocks=got['mat'].get('name'))
                return 'Polish: %s is next; its %d walls are dug out and built again of %s blocks, then engraved.' % (
                    label(name, plan), len(ring), got['mat'].get('name') or 'stone')
            return None
        name = cur['room']
        if cur['phase'] == 'dig':
            got = run(controller.steward, snapshot, 'dig', ring=cur['ring'])
            if not got.get('standing'):
                cur['phase'] = 'build'
        if cur['phase'] == 'build':
            got = run(controller.steward, snapshot, 'build', ring=cur['ring'], mat=cur['mat'], room=own_inside(plan, name)[0] if name in plan else [])
            if (got.get('walls') or 0) + (got.get('corners') or 0) + (got.get('doors') or 0) == got.get('of'):
                cur['phase'], cur['walled_at'] = 'engrave', now
                controller.loop.event('polish_walled', room=name, walls=got.get('of'))
            elif got.get('short') and not got.get('placed'):
                memory['blocks_wanted'] = max(memory.get('blocks_wanted') or 0, len(cur['ring']))
        if cur['phase'] == 'engrave':
            got = run(controller.steward, snapshot, 'engrave', ring=cur['ring'])
            if (got.get('engraved') or 0) + (got.get('corners') or 0) + (got.get('doors') or 0) == got.get('of') or now - cur.get('walled_at', now) >= ENGRAVE_DAYS * 1200:
                memory.setdefault('done', []).append(name)
                memory['current'] = None
                memory.pop('blocks_wanted', None)
                controller.loop.event('polish_done', room=name, engraved=got.get('engraved'), walls=got.get('of'))
                return 'Polish: %s is finished: %d walls of %s blocks, %d engraved.' % (
                    label(name, plan), got.get('of') or 0, cur['mat'].get('name') or 'stone', got.get('engraved') or 0)
        return None
    except Exception as exc:
        controller.loop.event('polish_failed', error=str(exc)[:300])
        return None


def label(name, plan):
    from fortress_rooms import label as room_label
    return room_label(name, plan)
