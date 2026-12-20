"""The fort's vital signs (0.96.0; the owner, 2026-12-08: "create a watchdog for
things like the jobs list reaching insane numbers").

In 261 the job list grew to 266,667 jobs, nearly all copies of the same
smoothing jobs, and the game crawled at a few steps a second for days before
anyone saw it. Every five minutes of real time `vitals.lua` measures the long
lists the game walks every step (jobs, by kind; items; units; animals; flows),
and the speed of the game (game steps per real minute). A list grown past its
bound, or a game crawling, is reported once when it starts, again every hour
while it lasts, and once when it is over. Copies of digging, smoothing and
engraving jobs (the same tile twice) are dropped whenever there are any, and
workshop work queued against no workshop (0.96.2) too.
"""
import json
import time

from fortress_ai import ROOT
from fortress_rules import idle

SOURCE = (ROOT / 'lua' / 'vitals.lua').read_text(encoding='utf-8')
EVERY = 300          # Seconds of real time between readings.
REPEAT = 3600        # A lasting alarm is told again this often.
YEAR = 403200
SLOW = 400           # Game steps per real minute below which the game is crawling (it ran ~360 in the flood).
KEEP = 48            # Readings kept for the record.


def bounds(citizens):
    """How long each list may grow before it is a problem, for a fort this size."""
    c = max(citizens or 0, 20)
    return {'jobs': max(3000, 30 * c), 'job_kind': max(1500, 15 * c), 'items': 250000, 'units': 2000,
            'animals': max(300, 5 * c), 'flows': 3000}


def read(steward, snapshot, act):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'act_orphans': True, 'act_stranded': True, 'act_woodcutters': True, 'top': 6}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'VITALS_RESULT:' not in output:
        raise RuntimeError('No vitals receipt')
    result = json.JSONDecoder().raw_decode(output.split('VITALS_RESULT:', 1)[1].lstrip())[0]
    if not isinstance(result.get('kinds'), list):
        result['kinds'] = []
    return result


def speed(history):
    """Game steps per real minute over the readings of the last ten minutes or so, or None."""
    rows = [h for h in history if not h.get('paused')]
    if len(rows) < 2:
        return None
    last = rows[-1]
    first = next((h for h in rows if last['time'] - h['time'] <= 900), rows[0])
    seconds = last['time'] - first['time']
    if seconds < 240:
        return None
    return round((last['game'] - first['game']) * 60 / seconds)


def alarms(state, rate, citizens):
    """What is out of bounds now, in words keyed by what it is."""
    limit, found = bounds(citizens), {}
    if state.get('jobs', 0) > limit['jobs']:
        top = ', '.join('%s %d' % (k['kind'], k['count']) for k in state.get('kinds', [])[:3])
        found['jobs'] = '%d jobs in the job list (bound %d; most: %s)' % (state['jobs'], limit['jobs'], top)
    for kind in state.get('kinds', []):
        if kind.get('count', 0) > limit['job_kind'] and 'jobs' not in found:
            found['job:' + str(kind.get('kind'))] = '%d %s jobs (bound %d)' % (kind['count'], kind['kind'], limit['job_kind'])
    for key, words in (('items', 'items in the world'), ('units', 'creatures on the map'),
                       ('animals', 'tame animals'), ('flows', 'flows (mist, smoke, miasma, magma)')):
        if (state.get(key) or 0) > limit[key]:
            found[key] = '%d %s (bound %d)' % (state[key], words, limit[key])
    if rate is not None and rate < SLOW:
        found['speed'] = 'the game is crawling: %d game steps a minute (below %d)' % (rate, SLOW)
    return found


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('vitals', {})
    if idle(controller):
        return None
    now = time.time()
    if now - memory.get('checked_at', 0) < EVERY:
        return None
    memory['checked_at'] = now
    last = memory.get('last') or {}
    # Copies are dropped whenever the last reading saw any, or before one has been taken.
    act = not last or (last.get('copies') or 0) > 0
    state = read(controller.steward, snapshot, act=act)
    history = memory.setdefault('history', [])
    history.append({'time': now, 'game': state.get('year', snapshot.get('year', 0)) * YEAR + (state.get('tick') or 0),
                    'paused': bool(state.get('paused')), 'jobs': state.get('jobs'), 'items': state.get('items'),
                    'units': state.get('units')})
    del history[:-KEEP]
    rate = speed(history)
    state['speed'] = rate
    memory['last'] = state
    citizens = state.get('citizens') or snapshot.get('citizens') or 0
    found = alarms(state, rate, citizens)
    open_ = memory.setdefault('open', {})
    messages = []
    if state.get('dropped'):
        controller.loop.event('job_copies_dropped', count=state['dropped'], jobs=state.get('jobs'), by='vitals')
        if state['dropped'] >= 50:
            messages.append('Vitals: %d copies of the same digging, smoothing or engraving job were dropped (of %d jobs).' % (
                state['dropped'], state.get('jobs') or 0))
    if state.get('orphans_dropped'):
        controller.loop.event('orphan_jobs_dropped', count=state['orphans_dropped'])
        messages.append('Vitals: %d workshop jobs queued against no workshop were dropped; the stocks will ask again.' % (
            state['orphans_dropped']))
    if state.get('woodcutters_added'):
        controller.loop.event('woodcutters_named', names=state['woodcutters_added'])
        messages.append('Vitals: nobody was felling trees; %s took up the axe (%d woodcutters).' % (
            ', '.join(n.split(',')[0].split(' "')[0] for n in state['woodcutters_added']), state.get('woodcutters') or 0))
    if state.get('released'):
        controller.loop.event('stranded_released', count=state['released'])
        messages.append('Vitals: %d things left sitting in workshops (brought for jobs long gone) were set down where '
                        'the haulers can take them.' % state['released'])
    for key, words in found.items():
        told = open_.get(key)
        if not told or now - told.get('told', 0) >= REPEAT:
            open_[key] = {'since': (told or {}).get('since', now), 'told': now}
            controller.loop.event('vitals_alarm', what=key, words=words, jobs=state.get('jobs'), speed=rate)
            messages.append('Vitals: %s.' % words)
    for key in [k for k in open_ if k not in found]:
        since = open_.pop(key).get('since', now)
        controller.loop.event('vitals_recovered', what=key, minutes=round((now - since) / 60))
        messages.append('Vitals: back within bounds (%s), after %d minutes.' % (key, round((now - since) / 60)))
    controller.loop.save()
    return ' '.join(messages) or None
