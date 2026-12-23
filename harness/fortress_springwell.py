"""A well over water that has risen under a hole of the fort's own (0.100.468).

The owner, 2026-12-23 00:02, on a lake well or an aquifer well: "it should do both". And 12:28 the day before: "it is a lot safer
to dig into the aquifer ... and get a steady small stream of water". Hallcages drinks from a lake in its cavern. A trial shaft beside
that well was given up while it was dry; the aquifer it had touched filled it seven deep afterwards, and nobody looked again.

Once a day, while the fort has fewer wells than one and one more for every eighty dwarves, lua/springwell.lua looks for such a hole:
seen by the dwarves, indoors, with fresh water in a closed pocket right under it and a wet wall that fills it again. Nothing is dug.
A week's rest follows when there is none.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle, shown

SOURCE = (ROOT / 'lua' / 'springwell.lua').read_text(encoding='utf-8')
DAY = 1200
PER = 80


def wells_wanted(citizens):
    return 1 + (citizens or 0) // PER


def run(steward, snapshot, act, want, near):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'want': want, 'near': near}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'SPRINGWELL_RESULT:' not in output:
        raise RuntimeError('No spring well receipt: ' + output[:300])
    result = json.JSONDecoder().raw_decode(output.split('SPRINGWELL_RESULT:', 1)[1].lstrip())[0]
    if not isinstance(result.get('found'), list):
        result['found'] = []
    return result


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('springwell', {})
    now = game_now(snapshot)
    if idle(controller) or now < memory.get('rests_until', 0) or not due(memory, now, DAY):
        return None
    start = ((skills.get('quarry') or {}).get('plan') or {}).get('start')
    try:
        got = run(controller.steward, snapshot, True, wells_wanted(snapshot.get('citizens')), start)
    except Exception as exc:
        controller.loop.event('springwell_failed', error=str(exc)[:300])
        return None
    before = memory.get('last') or {}
    memory['last'] = got
    placed = got.get('placed')
    if not placed and not got.get('waiting'):
        memory['rests_until'] = now + 7 * DAY
    controller.loop.save()
    if placed:
        controller.loop.event('springwell_begun', well=placed, wells=got.get('wells'))
        return 'Water: the aquifer has filled an old shaft on Elevation %d; a second well is built over it.' % shown(placed['z'])
    if before.get('waiting') and got.get('wells', 0) > before.get('wells', 0):
        controller.loop.event('springwell_built', wells=got['wells'])
        return 'Water: the fort has %d wells now.' % got['wells']
    return None
