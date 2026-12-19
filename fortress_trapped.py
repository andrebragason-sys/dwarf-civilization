"""Trapped citizens rescued (0.100.161).

Brassvessels, year 262: the aquifer seal (AQ.seal) walled a gallery arm of the mine's third stair on z132 off from its
stair while two dwarves were inside it, smoothing and engraving. Nobody noticed; they reached thirst 67,000 (death is
about 75,000) before the wall was taken down by hand. trapped.lua looks every 300 ticks for a citizen who stands on ground
the fort's own ground does not reach, and takes down the first built wall between them and the fort, at once.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'trapped.lua').read_text(encoding='utf-8')
PACE = 300


def run(steward, snapshot, act, beast=False):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'beast': bool(beast)}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'TRAPPED_RESULT:' not in output:
        raise RuntimeError('No trapped receipt')
    result = json.JSONDecoder().raw_decode(output.split('TRAPPED_RESULT:', 1)[1].lstrip())[0]
    for k in ('trapped', 'opened'):
        if result.get(k) == {}:
            result[k] = []
    return result


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('trapped', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), PACE):
        return None
    try:
        last = ((controller.a.get('skills') or {}).get('defence') or {}).get('last') or {}
        result = run(controller.steward, snapshot, True, beast=last.get('beast_about') or last.get('threats'))
    except Exception as exc:
        controller.loop.event('trapped_failed', error=str(exc)[:300])
        return None
    trapped = result.get('trapped') or []
    memory['last'] = len(trapped)
    controller.loop.save()
    if not trapped:
        return None
    controller.loop.event('citizens_trapped', trapped=trapped)
    words = []
    for t in trapped:
        who = str(t.get('name')).split(',')[0].split(' "')[0]
        if t.get('wall'):
            words.append('%s is shut in at z%s; the wall at %s,%s is taken down' % (
                who, t['pos']['z'], t['wall']['x'], t['wall']['y']))
        else:
            words.append('%s is shut in at z%s and no built wall bars the way out' % (who, t['pos']['z']))
    return 'Trapped: ' + '; '.join(words) + '.'
