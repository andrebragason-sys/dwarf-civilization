"""Who writes the overseer's diary (owner, 2026-12-08 12:21: "it should be the expedition
leader, and change to whoever becomes the new one when that happens. If someone takes over
they should note that in their first dispatch, and say what happened to the previous leader
and how they felt about that, based on the available character information about each").

The overseer is the hold's leader: the expedition leader, and after an election the mayor
(or a baron, count or duke: `fortress_lore.OFFICERS['expedition_leader']`). The line of
leaders is kept in <state>/overseers.json:
    {"leaders": [{"id", "name", "label", "from": [year, tick], "to": [year, tick] | null,
                  "ended": "how their time ended", "announced": bool}]}
`step` (from fortress_lore) notices a new leader; the next diary page is then a dispatch
(`takeover_due`), and `facts` hands the writer who they are and, once, what became of the
leader before them. `writer_at` names the leader for any date, for the blog's bylines.
"""
import json
from pathlib import Path

from fortress_loop import atomic_write

YEAR = 403200
MONTHS = ('Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena',
          'Limestone', 'Sandstone', 'Timber', 'Moonstone', 'Opal', 'Obsidian')


def path(directory):
    return directory / 'overseers.json'


def load(directory):
    try:
        data = json.loads(path(directory).read_text(encoding='utf-8'))
        if isinstance(data, dict) and isinstance(data.get('leaders'), list):
            return data
    except (OSError, ValueError):
        pass
    return {'leaders': []}


def when(year, tick):
    return (year or 0) * YEAR + (tick or 0)


