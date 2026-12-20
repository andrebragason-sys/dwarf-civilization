"""How the fort feels, tracked once a game day (owner's request, 2026-12-07 16:14).

`moods.lua` reads, for every citizen, the game's own stress number, the needs
left unmet and the strongest recent feelings with the thought behind each.
Every game day one line goes to `moods.jsonl` in the fort's state folder, and a
summary to `skills.moods` in progress.json, for the stories and the web pages:

    {"year", "tick", "citizens", "bands": {"content", "getting_by", "unhappy",
     "miserable"}, "mean_stress", "needs": [[need, dwarves], ...],
     "bad_thoughts": [[thought, count], ...], "good_thoughts": [...],
     "moody": [{"name", "mood"}], "most_stressed": [{"name", "stress",
     "band", "soldier", "unmet", "felt": [{"emotion", "thought",
     "strength", "bad"}]}]}

The log says once a game week how the fort feels, and at once when a dwarf
becomes miserable. Read only: the mood rules act elsewhere.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'moods.lua').read_text(encoding='utf-8')
DAY = 1200
WEEK = 7 * DAY
RECENT = 28 * DAY  # Feelings from the last month count.


def read(steward, snapshot):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'recent': RECENT}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'MOODS_RESULT:' not in output:
        raise RuntimeError('No moods receipt')
    result = json.JSONDecoder().raw_decode(output.split('MOODS_RESULT:', 1)[1].lstrip())[0]
    for key in ('people', 'moody'):
        if result.get(key) == {}:
            result[key] = []
    for key in ('needs', 'thoughts'):
        if result.get(key) == []:
            result[key] = {}
    for person in result.get('people') or []:
        for key in ('unmet', 'felt'):
            if person.get(key) == {}:
                person[key] = []
    return result


def readable(word):
    """'NeedsUnfulfilled' or 'TAKE_IT_EASY' as plain words."""
    import re
    word = str(word).replace('_', ' ')
    word = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', word)
    return word.lower()


def summary(raw, year, tick):
    people = raw.get('people') or []
    thoughts = raw.get('thoughts') or {}
    bad = sorted(((k[1:], v) for k, v in thoughts.items() if k.startswith('-')), key=lambda kv: (-kv[1], kv[0]))
    good = sorted(((k[1:], v) for k, v in thoughts.items() if k.startswith('+')), key=lambda kv: (-kv[1], kv[0]))
    needs = sorted((raw.get('needs') or {}).items(), key=lambda kv: (-kv[1], kv[0]))
    worst = sorted(people, key=lambda p: -p.get('stress', 0))[:8]
    total = raw.get('total') or 0
    return {'year': year, 'tick': tick, 'citizens': total, 'bands': raw.get('bands') or {},
            'mean_stress': int(raw.get('stress_sum', 0) / total) if total else None,
            'needs': needs[:10], 'bad_thoughts': bad[:10], 'good_thoughts': good[:10],
            'moody': raw.get('moody') or [],
            'most_stressed': [{k: p.get(k) for k in ('name', 'stress', 'band', 'soldier', 'unmet', 'felt')} for p in worst]}


def report(line):
    b = line['bands']
    text = 'Moods: %d content, %d getting by, %d unhappy, %d miserable.' % (
        b.get('content', 0), b.get('getting_by', 0), b.get('unhappy', 0), b.get('miserable', 0))
    if line['needs']:
        text += ' Needs most often unmet: %s.' % ', '.join('%s (%d)' % (readable(k), v) for k, v in line['needs'][:3])
    if line['bad_thoughts']:
        text += ' What weighs on them: %s.' % ', '.join(readable(k) for k, _ in line['bad_thoughts'][:3])
    return text


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('moods', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, DAY):
        return None
    try:
        raw = read(controller.steward, snapshot)
    except Exception as exc:
        controller.loop.event('moods_failed', error=str(exc))
        return None
    line = summary(raw, snapshot.get('year'), snapshot.get('tick'))
    with (controller.loop.directory / 'moods.jsonl').open('a', encoding='utf-8') as f:
        f.write(json.dumps(line, ensure_ascii=False) + '\n')
    history = (memory.get('history') or [])[-59:] + [[now, line['bands'], line['mean_stress']]]
    miserable = sorted(p['name'] for p in raw.get('people') or [] if p.get('band') == 'miserable')
    newly = [n for n in miserable if n not in (memory.get('miserable') or [])]
    memory.update(last=line, history=history, miserable=miserable)
    messages = []
    if newly:
        by_name = {p['name']: p for p in raw.get('people') or []}
        for n in newly[:3]:
            p = by_name.get(n) or {}
            why = [readable(f['thought']) for f in p.get('felt') or [] if f.get('bad')][:2]
            messages.append('Moods: %s is miserable%s.' % (n.split(',')[0], (' (%s)' % ', '.join(why)) if why else ''))
        controller.loop.event('dwarves_miserable', names=newly)
    # The mood council (0.100.20): when few are content, the council chooses remedies for a season.
    try:
        from fortress_moodcouncil import consider
        council = consider(controller, line, now, snapshot)
    except Exception as exc:
        council = None
        controller.loop.event('mood_council_failed', error=str(exc)[:300])
    if council:
        messages.append(council)
    if due(memory, now, WEEK, key='reported_at'):
        messages.append(report(line))
        controller.loop.event('moods', bands=line['bands'], mean_stress=line['mean_stress'],
                              needs=line['needs'][:5], bad_thoughts=line['bad_thoughts'][:5])
    controller.loop.save()
    return ' '.join(messages) or None
