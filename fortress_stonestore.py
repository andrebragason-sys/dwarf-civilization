"""Stone stores beside the stone workshops (0.100.182).

Owner, 2026-12-17 00:13: "there are a lot of boulders on the floor of the fortress ... we should always be making
storage rooms close to the stone workshops that can hold these extra boulders". A boulder takes a whole stockpile tile;
Brassvessels had 1,771 loose boulders and one 5x5 stone pile.

Once a game day `stonestore.lua` finds, for each level with a mason's or craftsdwarf's workshop and no store yet, the
nearest block of solid rock for an 11x11 store with a door onto a corridor, and links each built store's stone pile to
give to those workshops. The rooms service (`plan_stores` in fortress_rooms) digs the store, hangs its door and lays the
stone pile over its whole floor; rooms.lua gives every stone pile three wheelbarrows.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'stonestore.lua').read_text(encoding='utf-8')
DAY = 1200


def run(steward, snapshot, act, have, keep):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'have': have, 'keep': keep}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'STONESTORE_RESULT:' not in output:
        raise RuntimeError('No stone store receipt')
    result = json.JSONDecoder().raw_decode(output.split('STONESTORE_RESULT:', 1)[1].lstrip())[0]
    for k in ('found', 'levels'):
        if result.get(k) == {}:
            result[k] = []
    return result


def rooms_of(stores):
    """The planned rooms: name -> room spec."""
    out = {}
    for s in stores:
        z = s['z']
        tiles = [{'x': s['x'] + i, 'y': s['y'] + j, 'z': z} for i in range(s['w']) for j in range(s['h'])]
        out['stonestore%d' % z] = {
            'name': 'stonestore%d' % z, 'tiles': tiles + [dict(s['door'])],
            'furniture': [dict(s['door'], type='Door')],
            'stockpiles': [{'code': 's', 'x': s['x'], 'y': s['y'], 'z': z, 'w': s['w'], 'h': s['h']}],
            'label': 'a stone store beside the stone workshops (z%d)' % z}
    return out


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    rooms = skills.setdefault('rooms', {})
    memory = skills.setdefault('stonestore', {})
    if idle(controller) or not due(memory, game_now(snapshot), DAY):
        return None
    stores = rooms.setdefault('stonestores', [])
    records = rooms.get('rooms') or {}
    have = []
    for s in stores:
        rec = records.get('stonestore%d' % s['z']) or {}
        # A store lost to water or open ground is given up, and its level looked at again.
        if rec.get('status') in ('flooded', 'breached', 'skipped'):
            memory.setdefault('lost', []).append({k: s[k] for k in ('x', 'y', 'z', 'w', 'h')})
            continue
        have.append({'x': s['x'], 'y': s['y'], 'z': s['z'], 'shops': s.get('shops') or []})
    stores[:] = [s for s in stores if any(h['z'] == s['z'] and h['x'] == s['x'] for h in have)]
    keep = [{'x': l['x'] + i, 'y': l['y'] + j, 'z': l['z']} for l in memory.get('lost') or []
            for i in range(l['w']) for j in range(l['h'])]
    keep += memory.get('keep') or []
    try:
        result = run(controller.steward, snapshot, True, have, keep)
    except Exception as exc:
        controller.loop.event('stonestore_failed', error=str(exc)[:300])
        return None
    new = [f for f in result.get('found') or [] if not any(s['z'] == f['z'] for s in stores)]
    stores.extend(new)
    memory['last'] = {'levels': result.get('levels'), 'linked': result.get('linked'), 'stores': len(stores)}
    controller.loop.save()
    if new:
        controller.loop.event('stone_stores_planned', stores=new)
        return 'Rooms: %d stone store%s planned beside the stone workshops (%s), for the boulders lying about the fort.' % (
            len(new), '' if len(new) == 1 else 's', ', '.join('z%d' % f['z'] for f in new))
    if result.get('linked'):
        controller.loop.event('stone_stores_linked', links=result['linked'])
    return None
