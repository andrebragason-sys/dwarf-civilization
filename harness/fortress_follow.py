"""Characters to follow (0.81.0; owner, 2026-12-07 22:57: "a dwarven child has
murdered two people, this is abnormal behaviour; when abnormal behaviour is
detected we should mark that character as someone whose story we will follow
and tell, most often not from their perspective").

Once a game day `follow.lua` looks for abnormal behaviour the fort can see (fair
play: deaths on the record with a known killer, moods and shapes that show):
a child who has killed one of the fort's people, a citizen or resident who has
killed one, a dwarf seen in a were-beast's shape, a dwarf gone berserk, insane,
melancholy or raving. Each such dwarf is followed: kept in
`skills.follow.people` and in `followed.json` in the fort's state folder, with
why (every new reason is added), when it was first seen, and each day how they
are (alive, where, mood, stress, job, caged or chained). The storytellers tell
their stories, most often through the eyes of those around them.

At most MAX are followed; children who kill and those with the most victims
come first.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'follow.lua').read_text(encoding='utf-8')
DAY = 1200
MAX = 12
NOTE = ('Followed for abnormal behaviour. Tell their story mostly through the eyes of others: '
        'those who knew them, saw them, feared or pitied them; seldom from inside their head.')


def run(steward, snapshot, follow):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'follow': list(follow)}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'FOLLOW_RESULT:' not in output:
        raise RuntimeError('No follow receipt')
    result = json.JSONDecoder().raw_decode(output.split('FOLLOW_RESULT:', 1)[1].lstrip())[0]
    for key in ('found', 'followed'):
        if result.get(key) == {}:
            result[key] = []
    return result


def weight(found):
    """Who comes first when there are more than MAX."""
    return (0 if found.get('child') and found.get('victims') else 1, -len(found.get('victims') or []))


def merge(people, found, now, year):
    """Add new people and new reasons; returns the newly followed and the new reasons."""
    new_people, new_reasons = [], []
    for f in sorted(found, key=weight):
        key = str(f['id'])
        person = people.get(key)
        reason = f['kind'] + ((' (%s)' % ', '.join(v['name'].split(',')[0] for v in f['victims'])) if f.get('victims') else '')
        if person is None:
            if len(people) >= MAX:
                continue
            person = people[key] = {'id': f['id'], 'hf': f.get('hf'), 'name': f['name'], 'age': f.get('age'),
                                    'child': f.get('child'), 'since': now, 'since_year': year, 'reasons': [],
                                    'note': NOTE}
            new_people.append(person)
        if reason not in person['reasons']:
            person['reasons'].append(reason)
            if person not in new_people:
                new_reasons.append((person, reason))
        person['victims'] = sorted({v['name'] for v in f.get('victims') or []} | set(person.get('victims') or []))
    return new_people, new_reasons


def drop_hidden_killers(people, saga_data):
    """Fair play: nobody is followed for deaths by drained blood, whose killer the dwarves never
    saw (follow.lua skips them since 2026-12-08; this removes anyone followed for them before)."""
    drained = {str(p.get('name') or '') for p in (saga_data.get('cast') or {}).values()
               if str((p.get('death') or {}).get('cause') or '').upper() == 'DRAIN_BLOOD'}
    drained.discard('')
    for key in list(people):
        victims = [str(v).split(' "')[0].split(',')[0].strip() for v in people[key].get('victims') or []]
        if victims and all(v in drained for v in victims):
            del people[key]
            continue
        if any(v in drained for v in victims):
            people[key]['victims'] = [v for v in people[key].get('victims') or []
                                      if str(v).split(' "')[0].split(',')[0].strip() not in drained]
            people[key]['reasons'] = [r for r in people[key].get('reasons') or [] if not any(d in r for d in drained)]


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('follow', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, DAY):
        return None
    people = memory.setdefault('people', {})
    drop_hidden_killers(people, controller.saga.data if getattr(controller, 'saga', None) else {})
    try:
        result = run(controller.steward, snapshot, [int(k) for k in people])
    except Exception as exc:
        controller.loop.event('follow_failed', error=str(exc))
        return None
    new_people, new_reasons = merge(people, result.get('found') or [], now, snapshot.get('year'))
    for status in result.get('followed') or []:
        person = people.get(str(status.get('id')))
        if person:
            was = person.get('now') or {}
            person['now'] = dict(status, tick=now, year=snapshot.get('year'))
            if was.get('alive') and not status.get('alive'):
                new_reasons.append((person, 'has died'))
                person['reasons'].append('died in %s' % snapshot.get('year'))
    try:
        (controller.loop.directory / 'followed.json').write_text(
            json.dumps({'fort': snapshot.get('save'), 'note': NOTE, 'people': list(people.values())},
                       indent=2, ensure_ascii=False), encoding='utf-8')
    except OSError as exc:
        controller.loop.event('follow_write_failed', error=str(exc))
    messages = []
    for person in new_people:
        controller.loop.event('character_followed', person=person)
        messages.append('A story to follow: %s%s, %s.' % (
            person['name'].split(',')[0], ' (a child of %s)' % person['age'] if person.get('child') and person.get('age') is not None else '',
            '; '.join(person['reasons'])))
    for person, reason in new_reasons:
        controller.loop.event('followed_news', person=person['name'], reason=reason)
        messages.append('%s, whose story we follow: %s.' % (person['name'].split(',')[0], reason))
    controller.loop.save()
    return ' '.join(messages[:6]) or None
