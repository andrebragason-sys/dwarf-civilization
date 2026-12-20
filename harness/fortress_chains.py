"""More production chains by standing manager orders (0.100.307; owner, 2026-12-20 22:38: "continue on ... the remaining
production chains"). lua/chains.lua keeps one work order for each product while its ingredients lie in store and fewer
than ten of the product do: bone, horn and shell crafts; green glass vials and goblets; milled plants. Once a game day.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'chains.lua').read_text(encoding='utf-8')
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
    if idle(controller) or not due(memory, game_now(snapshot), EVERY):
        return None
    try:
        result = run(controller.steward, snapshot, not getattr(controller, 'dry_run', False))
    except Exception as exc:
        controller.loop.event('chains_failed', error=str(exc)[:300])
        return None
    memory['last'] = {'have': result.get('have'), 'queued': result.get('queued')}
    controller.loop.save()
    if result.get('queued'):
        controller.loop.event('chains_orders', queued=result['queued'], have=result.get('have'))
        return 'Work orders: %s.' % ', '.join(result['queued'])
    return None
