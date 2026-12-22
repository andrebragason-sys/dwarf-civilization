"""No zone lies on another (0.100.422; the owner, 2026-12-22 22:39: "make sure we never overlap any zones on top of each other,
they should always go to a new room when another is needed").

Once a game day lua/zones.lua looks for zones that share a tile. What belongs there least gives way: a barracks over the great
hall, an animal training ground over the barracks. A room of its own is asked for first (fortress_quarter: drill1..3, beasts);
once it stands the zone on borrowed ground is taken away, and the squads are given the new room (fortress_squadrooms).
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'zones.lua').read_text(encoding='utf-8')
DAY = 1200


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('zones', {})
    if idle(controller) or not due(memory, game_now(snapshot), DAY):
        return None
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': not getattr(controller, 'dry_run', False)}
    out = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    got = json.JSONDecoder().raw_decode(out.split('ZONES_RESULT:', 1)[1].lstrip())[0]
    memory['waiting'] = got.get('waiting') or {}
    memory['overlaps'] = got.get('overlaps') or []
    seen = sorted({'%s on %s' % (o['what'], o['on']) for o in memory['overlaps']})
    if seen and seen != memory.get('told'):
        controller.loop.event('zones_overlap', overlaps=seen, waiting=memory['waiting'])
    memory['told'] = seen
    controller.loop.save()
    if got.get('removed'):
        controller.loop.event('zones_moved', removed=got['removed'])
        return 'Zones: %s now %s ground of %s own.' % (' and '.join(sorted({'the ' + {'Barracks': 'barracks', 'AnimalTraining': 'animal training ground'}.get(
            k, k.lower()) for k in got['removed']})), 'has' if len(set(got['removed'])) == 1 else 'have', 'its' if len(set(got['removed'])) == 1 else 'their')
    return None


def rooms_wanted(skills):
    """{room name: True} for the training rooms the fort needs: a hall for every three squads, a ground for the animals."""
    waiting = (skills.get('zones') or {}).get('waiting') or {}
    squads = (skills.get('squadrooms') or {}).get('last', {}).get('squads') or (1 if (skills.get('defence') or {}).get('squad') else 0)
    training = (skills.get('training') or {}).get('last') or {}
    out = {'drill%d' % n: squads > 3 * (n - 1) for n in (1, 2, 3)}
    out['beasts'] = bool(waiting.get('AnimalTraining')) or (training.get('zones') == 0 and (training.get('candidates') or 0) > 0)
    return out
