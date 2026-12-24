"""More production chains by standing manager orders (0.100.307; owner, 2026-12-20 22:38: "continue on ... the remaining
production chains"). lua/chains.lua keeps one work order for each product while its ingredients lie in store and fewer
than ten of the product do: bone, horn and shell crafts; green glass vials and goblets; milled plants. Once a game day.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle, shown

SOURCE = (ROOT / 'lua' / 'rawparts.lua').read_text(encoding='utf-8') + '\n' + (ROOT / 'lua' / 'chains.lua').read_text(encoding='utf-8')
EVERY = 1200
KEEP = 10


def run(steward, snapshot, act):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'keep': KEEP}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'CHAINS_RESULT:' not in output:
        raise RuntimeError('No chains receipt')
    result = json.JSONDecoder().raw_decode(output.split('CHAINS_RESULT:', 1)[1].lstrip())[0]
    if result.get('queued') == {}:
        result['queued'] = []
    return result


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('chains', {})
    if idle(controller):
        return None
    if memory.get('clay_zone') is True:   # 0.100.337: laid before the check for other zones: looked at again once.
        memory['clay_zone'] = None
    if not memory.get('clay_fired'):   # 0.100.371: a pit laid before 0.100.370 may lie on loam no kiln can fire: looked at once more.
        memory['clay_fired'] = True
        memory['clay_zone'] = None
    if not memory.get('clay_zone'):   # 0.100.329: the clay search goes on every pass (a slice each), not once a day.
        found = clay_zone(controller, snapshot, memory)
        if found:
            return found
    if not due(memory, game_now(snapshot), EVERY):
        return None
    try:
        result = run(controller.steward, snapshot, not getattr(controller, 'dry_run', False))
    except Exception as exc:
        controller.loop.event('chains_failed', error=str(exc)[:300])
        return None
    memory['last'] = {'have': result.get('have'), 'queued': result.get('queued')}
    clay = None
    controller.loop.save()
    if result.get('queued'):
        controller.loop.event('chains_orders', queued=result['queued'], have=result.get('have'))
        return 'Work orders: %s.' % ', '.join(result['queued']) + ((' ' + clay) if clay else '')
    return clay


CLAY_SOURCE = (ROOT / 'lua' / 'clayzone.lua').read_text(encoding='utf-8')


def clay_zone(controller, snapshot, memory):
    """Pottery's first step (0.100.328): a clay collection zone on clay soil under the roof, searched a slice a pass."""
    from fortress_autonomy import lua_string
    try:
        payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': not getattr(controller, 'dry_run', False)}
        output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n'
                                         + CLAY_SOURCE)
        result = json.JSONDecoder().raw_decode(output.split('CLAYZONE_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('clay_zone_failed', error=str(exc)[:300])
        return None
    if result.get('moved'):
        controller.loop.event('clay_zone_moved')   # It lay in another zone's ground: a new one is searched for.
    if result.get('zone'):
        memory['clay_zone'] = result['zone']
    elif result.get('made'):
        memory['clay_zone'] = True
        found = result.get('found') or {}
        controller.loop.event('clay_zone_made', at=found)
        return 'Pottery: a clay pit is marked at %s,%s (Elevation %s); the dwarves will dig clay for the kilns.' % (
            found.get('x'), found.get('y'), shown(found.get('z')))
    elif result.get('none'):
        memory['clay_zone'] = 'none'   # No clay soil under the roof: not searched again.
    return None
