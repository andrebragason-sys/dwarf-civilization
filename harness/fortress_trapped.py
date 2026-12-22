"""Trapped citizens rescued (0.100.161).

Brassvessels, year 262: the aquifer seal (AQ.seal) walled a gallery arm of the mine's third stair on z132 off from its
stair while two dwarves were inside it, smoothing and engraving. Nobody noticed; they reached thirst 67,000 (death is
about 75,000) before the wall was taken down by hand. trapped.lua looks every 300 ticks for a citizen who stands on ground
the fort's own ground does not reach, and takes down the first built wall between them and the fort, at once.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'trapped.lua').read_text(encoding='utf-8')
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


BREACH_SOURCE = (ROOT / 'lua' / 'cavern_breach.lua').read_text(encoding='utf-8')


def seal_breaches(controller, snapshot, memory):
    """0.100.268: while the cavern is shut, wall the first fort tiles on any way in from the cavern (cavern_breach.lua)."""
    from fortress_deep import CAVERN_SHUT
    from fortress_autonomy import lua_string
    if not CAVERN_SHUT:
        return None
    start = ((((controller.a.get('skills') or {}).get('quarry') or {}).get('plan') or {}).get('start'))
    if not start:
        return None
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': True, 'home': start}
    try:
        output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + BREACH_SOURCE)
        result = json.JSONDecoder().raw_decode(output.split('CAVERN_BREACH_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('cavern_breach_failed', error=str(exc)[:300])
        return None
    memory['breach'] = {k: result.get(k) for k in ('status', 'walled', 'breaches')}
    if result.get('walled'):
        controller.loop.event('cavern_breach_walled', walls=result.get('walled'), breaches=result.get('breaches'))
        return 'The cavern had a way into the fort again; %d wall%s ordered across it.' % (
            result['walled'], '' if result['walled'] == 1 else 's')
    return None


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
    # 0.100.381: where somebody had to be let out, the enclosing rule never builds a wall again.
    for t in trapped:
        w = t.get('wall')
        if w and t.get('opened') and [w['x'], w['y'], w['z']] not in memory.setdefault('doorways', []):
            memory['doorways'] = (memory['doorways'] + [[w['x'], w['y'], w['z']]])[-200:]
    breach_note = seal_breaches(controller, snapshot, memory)
    controller.loop.save()
    if breach_note and not trapped:
        return breach_note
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
