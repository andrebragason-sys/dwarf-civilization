"""A ladder of measured goals. Each rung is judged from observations, never claimed.

The first two rungs gate what the overseer is allowed to start: no deeper
expansion until a season passes without a death from hunger or thirst, and no
military until a full year does.
"""
import re

YEAR = 403200
SEASON = YEAR // 4
RUNGS = (('well', 'Build a working underground well'),
         ('season', 'Survive one season with no death from hunger or thirst'),
         ('year', 'Survive one full year with no death from hunger or thirst'),
         ('caravan', 'Receive a trade caravan'),
         ('siege', 'Survive a season after the first siege or ambush'),
         ('fifty', 'Reach fifty citizens'),
         ('baron', 'Be raised to a barony'))
# The embark message says a caravan is *expected*; only an arrival counts.
CARAVAN = re.compile(r'caravan from .* (has )?arrived|merchants (from .* )?(have arrived|will be leaving|have embarked)|traders? (have|has) arrived', re.I)
ATTACK = re.compile(r'siege|ambush|vile force of darkness', re.I)
BARON = re.compile(r'\bbaron(y|ess)?\b', re.I)
# Shelter, beds, rooms and offices are needed from the first day. Only deeper
# expansion waits for a season, and the military for a year.
BASIC = {'starter', 'excavation', 'farming', 'facilities', 'production', 'automation', 'bedrooms', 'offices'}
SETTLED = BASIC | {'expansion'}


ARRIVAL = re.compile(r'caravan from .* is a welcome sight|merchants have arrived', re.I)


def update(memory, snapshot, need_death_times, announcements=()):
    """Advance the ladder kept in memory['ladder'] and return it."""
    now = snapshot['year'] * YEAR + snapshot['tick']
    ladder = memory.setdefault('ladder', {'started': now, 'passed': {}, 'flags': {}, 'report_mark': [0, -1]})
    flags, passed = ladder['flags'], ladder['passed']
    for item in announcements:
        text = str(item.get('text', ''))
        if ARRIVAL.search(text) or CARAVAN.search(text):
            flags.setdefault('caravan', now)
        if ATTACK.search(text):
            flags.setdefault('attack', now)
        if BARON.search(text):
            flags.setdefault('baron', now)
    mark = tuple(ladder['report_mark'])
    for report in snapshot.get('reports', []):
        stamp = (report['year'], report['id'])
        if stamp <= mark:
            continue
        text = str(report.get('text', ''))
        if CARAVAN.search(text):
            flags.setdefault('caravan', now)
        if ATTACK.search(text):
            flags.setdefault('attack', now)
        if BARON.search(text):
            flags.setdefault('baron', now)
        mark = max(mark, stamp)
    ladder['report_mark'] = list(mark)
    alive = snapshot.get('citizens', 0) > 0
    clean_since = max([ladder['started']] + [t for t in need_death_times if t <= now])
    checks = {'well': memory.get('skills', {}).get('well', {}).get('status') == 'working',
              'season': alive and now - clean_since >= SEASON,
              'year': alive and now - clean_since >= YEAR,
              'caravan': 'caravan' in flags,
              'siege': alive and 'attack' in flags and now - flags['attack'] >= SEASON,
              'fifty': snapshot.get('citizens', 0) >= 50,
              'baron': 'baron' in flags}
    for name, _ in RUNGS:
        if checks[name] and name not in passed:
            passed[name] = now
    ladder['current'] = next((name for name, _ in RUNGS if name not in passed), None)
    ladder['clean_ticks'] = now - clean_since
    return ladder


def goal_text(ladder):
    current = ladder.get('current') if ladder else RUNGS[0][0]
    return dict(RUNGS).get(current, 'All rungs passed; grow and endure')


def allowed(ladder, names):
    """Filter work areas by the rungs already passed."""
    passed = (ladder or {}).get('passed', {})
    if 'year' in passed:
        return list(names)
    permitted = SETTLED if 'season' in passed else BASIC
    return [name for name in names if name in permitted]
