"""Merchants who never leave (0.100.479).

At Hallcages the mountainhome's caravan of autumn 288 was still at the depot in spring 290: "leaving", its time run out, its wagon on the
lowered drawbridge, the road open to the edge of the map, 153 of its goods unpacked in the depot and nobody packing them. While it stood
there no new caravan of its people came: a year without steel or silk, and a dwarf lost his mind for want of one silk cloth.

A player takes the depot down, which sends such merchants on their way, and builds it again in the same place. So does the fort now: when
a caravan's time has been up for a week, no other caravan is here or coming, and somebody of it is still on the map.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'caravan_stuck.lua').read_text(encoding='utf-8')
DAY = 1200
PATIENCE = 7 * DAY
GONE = 5 * DAY          # the longest the depot stays down for merchants who still will not go
AGAIN = 84 * DAY


def ask(steward, snapshot, mode, **more):
    from fortress_autonomy import lua_string
    payload = dict(more, save=snapshot['save'], site=snapshot['site'], mode=mode)
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'CARAVAN_RESULT:' not in output:
        raise RuntimeError('No caravan receipt: ' + output[:300])
    return json.JSONDecoder().raw_decode(output.split('CARAVAN_RESULT:', 1)[1].lstrip())[0]


def depot_is_down(skills):
    """True while the depot is taken down on purpose: nobody lays another one elsewhere meanwhile."""
    return (skills.get('caravan') or {}).get('status') == 'down'


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('caravan', {})
    now = game_now(snapshot)
    if idle(controller) or not due(memory, now, DAY):
        return None
    event, steward = controller.loop.event, controller.steward
    try:
        if memory.get('status') == 'down':
            got = ask(steward, snapshot, 'look')
            waited = now - memory.get('down_at', now)
            if got.get('depot') or (got.get('merchants') and got.get('overdue') and waited < GONE):
                return None                                  # not taken down yet, or they are on their way
            got = ask(steward, snapshot, 'up', at=memory['at'])
            if not got.get('placed'):
                event('depot_not_rebuilt', error=got.get('error'))
                return None
            memory.update(status='rebuilt', since=None, merchants_left=not got.get('merchants'))
            event('depot_rebuilt', at=memory['at'], merchants_left=memory['merchants_left'])
            controller.loop.save()
            return 'Trade: %s; the depot is built again where it stood.' % (
                'the merchants who would not leave are gone' if memory['merchants_left'] else 'the merchants still linger')
        got = ask(steward, snapshot, 'look')
        if not (got.get('overdue') and got.get('merchants') and got.get('depot')) or got.get('here'):
            memory['since'] = None
            return None
        if memory.get('since') is None or not 0 <= now - memory['since']:
            memory['since'] = now
            event('caravan_overdue', merchants=got['merchants'], goods=got.get('goods'))
            return None
        if now - memory['since'] < PATIENCE or 0 <= now - memory.get('down_at', now - AGAIN) < AGAIN:
            return None
        depot = got['depot']
        got = ask(steward, snapshot, 'down')
        if got.get('done'):
            memory.update(status='down', down_at=now, at={k: depot[k] for k in 'xyz'})
            event('depot_taken_down', at=memory['at'], merchants=got.get('merchants'), goods=got.get('goods'))
            controller.loop.save()
            return 'Trade: the merchants should have left long ago; the depot is taken down to send them home, and will be built again.'
    except Exception as exc:
        event('caravan_failed', error=str(exc)[:300])
    return None
