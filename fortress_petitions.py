"""Answering petitions (0.74.0; the institutions council's 'petitions' project).

Owner's policy (2026-12-07): immigrants are always welcome (population cap
1000); performers and monster slayers asking to live here are admitted while
they stay within the visitor share (10% of citizens, the council may move it
5 points); other residency petitions are welcome like any immigrant; guildhall
and temple petitions are accepted, and a guildhall is built for each guild in
the civic floor's spare wings (fortress_civic). Once a game day, never while
the game's petitions screen is open.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'petitions.lua').read_text(encoding='utf-8')
DAY = 1200
ACT = False  # See step(): answering is off until it is known to hold.


def run(steward, snapshot, act, room, reasons):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'room': room, 'reasons': list(reasons)}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'PETITIONS_RESULT:' not in output:
        raise RuntimeError('No petitions receipt')
    result = json.JSONDecoder().raw_decode(output.split('PETITIONS_RESULT:', 1)[1].lstrip())[0]
    if result.get('accepted') == {}:
        result['accepted'] = []
    return result


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('petitions', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), DAY):
        return None
    from fortress_institutions import VISITOR_REASONS
    room = ((skills.get('institutions') or {}).get('visitor_room'))
    if room is None:
        return None  # The institutions record comes first: it knows the share.
    from fortress_seasoncouncil import choice  # How much of the share the season's council uses (0.75.0).
    room = int(room * {'full': 1.0, 'half': 0.5, 'none': 0.0}.get(choice(skills, 'visitors', 'full'), 1.0))
    try:
        # 0.75.1: answering through the game's data did not hold (the same visitors and the
        # same guild petitioned again under new numbers), so petitions are only read
        # and reported until the game's own way of accepting is found.
        result = run(controller.steward, snapshot, ACT, room, VISITOR_REASONS)
    except Exception as exc:
        controller.loop.event('petitions_failed', error=str(exc))
        return None
    memory['last'] = result
    accepted = result.get('accepted') or []
    guilds = memory.setdefault('guilds', [])
    # 0.77.0: every guild that asks for a hall gets one built (fortress_civic), whether or
    # not its petition can be answered yet: the hall is ready when the answer comes.
    new_guilds = []
    for a in accepted:
        if a.get('location') == 'GUILDHALL' and a.get('profession') and a['profession'] not in guilds:
            guilds.append(a['profession'])
            new_guilds.append(a['profession'])
    if new_guilds:
        controller.loop.event('guildhall_planned', guilds=new_guilds)
    if accepted and ACT:
        memory['accepted_total'] = memory.get('accepted_total', 0) + len(accepted)
        controller.loop.event('petitions_accepted', accepted=accepted, skipped=result.get('skipped'))
    controller.loop.save()
    if not accepted or not ACT:
        if new_guilds:
            return 'Guilds: a guildhall is planned for the %s, who asked for one.' % ', '.join(
                g.lower().replace('_', ' ') for g in new_guilds)
        return None
    words = []
    for a in accepted:
        if a.get('kind') == 'Residency':
            words.append('%s may live here (%s)' % ((a.get('name') or 'a visitor').split(' ')[0],
                                                   (a.get('reason') or '').replace('_', ' ')))
        else:
            words.append('a %s for the %s' % ((a.get('location') or 'hall').lower().replace('_', ' '),
                                              (a.get('profession') or 'petitioners').lower().replace('_', ' ')))
    text = 'Petitions: ' + '; '.join(words[:6]) + ('; and %d more' % (len(words) - 6) if len(words) > 6 else '') + '.'
    if result.get('skipped'):
        text += ' %d wait: the share of performers and monster slayers is full.' % result['skipped']
    return text
