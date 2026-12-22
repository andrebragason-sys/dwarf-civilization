"""The buttons at the screen's edge are read (0.100.403; lua/alerts.lua).

A button is the game asking the player for an answer. The harness answers some kinds; this module makes sure it knows of the
rest. Each button is remembered from its first day; one the harness has an answer for makes that service look at once; one it
has no answer for, or one still standing after two days, is written up for the owner once, by its own name, so the next
unanswered kind is found in days and not in years.
"""
import json

from fortress_ai import ROOT

SOURCE = (ROOT / 'lua' / 'alerts.lua').read_text(encoding='utf-8')
DAY = 1200
# Button -> the service that answers it (its clock is set back so it looks at once). ALERT opens the list of announcements,
# which the chronicle and the services read from the game itself.
ANSWERS = {'DIPLOMACY': ('trade', 'liaison_looked'), 'PETITION': ('petitions', 'checked_at'), 'PETITIONS': ('petitions', 'checked_at'),
           'ALERT': None}


def button(name):
    """The button these letters belong to. The mouse pointer or a passing overlay hides a letter or two ('AL RT', 0.100.407), so
    letters that stand in a known word in their order, at most three of it missing, are that word."""
    letters = name.replace(' ', '')
    for word in ANSWERS:
        rest = iter(word)
        if len(letters) >= max(2, len(word) - 3) and all(ch in rest for ch in letters):
            return word
    return name


def look(steward, snapshot):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site']}
    out = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    got = json.JSONDecoder().raw_decode(out.split('ALERTS_RESULT:', 1)[1].lstrip())[0]
    return {k: (v or []) if k != 'focus' else v for k, v in got.items()}


def step(controller, snapshot, now):
    """Called with the ways round's look. Returns a message or None."""
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('screenalerts', {})
    got = look(controller.steward, snapshot)
    if not str(got.get('focus') or '').startswith('dwarfmode/Default'):
        return None
    standing = memory.setdefault('standing', {})
    told = memory.setdefault('told', [])
    told[:] = [n for n in told if button(n) == n]
    got['buttons'] = sorted({button(n) for n in got['buttons']})
    messages = []
    for name in list(standing):
        if name not in got['buttons']:
            standing.pop(name)
    for name in got['buttons']:
        since = standing.setdefault(name, now)
        known = name in ANSWERS
        if known and ANSWERS[name]:
            service, clock = ANSWERS[name]
            skills.setdefault(service, {}).pop(clock, None)
        if known and ANSWERS[name] is None:
            continue
        if (not known or now - since >= 2 * DAY) and name not in told:
            told.append(name)
            controller.loop.event('screen_button_unanswered', button=name, known=known, days=(now - since) // DAY, alerts=got['alerts'][-3:])
            messages.append('The game shows a button that says "%s" and %s.' % (
                name, 'nothing the harness does has answered it yet' if known else 'the harness does not know that kind: a new skill is wanted'))
    return ' '.join(messages) or None
