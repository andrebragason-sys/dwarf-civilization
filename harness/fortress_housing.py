"""Bedrooms for the living (0.79.0; from the owner's question "do we have enough
rooms for every dwarf?", 2026-12-07 21:55).

The fort had 117 bedrooms for 120 citizens, yet 18 slept in dormitories: twelve
rooms were still held by the dead and the departed, and the game does not hand
them on. Once a game day `housing.lua` frees a bedroom whose owner is dead or
gone, and gives each citizen without one (and without a spouse who has one) a
free room: single-bed rooms to anyone, the rulers' larger rooms only to nobles
and office holders. The first pass, in 260, freed twelve and housed seven.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'housing.lua').read_text(encoding='utf-8')
DAY = 1200


def run(steward, snapshot, act):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'HOUSING_RESULT:' not in output:
        raise RuntimeError('No housing receipt')
    result = json.JSONDecoder().raw_decode(output.split('HOUSING_RESULT:', 1)[1].lstrip())[0]
    for key in ('freed', 'given', 'moved', 'released'):
        if result.get(key) == {}:
            result[key] = []
    return result


def describe(result):
    parts = []
    if result.get('freed'):
        parts.append('%d bedroom%s of the dead and departed freed' % (len(result['freed']), '' if len(result['freed']) == 1 else 's'))
    if result.get('released'):  # 0.100.283: a noble in a finished suite gives up the old bedroom
        parts.append('%d old bedroom%s given up by nobles in their new suites' % (
            len(result['released']), '' if len(result['released']) == 1 else 's'))
    if result.get('moved'):
        parts.append('%s moved into the rulers\' rooms' % ', '.join(n.split(',')[0].split(' "')[0] for n in result['moved'][:5]))
    if result.get('given'):
        names = ', '.join(n.split(',')[0].split(' "')[0] for n in result['given'][:5])
        more = ' and %d more' % (len(result['given']) - 5) if len(result['given']) > 5 else ''
        parts.append('a room of their own for %s%s' % (names, more))
    if not parts:
        return None
    still = result.get('without', 0) - len(result.get('given') or [])
    return 'Housing: %s.%s' % ('; '.join(parts), (' %d still wait for a room.' % still) if still > 0 else '')


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('housing', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), DAY):
        return None
    try:
        result = run(controller.steward, snapshot, act=True)
    except Exception as exc:
        controller.loop.event('housing_failed', error=str(exc))
        return None
    memory['last'] = {k: result.get(k) for k in ('rooms', 'free', 'without')}
    if result.get('freed') or result.get('given') or result.get('moved') or result.get('released'):
        controller.loop.event('housing', freed=result.get('freed'), given=result.get('given'), moved=result.get('moved'),
                              released=result.get('released'))
    controller.loop.save()
    return describe(result)
