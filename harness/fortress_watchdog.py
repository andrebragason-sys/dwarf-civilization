"""Nothing may get stuck silently.

Every rule reports what it does, but a rule can also simply stop moving: the
quarry once said "digging" for game days while its stair had been cancelled.
The watchdog looks at progress, not at failure:

  1. Rule services (well, core, quarry, trade): each has a progress signal (its
     status and plan). If the signal does not change for a set number of game
     days while the service is not finished, that is a stall.
  2. The game clock: time must move. Frozen for five real minutes is a stall.
  3. Digging: designations must turn into jobs and jobs into work.
  4. The overseer itself: a service failing cycle after cycle, or a story that
     has been writing for too long.

A stall is never silent: it is printed, recorded as an event, written to
stalls.jsonl (the blog shows it as a diagnostic), and, where one is known, a
fix is tried. Still stuck a week later, it is reported again.
"""
import json
import time

from fortress_ai import ROOT
from fortress_rules import DAY, game_now, idle

SOURCE = (ROOT / 'lua' / 'dig_watch.lua').read_text(encoding='utf-8')
UNSTALL = (ROOT / 'lua' / 'unstall.lua').read_text(encoding='utf-8')

# Service -> (statuses where sitting still is fine, game ticks without progress before it is a stall).
SERVICES = {
    'well': ({'working', 'waiting_mine', 'searching'}, 12 * DAY),   # Both waits end by themselves (fortress_probe, 0.100.423).
    'core': ({'ready', 'given_up'}, 3 * DAY),
    'quarry': ({'quarried', 'done', 'blocked'}, 5 * DAY),
    'trade': ({'ready', 'caravan', 'no_site'}, 3 * DAY),
}
WAIT = 84 * DAY           # 0.100.423: a wait nothing has come of for a season is a stall too, however fine waiting is.
REPEAT = 7 * DAY          # A stall still there a week later is reported again.
CLOCK_SECONDS = 300       # Real seconds the game clock may stand still.
DIG_IDLE = DAY            # Designations with no dig job worked for a day.
FAILING_CYCLES = 5        # A service failing this many cycles in a row.
WRITING_SECONDS = 2400    # A story still writing after 40 minutes.


def signal(name, memory):
    """What counts as progress for a service: its status and plan, not its clock."""
    plan = memory.get('plan') or {}
    last = memory.get('last') or {}      # 0.100.428: a shaft dug a level a look is moving, though its plan and status are the same
    keep = {k: plan.get(k) for k in ('phase', 'bottom', 'levels', 'start', 'kind', 'status') if k in plan}
    return json.dumps([memory.get('status'), keep, memory.get('needs'), (memory.get('depot') or {}).get('built')] +
                      [last.get(k) for k in ('stage', 'remaining') if last.get(k) is not None],
                      sort_keys=True, default=str)


def known_blocker(controller, name):
    """A reason the overseer already knows and has said (not silent)."""
    skills = controller.a.get('skills', {})
    blocked = (skills.get('supply') or {}).get('blocked') or []
    if name == 'well' and blocked:
        return '; '.join(blocked)
    if name == 'quarry' and (skills.get('quarry') or {}).get('status') == 'waiting_material':
        return 'waiting for wall material'
    return None


def dig_watch(steward, snapshot, clear=()):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'clear': {k: True for k in clear} or None}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'DIG_WATCH:' not in output:
        raise RuntimeError('No dig watch receipt')
    result = json.JSONDecoder().raw_decode(output.split('DIG_WATCH:', 1)[1].lstrip())[0]
    if result.get('unreached') == {}:
        result['unreached'] = []
    return result


