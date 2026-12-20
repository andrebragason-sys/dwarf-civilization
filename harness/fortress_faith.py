"""Temples for the gods the dwarves pray to (0.90.0; part of the owner's request
to improve moods by the means the game offers).

Once a game day `faith.lua` counts, god by god, the dwarves whose need to pray
is unmet, and the temples (to no particular deity, or to one god). A temple to
no particular deity answers prayers to the fort's own gods; a god from beyond
the civilization needs a temple of its own, and a god's own temple pleases its
worshippers more (Dwarf Fortress wiki, Pray). While one temple stays open to
every god, another is dedicated to the god most left unanswered (ten or more
waiting). More temples come from the great works (a temple with a shrine for
every god) and the institutions council.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'faith.lua').read_text(encoding='utf-8')
DAY = 1200
LEAST = 10


def run(steward, snapshot, act):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'least': LEAST, 'adorn': True}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'FAITH_RESULT:' not in output:
        raise RuntimeError('No faith receipt')
    result = json.JSONDecoder().raw_decode(output.split('FAITH_RESULT:', 1)[1].lstrip())[0]
    for key in ('unmet', 'temples'):
        if result.get(key) == {}:
            result[key] = []
    return result


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('faith', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), DAY):
        return None
    try:
        result = run(controller.steward, snapshot, True)
    except Exception as exc:
        controller.loop.event('faith_failed', error=str(exc))
        return None
    memory['last'] = {'unmet': (result.get('unmet') or [])[:8], 'temples': result.get('temples')}
    memory['statues_waiting'] = result.get('statues_waiting') or 0  # Made by the masons (fortress_stocks, 0.100.28).
    controller.loop.save()
    if result.get('adorned'):
        controller.loop.event('temple_statues_planned', count=result['adorned'], values=result.get('temple_values'))
        adorned = 'Faith: %d statues planned in the temples (temples worth %s; a temple complex needs 10,000).' % (
            result['adorned'], ', '.join('%s %d' % (t.get('name'), t.get('value') or 0) for t in result.get('temple_values') or []))
    else:
        adorned = None
    d = result.get('dedicated')
    if d:
        controller.loop.event('temple_dedicated', **d)
        return 'Faith: %s is dedicated to %s; %d dwarves could not pray to their god as they needed.' % (
            d.get('temple'), (d.get('god') or 'a god').split(',')[0], d.get('worshippers', 0)) + (' ' + adorned if adorned else '')
    return adorned
