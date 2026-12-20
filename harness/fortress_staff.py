"""Staff for the halls (0.73.0): the institutions council's 'hall_staff' project.

The fort had two taverns, two libraries and two hospitals and nobody serving
in them. Once a game day `staff.lua` fills, for every hall the game knows as a
location, the places below with the citizens most skilled at the work (never
soldiers, nobles, miners or the unhappy), and frees a place whose holder has
died or left. Temples have no such places (their priests come with the gods'
own orders). A big fort keeps more performers and scholars.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'staff.lua').read_text(encoding='utf-8')
DAY = 1200


def wanted(citizens, culture=False):
    """Places per hall, growing with the fort (one more performer and scholar in a season of culture)."""
    more = (1 if citizens >= 100 else 0) + (1 if culture else 0)
    return {'INN_TAVERN': {'TAVERN_KEEPER': 1, 'PERFORMER': 2 + more},
            'LIBRARY': {'SCHOLAR': 2 + more, 'SCRIBE': 1},
            'HOSPITAL': {'DOCTOR': 1 + more},
            # 0.100.174 (owner 2026-12-16: "temples needs priests"): the game gives a temple no priest's place to fill;
            # its priests come from the god's own temple order. It does take performers, for the music and dance of
            # worship, so each temple gets two.
            'TEMPLE': {'PERFORMER': 2}}


def run(steward, snapshot, act, want):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'want': want}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'STAFF_RESULT:' not in output:
        raise RuntimeError('No staff receipt')
    result = json.JSONDecoder().raw_decode(output.split('STAFF_RESULT:', 1)[1].lstrip())[0]
    for key in ('added', 'released'):
        if result.get(key) == {}:
            result[key] = []
    if result.get('staffed') == []:
        result['staffed'] = {}
    return result


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('staff', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), DAY):
        return None
    try:
        from fortress_seasoncouncil import choice
        result = run(controller.steward, snapshot, True,
                     wanted(snapshot.get('citizens', 0), choice(skills, 'focus') == 'culture'))
    except Exception as exc:
        controller.loop.event('staff_failed', error=str(exc))
        return None
    memory.update(last=result)
    controller.loop.save()
    if not result.get('added') and not result.get('released'):
        return None
    controller.loop.event('halls_staffed', added=result.get('added'), released=result.get('released'))
    words = {'TAVERN_KEEPER': 'tavern keeper', 'PERFORMER': 'performer', 'SCHOLAR': 'scholar', 'SCRIBE': 'scribe',
             'DOCTOR': 'doctor'}
    parts = ['%s as %s of %s' % (a['name'].split(',')[0], words.get(a['occupation'], a['occupation'].lower()), a['hall'])
             for a in result.get('added') or []]
    text = 'Halls: ' + '; '.join(parts[:8]) + ('; and %d more' % (len(parts) - 8) if len(parts) > 8 else '') + '.'
    if result.get('released'):
        text += ' %d places freed by those who are gone.' % len(result['released'])
    return text
