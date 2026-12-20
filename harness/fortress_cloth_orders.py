"""Plant and cloth work orders kept sensible (0.100.239; the owner, 2026-12-19 08:24: "Make sure ollama make sensible
decisions when it comes to plant and cloth orders").

Brassvessels carried old standing orders (6 ProcessPlants, 12-14 WeaveCloth, bags from cloth) that kept sending the
weavers and threshers off for thread and plants the fort did not have, about twenty cancels an hour, and would have
spent the ten silk cloth kept for strange moods on bags. Once a game day every manager order that makes thread from
plants, cloth from thread or goods from cloth is weighed against what is really there for it (cloth_orders.lua):
whole, collected thread of its kind a loom can reach; thread plants a farmer's workshop can reach; cloth of its kind
beyond the ten kept. An order with nothing to work from is closed for now, one asking for more is cut to what there is.
The orders the harness places itself (direct_jobs, the stock rules) already wait for their inputs.
"""
import json

from fortress_ai import ROOT
from fortress_rules import game_now, idle

SOURCE = (ROOT / 'lua' / 'cloth_orders.lua').read_text(encoding='utf-8')
DAY = 1200
RESERVE = 10   # Cloth of each kind kept for strange moods.


def run(steward, snapshot, act=True):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'reserve': RESERVE}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'CLOTH_ORDERS_RESULT:' not in output:
        raise RuntimeError('No cloth orders receipt: ' + output[:300])
    return json.JSONDecoder().raw_decode(output.split('CLOTH_ORDERS_RESULT:', 1)[1].lstrip())[0]


def told(result):
    """The line for the chronicle, or '' when nothing was closed or cut."""
    def name(r):
        return '%s (order %s)' % ({'ProcessPlants': 'thread from plants', 'WeaveCloth': 'weaving'}.get(r['job'], r['job']),
                                  r['id'])
    parts = []
    closed = result.get('closed') or []
    trimmed = result.get('trimmed') or []
    if closed:
        parts.append('closed for want of %s: %s' % (
            ' or '.join(sorted({r['needs'] for r in closed})), ', '.join(name(r) for r in closed)))
    if trimmed:
        parts.append('cut to what there is: %s' % ', '.join('%s to %d' % (name(r), r['cut_to']) for r in trimmed))
    return ('Work orders: ' + '; '.join(parts) + '.') if parts else ''


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('cloth_orders', {})
    now = game_now(snapshot)
    if idle(controller) or now - memory.get('at', -10 ** 9) < DAY:
        return None
    memory['at'] = now
    try:
        result = run(controller.steward, snapshot)
    except Exception as exc:
        controller.loop.event('cloth_orders_failed', error=str(exc)[:200])
        return None
    memory['last'] = {k: result.get(k) for k in ('threads', 'cloth', 'plants')}
    memory['last']['orders'] = len(result.get('orders') or [])
    if result.get('closed') or result.get('trimmed'):
        controller.loop.event('cloth_orders_weighed', closed=result.get('closed'), trimmed=result.get('trimmed'),
                              threads=result.get('threads'), cloth=result.get('cloth'), plants=result.get('plants'))
    controller.loop.save()
    return told(result) or None
