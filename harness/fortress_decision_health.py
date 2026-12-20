"""Decision health (0.100.267; steering plan 1d, owner 2026-12-19 14:09: "Ollama has made the same priority decision,
'automation', 1335 times in a row over 5 days ... why is it always doing the same one").

Once a game day this reads the fort's history for the local model's decisions and keeps, for each kind of question,
how its answers are spread and the longest run of the same answer. A question answered the same way STREAK times in a
row is flagged once (event decision_loop, a harness note in the reply), so a loop like the priority's is seen within
a day instead of after five. The counts go to skills.decision_health for the dashboard and the weekly review.

What each decision event's answer is (the key that holds it):
"""
import json

from fortress_rules import game_now, idle

DAY = 1200
STREAK = 20
WINDOW = 3_000_000          # bytes of history read from its end
KEYS = {
    'ollama_priority_decision': lambda e: (e.get('decision') or {}).get('focus'),
    'season_council': lambda e: (e.get('choices') or {}).get('focus'),
    'institutions_council': lambda e: ','.join((e.get('order') or [])[:3]),
    'mood_council': lambda e: ','.join(e.get('remedies') or []),
    'moot_judgement': lambda e: e.get('sentence'),
    'petition_decided': lambda e: e.get('answer'),
    'threat_answered': lambda e: e.get('stance'),
    'world_council': lambda e: (e.get('choices') or {}).get('mission'),
    'council_held': lambda e: (e.get('plan') or '')[:60],
}


def tally(lines):
    """{kind: {'total', 'answers': {answer: n}, 'streak', 'streak_answer', 'last'}} from history lines, oldest first."""
    out = {}
    for line in lines:
        if '"event"' not in line:
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        get = KEYS.get(e.get('event'))
        if not get:
            continue
        answer = str(get(e) or '')
        rec = out.setdefault(e['event'], {'total': 0, 'answers': {}, 'streak': 0, 'streak_answer': None, 'last': None})
        rec['total'] += 1
        rec['answers'][answer] = rec['answers'].get(answer, 0) + 1
        rec['streak'] = rec['streak'] + 1 if answer == rec['last'] else 1
        rec['last'] = answer
        rec['streak_answer'] = answer
    for rec in out.values():
        rec['answers'] = dict(sorted(rec['answers'].items(), key=lambda kv: -kv[1])[:6])
        rec['kinds'] = len(rec['answers'])
    return out


def read_tail(path):
    try:
        with open(path, 'rb') as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - WINDOW))
            return f.read().decode('utf-8', 'replace').splitlines()[1:]
    except OSError:
        return []


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('decision_health', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    if memory.get('checked_at') is not None and 0 <= now - memory['checked_at'] < DAY:
        return None
    memory['checked_at'] = now
    counts = tally(read_tail(controller.loop.directory / 'history.jsonl'))
    memory['kinds'] = counts
    flagged = memory.setdefault('flagged', {})
    notes = []
    for kind, rec in counts.items():
        key = '%s:%s' % (kind, rec['last'])
        if rec['streak'] >= STREAK and kind not in ('petition_decided',) and flagged.get(kind) != key:
            flagged[kind] = key
            controller.loop.event('decision_loop', question=kind, answer=rec['last'], streak=rec['streak'], total=rec['total'])
            notes.append('%s answered "%s" %d times in a row' % (kind.replace('_', ' '), rec['last'], rec['streak']))
        elif rec['streak'] < STREAK and kind in flagged:
            flagged.pop(kind)
    controller.loop.save()
    if notes:
        return 'Decision health: ' + '; '.join(notes) + '. Worth a look: a question with one answer is no decision.'
    return None
