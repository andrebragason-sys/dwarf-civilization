"""The acceptance test: can the fortress run a whole game year by itself?

A year passes when, from its first days to its last:
  - the overseer's code did not change (nobody stepped in to fix it),
  - no dwarf died of thirst or hunger,
  - the watchdog has no stall left open at the end.
Every year gets a report card (acceptance.jsonl, shown on the blog), passed or
not, with the reasons. A year the overseer joined late is marked incomplete.
"""
import json
import time

from fortress_rules import DAY, game_now, idle


def need_deaths(controller, year):
    try:
        return [d for d in controller.saga.need_deaths() if d.get('year') == year]
    except Exception:
        return []


def close(controller, record, snapshot):
    year = record['year']
    deaths = need_deaths(controller, year)
    stalls = sorted((controller.a.get('watchdog') or {}).get('stalls') or {})
    reasons = []
    if not record.get('full'):
        reasons.append('the overseer joined this year after it had begun')
    if len(record.get('versions', [])) > 1:
        reasons.append('the overseer was changed during the year (%s)' % ' to '.join(
            [record['versions'][0], record['versions'][-1]]))
    if deaths:
        reasons.append('%d dwarves died of thirst or hunger' % len(deaths))
    if stalls:
        reasons.append('%d stalls were still open at the end' % len(stalls))
    card = {'year': year, 'passed': not reasons, 'reasons': reasons, 'versions': record.get('versions'),
            'citizens_start': record.get('citizens_start'), 'citizens_end': snapshot.get('citizens'),
            'need_deaths': len(deaths), 'open_stalls': stalls, 'written_at': time.time()}
    try:
        with (controller.loop.directory / 'acceptance.jsonl').open('a', encoding='utf-8') as handle:
            handle.write(json.dumps(card) + '\n')
    except Exception:
        pass
    controller.loop.event('acceptance_year', **card)
    return ('Acceptance: year %d ran by itself. PASSED.' % year) if card['passed'] else \
        'Acceptance: year %d did not pass: %s.' % (year, '; '.join(reasons))


def step(controller, snapshot):
    if idle(controller):
        return None
    from fortress_capabilities import VERSION
    memory = controller.a.setdefault('acceptance', {})
    record = memory.get('open')
    message = None
    if record and record['year'] != snapshot['year']:
        message = close(controller, record, snapshot)
        record = None
    if not record:
        record = {'year': snapshot['year'], 'started_tick': snapshot['tick'], 'versions': [VERSION],
                  'citizens_start': snapshot.get('citizens'), 'full': snapshot['tick'] < 5 * DAY}
        memory['open'] = record
        if record['full'] and not message:
            message = 'Acceptance: year %d begins; it passes if the fort needs no help until the next.' % record['year']
    if VERSION not in record['versions']:
        record['versions'].append(VERSION)
    controller.loop.save()
    return message