class Watchdog:
    def __init__(self, controller):
        self.c = controller

    @property
    def memory(self):
        return self.c.a.setdefault('watchdog', {'services': {}, 'stalls': {}})

    def report(self, key, now, text, remedy=None, detail=None):
        """Report a stall once, and again a week later if it is still there."""
        stalls = self.memory['stalls']
        last = stalls.get(key)
        if last is not None and 0 <= now - last < REPEAT:
            return None
        stalls[key] = now
        record = {'year': now // 403200, 'tick': now % 403200, 'written_at': time.time(), 'stall': key,
                  'text': text, 'remedy': remedy, 'detail': detail}
        self.c.loop.event('stall', **record)
        try:
            with (self.c.loop.directory / 'stalls.jsonl').open('a', encoding='utf-8') as handle:
                handle.write(json.dumps(record, default=str) + '\n')
        except Exception:
            pass
        said = 'Watchdog: ' + text + ((' ' + remedy) if remedy else '')
        # The stuck ledger (0.100.96): the same stall again means the way tried is not working.
        ledger = self.memory.setdefault('ledger', {})
        ledger[key] = ledger.get(key, 0) + 1
        try:
            from fortress_resilience import escalate
            more = escalate(self.c, key, ledger[key], text)
        except Exception as exc:
            more = None
            self.c.loop.event('escalation_failed', stall=key, error=str(exc)[:200])
        return said + ((' ' + more) if more else '')

    def clear(self, key):
        self.memory['stalls'].pop(key, None)

    def services(self, now):
        messages = []
        skills = self.c.a.get('skills', {})
        seen = self.memory['services']
        for name, (fine, limit) in SERVICES.items():
            memory = skills.get(name)
            waits = str((memory or {}).get('status')).startswith(('waiting', 'searching'))
            if not memory or (memory.get('status') in fine and not waits) or memory.get('status') is None:
                seen.pop(name, None)
                self.clear('service:' + name)
                continue
            mark = signal(name, memory)
            if waits and memory['status'] in fine:   # What it waits for moves: levels of the mine dug, shafts sunk.
                mark += json.dumps([sum(1 for n, r in ((skills.get('rooms') or {}).get('rooms') or {}).items()
                                        if n.startswith('mine') and (r or {}).get('status') == 'done'),
                                    len((skills.get('probe') or {}).get('tried') or [])])
                limit = WAIT
            record = seen.get(name)
            if not record or record['signal'] != mark:
                seen[name] = {'signal': mark, 'since': now}
                self.clear('service:' + name)
                continue
            if now - record['since'] >= limit:
                days = (now - record['since']) // DAY
                blocker = known_blocker(self.c, name)
                text = '%s has not moved for %d game days (status "%s")%s.' % (
                    name, days, memory.get('status'), (': ' + blocker) if blocker else ', and no reason is known')
                message = self.report('service:' + name, now, text)
                if message:
                    messages.append(message)
        return messages

    def clock(self, snapshot):
        mark = [snapshot['year'], snapshot['tick']]
        record = self.memory.get('clock')
        if not record or record['mark'] != mark:
            if record and record.get('attempts'):  # Time moves again after a stall: say so.
                self.c.loop.event('stall_over', stall='clock', minutes=round((time.time() - record['since']) / 60),
                                  attempts=record['attempts'])
            self.memory['clock'] = {'mark': mark, 'since': time.time()}
            for key in [k for k in self.memory['stalls'] if k == 'clock' or k.startswith('clock:')]:
                self.clear(key)
            return None
        if time.time() - record['since'] >= CLOCK_SECONDS:
            # 0.98.0: unpausing alone did not help: the trade screen stops the clock without
            # the pause, and it stood open for 45 minutes. Close what can stop the clock,
            # every five minutes while time stands still, and say so each time.
            if time.time() - record.get('tried', 0) < CLOCK_SECONDS:
                return None
            record['tried'] = time.time()
            record['attempts'] = record.get('attempts', 0) + 1
            try:
                output = self.c.steward._run('lua', UNSTALL)
                result = json.JSONDecoder().raw_decode(output.split('UNSTALL_RESULT:', 1)[1].lstrip())[0]
                acted = result.get('acted') if isinstance(result.get('acted'), list) else []
                remedy = ('Unstuck: %s (the screen was %s).' % (', '.join(acted), result.get('focus'))) if acted else \
                    'Nothing open to close and no pause (the screen is %s); the game may be busy.' % result.get('focus')
            except Exception as exc:
                remedy = 'Could not reach the game: %s.' % exc
            minutes = (time.time() - record['since']) // 60
            return self.report('clock:%d' % record['attempts'], game_now(snapshot),
                               'game time has not moved for %d minutes.' % minutes, remedy)
        return None

    def digging(self, snapshot, now):
        state = dig_watch(self.c.steward, snapshot)
        self.memory['dig'] = state
        messages = []
        # A pick lying free and fewer miners than the fort should have: another dwarf takes it up.
        from fortress_metal import miners_wanted
        want = miners_wanted(snapshot.get('citizens')) + \
            ((self.c.a.get('skills') or {}).get('resilience') or {}).get('extra_miners', 0)  # The ledger's (0.100.96).
        want = min(want, max(miners_wanted(snapshot.get('citizens')), (snapshot.get('citizens') or 0) // 3))   # 0.100.409: never more than a third of the fort.
        if state.get('spare_picks', 0) > 0 and state.get('miners', 0) < want:
            from fortress_skills import miners
            crew = miners(self.c.steward, snapshot, want, assign=True)
            if crew.get('added'):
                self.c.loop.event('miners_added', added=crew['added'], wanted=want)
                messages.append('Miners: %s took up a pick (%d miners wanted for %d dwarves).' % (
                    ', '.join(m['name'] for m in crew['added']), want, snapshot.get('citizens') or 0))
        elif state.get('miners') and state.get('spare_picks') == 0 and now - self.memory.setdefault('picks_seen', now) >= DAY:   # Once a day: is every pick in the best hands?
            self.memory['picks_seen'] = now
            from fortress_skills import miners
            only = bool(((self.c.a.get('skills') or {}).get('metal') or {}).get('miners_only_dig'))   # fortress_bottleneck's lever
            for s in miners(self.c.steward, snapshot, 0, True, only_dig=only).get('swapped') or []:
                self.c.loop.event('pick_handed_over', **{'from': s['from'], 'to': s['to'], 'skill': s['skill'], 'was': s['was']})
                messages.append('Miners: %s gave the pick to %s, the better digger.' % (s['from'].split(',')[0], s['to'].split(',')[0]))
        if state.get('placed'):  # Planned furniture given a loose item of its kind (0.100.2).
            self.c.loop.event('furniture_placed', count=state['placed'])
            messages.append('Rooms: %d beds and other furniture that waited for a match were placed with the ones to hand.'
                            % state['placed'])
        if state.get('copies'):  # Second jobs on one tile, dropped by dig_watch (0.95.2).
            self.c.loop.event('job_copies_dropped', count=state['copies'], jobs=state.get('job_count'))
            if state['copies'] >= 50:
                messages.append('Watchdog: %d copies of digging, smoothing and engraving jobs (the same tile twice) '
                                'were dropped (of %d jobs).' % (state['copies'], state.get('job_count') or 0))
        # Designations nobody can reach, still there a day later, are dead: clear them.
        dead = self.memory.get('unreached') or {}
        current = set(state.get('unreached') or [])
        dead = {k: dead.get(k, now) for k in current}
        self.memory['unreached'] = dead
        if not current:  # Nothing unreachable any more: those stalls are over.
            for key in [k for k in self.memory['stalls'] if k.startswith('unreachable:')]:
                self.clear(key)
        old = [k for k, since in dead.items() if now - since >= DIG_IDLE]
        if old:
            cleared = dig_watch(self.c.steward, snapshot, clear=old).get('cleared', 0)
            # Remembered (0.100.96): a room whose ground is cleared again and again is left by fortress_rooms.
            counts = self.memory.setdefault('cleared_tiles', {})
            for k in old:
                counts[k] = counts.get(k, 0) + 1
            if len(counts) > 4000:
                for k in sorted(counts, key=counts.get)[:1000]:
                    counts.pop(k)
            for k in old:
                dead.pop(k, None)
            message = self.report('unreachable:' + ','.join(sorted(old))[:80], now,
                                  '%d tiles marked for digging could not be reached by any dwarf for a day (e.g. %s).' % (
                                      len(old), ', '.join(old[:3])), 'Their designations were cleared.')
            if message:
                messages.append(message)
        reachable = state['designated'] - state.get('unreached_count', 0)
        idle_dig = reachable > 0 and state['working'] == 0
        record = self.memory.get('dig_idle')
        if not idle_dig:
            self.memory['dig_idle'] = None
            self.clear('digging')
            return ' '.join(messages) or None
        if not record or reachable < record.get('reachable', reachable + 1):
            # First sight, or fewer tiles left than last time: somebody is digging.
            self.memory['dig_idle'] = {'since': now, 'designated': state['designated'], 'reachable': reachable}
            self.clear('digging')
            return ' '.join(messages) or None
        if now - record['since'] < DIG_IDLE:
            return ' '.join(messages) or None
        from fortress_skills import miners
        crew = miners(self.c.steward, snapshot, 3, assign=True)
        message = self.report('digging', now, '%d reachable tiles are marked for digging and nobody has dug for a day (%d miners).' % (
            reachable, state['miners']), 'Miners now: %s.' % crew.get('miners'), detail=state)
        if message:
            messages.append(message)
        return ' '.join(messages) or None

    def overseer(self, now):
        messages = []
        services = self.c.a.get('runtime', {}).get('services', {})
        failing = self.memory.setdefault('failing', {})
        for name, status in services.items():
            if status == 'failed':
                failing[name] = failing.get(name, 0) + 1
                if failing[name] >= FAILING_CYCLES:
                    message = self.report('failing:' + name, now, 'the %s service has failed %d cycles in a row.' % (
                        name, failing[name]))
                    if message:
                        messages.append(message)
            elif status == 'checked':
                failing.pop(name, None)
                self.clear('failing:' + name)
        # Timed on the controller itself, never saved: each run and each story
        # (a new future) starts its own clock.
        writing = getattr(self.c, '_writing', None)
        seen = getattr(self.c, '_writing_seen', None)
        self.memory.pop('writing_since', None)
        self.memory.pop('writing_name', None)
        if writing:
            if not seen or seen[0] is not writing[1]:
                self.c._writing_seen = (writing[1], time.time())
            elif time.time() - seen[1] >= WRITING_SECONDS:
                message = self.report('writing', now, '"%s" has been writing for %d minutes.' % (
                    writing[0], (time.time() - seen[1]) // 60))
                if message:
                    messages.append(message)
        else:
            self.c._writing_seen = None
            self.clear('writing')
        return messages


def step(controller, snapshot):
    if idle(controller):
        return None
    dog = Watchdog(controller)
    now = game_now(snapshot)
    messages = dog.services(now) + dog.overseer(now)
    for check in (lambda: dog.clock(snapshot), lambda: dog.digging(snapshot, now)):
        try:
            message = check()
            dog.memory['check_failures'] = 0
            dog.clear('watchdog')
        except Exception as exc:
            # One failure is the game saving at a season's turn; two in a row is worth saying.
            dog.memory['check_failures'] = dog.memory.get('check_failures', 0) + 1
            message = dog.report('watchdog', now, 'a watchdog check failed twice: %s.' % exc) \
                if dog.memory['check_failures'] >= 2 else None
        if message:
            messages.append(message)
    controller.loop.save()
    heartbeat(controller, snapshot, messages)
    return ' '.join(messages) or None


def heartbeat(controller, snapshot, messages):
    """A small file for whoever looks after the harness from outside (Claude's
    scheduled check-ins): when the overseer last ran a cycle, and what is open.
    A stale heartbeat means the overseer itself has stopped."""
    from fortress_capabilities import VERSION
    skills = controller.a.get('skills', {})
    record = {'time': time.time(), 'version': VERSION, 'year': snapshot['year'], 'tick': snapshot['tick'],
              'citizens': snapshot.get('citizens'), 'drink': (snapshot.get('supplies') or {}).get('DRINK'),
              'statuses': {k: (skills.get(k) or {}).get('status') for k in ('well', 'core', 'quarry', 'trade')},
              'goal': (skills.get('priorities') or {}).get('goal'),
              'open_stalls': sorted((controller.a.get('watchdog') or {}).get('stalls', {})),
              'stories': controller.a.get('stories'),  # Waiting for Claude (fortress_scribe).
              'messages': messages}
    try:
        path = controller.loop.directory / 'heartbeat.json'
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(record, indent=1, default=str), encoding='utf-8')
        temp.replace(path)
    except Exception:
        pass