def date(mark):
    year, tick = mark
    return '%d %s, year %d' % (tick % 33600 // 1200 + 1, MONTHS[min(11, tick // 33600)], year)


def writer_at(directory, year, tick, data=None):
    """The leader who held the hold on that date, or None."""
    data = data if data is not None else load(directory)
    at = when(year, tick)
    found = None
    for leader in data['leaders']:
        start = when(*leader['from'])
        end = when(*leader['to']) if leader.get('to') else None
        if start <= at and (end is None or at < end):
            found = leader
    return found


def ending(person):
    """How a leader's time ended, from the record: dead (how), missing, or still here in another work."""
    death = person.get('death') or {}
    if death:
        cause = str(death.get('cause') or '').replace('_', ' ').lower()
        text = 'died on %s' % date((death.get('year', 0), death.get('tick', 0)))
        if cause:
            text += ' (%s)' % cause
        if death.get('killer') and cause != 'drain blood':  # Fair play: never a name for drained blood.
            text += ', killed by %s' % death['killer']
        return text
    if not person.get('alive'):
        return 'is no longer among the citizens; no death was observed'
    return 'is still in the hold, now %s' % (str(person.get('profession') or 'without a post').lower())


def step(controller, snapshot):
    """Notice a new leader. Returns a message when the leadership changed."""
    from fortress_lore import officer
    from fortress_story import label
    saga = controller.saga
    directory = controller.loop.directory
    data = load(directory)
    current = officer(saga, 'expedition_leader')
    if current is None:
        return None  # Nobody holds the post: the last leader's line stays open until someone does.
    last = data['leaders'][-1] if data['leaders'] else None
    if last and str(last['id']) == str(current.get('id')):
        if not last.get('keeper') and condemned(directory, current.get('id')):
            # Owner, 2026-12-10: a leader condemned by the Moot keeps the office in name, but the diary
            # passes to the council of the hold, in the bookkeeper's hand, until a new leader is chosen.
            now = [snapshot['year'], snapshot['tick']]
            last['to'] = now
            last['ended'] = 'was condemned by the Moot (%s) and is still %s in name' % (
                condemned(directory, current.get('id')), str(current.get('profession') or 'the leader').lower())
            data['leaders'].append(council_entry(current.get('id'), now))
            atomic_write(path(directory), data)
            controller.loop.event('overseer_changed', leader='the council of the hold', previous=last.get('label'))
            return 'The leader is condemned; the council of the hold keeps the diary now.'
        return None
    now = [snapshot['year'], snapshot['tick']]
    if last:
        if not last.get('to'):
            previous = saga.data['cast'].get(str(last['id'])) or {}
            death = previous.get('death') or {}
            last['to'] = [death['year'], death['tick']] if death.get('year') is not None else now
            last['ended'] = ending(previous)
    data['leaders'].append({'id': current.get('id'), 'name': current.get('name'), 'label': label(current),
                            # The line has no gap: the new hand starts where the old one stopped.
                            'from': list(last['to']) if last else list(current.get('first_seen') or now), 'to': None,
                            'ended': None, 'announced': last is None})
    atomic_write(path(directory), data)
    controller.loop.event('overseer_changed', leader=label(current), previous=last and last.get('label'))
    return 'The hold has a new leader, and so the diary a new hand: %s.' % label(current)


COUNCIL_LABEL = "the council of the hold, in the bookkeeper's hand"


def council_entry(condemned_id, now):
    # The id stays the condemned leader's, so the office is still seen as held by them; 'keeper' says
    # who writes. A new leader in the office ends it like any other hand.
    return {'id': condemned_id, 'keeper': 'council', 'name': 'The council of the hold', 'label': COUNCIL_LABEL,
            'from': list(now), 'to': None, 'ended': None, 'announced': False}


def condemned(directory, unit_id):
    """The Moot's sentence on this dwarf, in words, or None (history.jsonl moot_judgement)."""
    try:
        with open(Path(directory) / 'history.jsonl', encoding='utf-8') as handle:
            found = None
            for line in handle:
                if '"moot_judgement"' in line and ('"unit": %s,' % unit_id) in line:
                    row = json.loads(line)
                    if row.get('sentence') and row.get('sentence') not in ('none', 'nothing', 'watch', 'acquit'):
                        found = 'sentenced to %s' % ('death' if row['sentence'] == 'execute' else row['sentence'])
            return found
    except (OSError, ValueError):
        return None


def council_facts(controller, leader, data):
    """Who writes when the council keeps the diary: its members, and the condemned leader."""
    saga = controller.saga
    from fortress_lore import officer
    members = []
    for role in ('bookkeeper', 'militia_commander', 'chief_mason'):
        person = officer(saga, role)
        if person and str(person.get('id')) != str(leader['id']):
            members.append(saga.profile(person['id']) or {'name': person.get('name')})
    out = {'the_overseer': {'name': COUNCIL_LABEL, 'role': 'the council of the hold keeps this diary, written in the '
                                                              'bookkeeper\'s hand, until a new leader is chosen',
                            'since': date(leader['from']), 'members': members,
                            'the_condemned_leader': dict(saga.profile(leader['id']) or {},
                                                          what_became_of_them=data['leaders'][-2].get('ended')
                                                          if len(data['leaders']) > 1 else None),
                            'how_to_write': 'First person plural ("we"), the council\'s voice, plain and careful. '
                                            'The condemned leader is spoken of in the third person, by name.'}}
    return out


def takeover_due(directory):
    data = load(directory)
    return bool(data['leaders']) and not data['leaders'][-1].get('announced')


def facts(controller, kind):
    """Who writes, and (in the first dispatch after a change) the taking over, once."""
    saga, directory = controller.saga, controller.loop.directory
    data = load(directory)
    if not data['leaders']:
        return {}
    leader = data['leaders'][-1]
    if leader.get('keeper') == 'council':
        out = council_facts(controller, leader, data)
        if not leader.get('announced') and kind == 'dispatch':
            out['the_council_has_taken_the_diary'] = (
                'Open by saying that the council of the hold keeps this diary now, because the leader was condemned '
                '(what_became_of_them); say it plainly and without gloating, from what is supplied.')
            leader['announced'] = True
            atomic_write(path(directory), data)
        return out
    out = {'the_overseer': dict(saga.profile(leader['id']) or {'name': leader.get('label')},
                                role='leader of the hold, keeper of this diary', since=date(leader['from']))}
    if not leader.get('announced') and kind == 'dispatch' and len(data['leaders']) > 1:
        before = data['leaders'][-2]
        if before.get('keeper') == 'council' and len(data['leaders']) > 2:
            before = dict(data['leaders'][-3], ended=(data['leaders'][-3].get('ended') or '') +
                          '; the council of the hold kept the diary until now')
        out['you_have_just_taken_over'] = {
            'you': leader.get('label'), 'since': date(leader['from']),
            'the_leader_before_you': dict(saga.profile(before['id']) or {'name': before.get('label')},
                                          led_from=date(before['from']), what_became_of_them=before.get('ended')),
            'how_to_tell_it': 'Open by saying you have taken over the hold and this diary; say what became of '
                              'the leader before you and how you feel about it, from what is supplied about each '
                              'of you (traits, kin, feelings). Invent nothing.'}
        leader['announced'] = True
        atomic_write(path(directory), data)
    return out
