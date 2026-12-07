"""Refuse and the dead (owner's request, 2026-12-07 19:31): the dwarves may take
away the refuse, bones and gear left lying, and have somewhere to take it.

`refuse.lua`, every quarter of a game day: standing orders no longer forbid the
dropped gear of invaders or used ammunition; refuse outside is gathered unless
a threat is in sight; forbidden items the dwarves can reach are unforbidden
(never on hidden ground, outside under threat, or beyond a sealed cavern).
The refuse goes to the refuse stockpile in the civic floor's second wing
(fortress_civic), dug first on that floor.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'refuse.lua').read_text(encoding='utf-8')
PACE = 300


def run(steward, snapshot, act, threat):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'threat': threat}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'REFUSE_RESULT:' not in output:
        raise RuntimeError('No refuse receipt')
    result = json.JSONDecoder().raw_decode(output.split('REFUSE_RESULT:', 1)[1].lstrip())[0]
    for key in ('orders', 'kinds', 'kept'):
        if result.get(key) == []:
            result[key] = {}
    return result


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('refuse', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), PACE):
        return None
    threat = (skills.get('defence') or {}).get('status') == 'under_threat'
    try:
        result = run(controller.steward, snapshot, True, threat)
    except Exception as exc:
        controller.loop.event('refuse_failed', error=str(exc))
        return None
    memory.update(last=result, total=memory.get('total', 0) + result.get('unforbidden', 0))
    controller.loop.save()
    messages = []
    if result.get('orders'):
        controller.loop.event('refuse_orders', orders=result['orders'])
        messages.append('Refuse: standing orders changed (%s).' % ', '.join(
            '%s %s' % (k.replace('_', ' '), v) for k, v in sorted(result['orders'].items())))
    if result.get('unforbidden', 0) >= 10:
        kinds = sorted((result.get('kinds') or {}).items(), key=lambda kv: -kv[1])[:4]
        controller.loop.event('refuse_unforbidden', count=result['unforbidden'], kinds=dict(kinds))
        messages.append('Refuse: %d forbidden items may be carried away now (%s).' % (
            result['unforbidden'], ', '.join('%d %s' % (v, k.lower().replace('_', ' ')) for k, v in kinds)))
    return ' '.join(messages) or None
