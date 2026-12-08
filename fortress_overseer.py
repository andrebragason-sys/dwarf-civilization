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
    out = {'the_overseer': dict(saga.profile(leader['id']) or {'name': leader.get('label')},
                                role='leader of the hold, keeper of this diary', since=date(leader['from']))}
    if not leader.get('announced') and kind == 'dispatch' and len(data['leaders']) > 1:
        before = data['leaders'][-2]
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
