"""Live pages for the Dwarf Civilization blog: watch what the overseer (Ollama) is doing.

For every fort's state folder (*-progress with a history.jsonl) this writes:

  live-history.html  the fort's page: events, Ollama calls, charts, cast, maps
  history.js         every history.jsonl event as  dfEvent({...});
  status.js          name, world, latest observation, stuck warnings, Ollama health
  calls.js           every Ollama call: prompt, full reply, timing
  series.js          drinks / citizens / food / deaths / focus changes over game time
  cast.js            every dwarf the saga has met, with their story beats
  maps.js, maps/     seasonal read-only map snapshots (fair play: hidden tiles stay hidden)

and in the project folder:

  Dwarf Civilization Live.html  +  live-dashboard.js   the live dashboard

Browsers will not let a page opened from disk read .jsonl or .json files, but
they do let it load .js files, so the pages re-load these every few seconds.

A background syncer (`fortress_live.py --watch`, started by fortress_blog.render;
at most one at a time) keeps them current, sends desktop/phone notifications,
and can publish the site to a gh-pages branch. Apart from one read-only map
snapshot per game season it never talks to the game, so it cannot stop the fort.

Settings in config.json (all optional):
  "notifications": false          no notifications at all
  "desktop_notifications": false  no Windows pop-ups
  "ntfy_topic": "some-secret-name"  also send them to the ntfy phone app
  "map_snapshots": false          no seasonal map snapshots
  "publish_pages": true           push the site to the gh-pages branch
  "publish_pages_repo": "https://github.com/<you>/<site-repo>.git"  push it to a separate public repo instead
  "publish_pages_branch": "main"  branch to push to there (default gh-pages)
  "publish_pages_minutes": 60     how often
"""
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / 'autonomy-runtime'
PAGE_NAME = 'live-history.html'
SITE = ROOT / 'site'  # The web pages (clean-up phase 2): built here by fortress_blog and published from here.
DASHBOARD = SITE / 'Dwarf Civilization Live.html'
LOCK = RUNTIME / 'live-sync-2.json'
NOTIFY_STATE = RUNTIME / 'live-notify.json'
NOTIFY_LOG = RUNTIME / 'notifications.jsonl'
PAGES_DIR = SITE
YEAR_TICKS = 403200
SEASON_TICKS = 100800
MONTHS = ['Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena',
          'Limestone', 'Sandstone', 'Timber', 'Moonstone', 'Opal', 'Obsidian']
SEASONS = ['Spring', 'Summer', 'Autumn', 'Winter']
WELL_DONE = {'working', 'done', 'complete', 'built', 'ready', 'finished'}


# ----------------------------------------------------------------- small helpers

def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def read_jsonl(path):
    out = []
    try:
        with Path(path).open(encoding='utf-8', errors='replace') as f:
            for line in f:
                try:
                    value = json.loads(line)
                except ValueError:
                    continue
                if isinstance(value, dict):
                    out.append(value)
    except OSError:
        pass
    return out


def js_call(name, *values):
    # ensure_ascii keeps U+2028/2029 escaped, so every line is valid JavaScript.
    try:  # Fair play: a death by drained blood never names a killer, even in old records.
        from fortress_grave import public_scrub as scrub
        values = [scrub(v) for v in values]
    except ImportError:
        pass
    return '%s(%s);\n' % (name, ','.join(json.dumps(v, ensure_ascii=True, default=str) for v in values))


def atomic(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(text, encoding='utf-8')
    temp.replace(path)


def config():
    return read_json(ROOT / 'config.json', {})


def game_time(year, tick):
    """Years as a float, e.g. 254.5 is the middle of year 254."""
    if year is None or tick is None:
        return None
    return int(year) + int(tick) / YEAR_TICKS


def game_date(year, tick):
    if year is None or tick is None:
        return ''
    tick = int(tick)
    return '%d %s, year %s (%s)' % (tick % 33600 // 1200 + 1, MONTHS[min(tick // 33600, 11)], year,
                                    SEASONS[min(tick // SEASON_TICKS, 3)])


def choice_of(decision):
    if not isinstance(decision, dict):
        return ''
    for key in ('focus', 'action', 'approach', 'task_id', 'choice'):
        if decision.get(key):
            return str(decision[key])
    if decision.get('order'):
        return ' > '.join(map(str, decision['order']))
    return ''


def lua_string(value):
    return '"' + ''.join('\\%03d' % b for b in value.encode('utf-8')) + '"'


def duration(seconds):
    seconds = max(0, int(seconds))
    if seconds < 90:
        return '%d seconds' % seconds
    if seconds < 5400:
        return '%d minutes' % round(seconds / 60)
    if seconds < 172800:
        return '%.1f hours' % (seconds / 3600)
    return '%d days' % round(seconds / 86400)


def mtime(path):
    try:
        return Path(path).stat().st_mtime
    except OSError:
        return 0


# ----------------------------------------------------------------- one fort

SEASON_NAMES = ['Spring', 'Summer', 'Autumn', 'Winter']
BAD_MOODS = {'Melancholy', 'Depressed', 'Insane', 'Berserk', 'Traumatized', 'Stark raving mad', 'Stressed out'}


def mood_counts(people):
    """How the fort feels, from each citizen's stress: content, getting by, unhappy, miserable."""
    counts = {'content': 0, 'getting_by': 0, 'unhappy': 0, 'miserable': 0}
    for p in people or []:
        if not isinstance(p, dict) or p.get('mood') == 'Baby':
            continue
        stress = p.get('stress') or 0
        if p.get('mood') in BAD_MOODS or stress >= 90000:
            counts['miserable'] += 1
        elif stress >= 50000:
            counts['unhappy'] += 1
        elif stress <= -25000:
            counts['content'] += 1
        else:
            counts['getting_by'] += 1
    return counts if sum(counts.values()) else None


def ledger(directory):
    """The bookkeeper's ledger: each season's promises, kept or broken (season-plans.jsonl)."""
    try:
        from fortress_inworld import target
    except Exception:
        target = lambda t: t
    rows = []
    for plan in read_jsonl(Path(directory) / 'season-plans.jsonl'):
        results = (plan.get('grade') or {}).get('results') or []
        if not results:
            continue
        season = plan.get('season') if isinstance(plan.get('season'), int) else 0
        rows.append({'year': plan.get('year'), 'season': season,
                     'label': '%s %s' % (SEASON_NAMES[season % 4], plan.get('year')),
                     'g': game_time(plan.get('year'), season * SEASON_TICKS),
                     'kept': sum(1 for r in results if r.get('met')), 'broken': sum(1 for r in results if not r.get('met')),
                     'promises': [{'promise': target(str(r.get('target') or '')).replace('finish: ', 'finish '),
                                   'kept': bool(r.get('met'))} for r in results]})
    return rows


class Fort:
    """Everything the pages need about one state folder, kept current incrementally."""

    def __init__(self, directory):
        self.dir = Path(directory)
        self.offset = 0          # bytes of history.jsonl copied to history.js
        self.events = []
        self.call_offset = 0     # bytes of ollama-calls.jsonl copied to calls.js
        self.calls = []          # call metadata (no prompt text) for health stats
        self.prompts_seen = set()
        self.stamps = {}
        self.info = {}
        self._cast = (None, [])

    # -- identity -------------------------------------------------------
    def identity(self):
        progress = read_json(self.dir / 'progress.json', {})
        autonomy = progress.get('autonomy') or {}
        obs = autonomy.get('observation') or {}
        ident = obs.get('world_identity') or {}
        saga = read_json(self.dir / 'saga.json', {})
        name = saga.get('fort_name') or {}
        forts = read_json(ROOT / 'world-history.json', {}).get('fortresses', {})
        record = forts.get('%s|%s' % (ident.get('world'), ident.get('site') or obs.get('site'))) or next(
            (f for f in forts.values() if name and f.get('name') == name), {})
        strategy = (autonomy.get('planner') or {}).get('strategy') or {}
        supplies = obs.get('supplies') or {}
        dead = [c for c in (saga.get('cast') or {}).values() if not c.get('alive', True)]
        return {
            'fort': name.get('english') or (record.get('name') or {}).get('english') or obs.get('save') or self.dir.name,
            'native': name.get('native') or (record.get('name') or {}).get('native') or '',
            'world': ident.get('world') or record.get('world') or '',
            'site': ident.get('site') or obs.get('site') or record.get('site'),
            'civ': ident.get('civ'),
            'save': obs.get('save') or record.get('save') or '',
            'folder': self.dir.name,
            'has_saga': (self.dir / 'saga.json').exists(),
            'founded': record.get('first_year'),
            'last_year': record.get('last_year'),
            'fallen': bool(record.get('fallen')),
            'epitaph': record.get('epitaph') or '',
            'peak': record.get('peak_citizens') or saga.get('peak_citizens'),
            'deaths': record.get('deaths') if record.get('deaths') is not None else len(dead),
            'year': obs.get('year'),
            'tick': obs.get('tick'),
            'date': game_date(obs.get('year'), obs.get('tick')),
            'citizens': obs.get('citizens'),
            'drink': supplies.get('DRINK'),
            'food': sum(v for k, v in supplies.items() if k not in ('DRINK', 'SEEDS') and isinstance(v, (int, float))),
            'paused': obs.get('paused'),
            'mood': mood_counts(obs.get('people')),
            'focus': strategy.get('focus') or '',
            'focus_reason': strategy.get('reason') or '',
            'updated': mtime(self.dir / 'progress.json') or None,
        }

    # -- history ----------------------------------------------------------
    @staticmethod
    def _parse(raw):
        out = []
        for line in raw.decode('utf-8', 'replace').splitlines():
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if isinstance(value, dict):
                out.append(value)
        return out

    def sync_history(self):
        """Copy complete new lines of history.jsonl to history.js. True if anything new."""
        source = self.dir / 'history.jsonl'
        if not source.exists():
            return False
        size = source.stat().st_size
        target = self.dir / 'history.js'
        if size < self.offset or not target.exists() or not self.offset:
            data = source.read_bytes()
            end = data.rfind(b'\n') + 1
            self.events = self._parse(data[:end])
            atomic(target, ''.join(js_call('dfEvent', e) for e in self.events))
            self.offset = end
            return True
        if size == self.offset:
            return False
        with source.open('rb') as f:
            f.seek(self.offset)
            chunk = f.read(size - self.offset)
        end = chunk.rfind(b'\n') + 1
        if not end:
            return False
        new = self._parse(chunk[:end])
        with target.open('a', encoding='utf-8') as f:
            f.write(''.join(js_call('dfEvent', e) for e in new))
        self.events.extend(new)
        self.offset += end
        return bool(new)

    # -- Ollama calls -----------------------------------------------------
    def sync_calls(self):
        source = self.dir / 'ollama-calls.jsonl'
        target = self.dir / 'calls.js'
        if not source.exists():
            if not target.exists():
                atomic(target, '')
            return False
        size = source.stat().st_size
        rebuild = size < self.call_offset or not target.exists() or not self.call_offset
        if not rebuild and size == self.call_offset:
            return False
        with source.open('rb') as f:
            if not rebuild:
                f.seek(self.call_offset)
            chunk = f.read()
        end = chunk.rfind(b'\n') + 1
        if not end:
            return False
        if rebuild:
            self.calls, self.prompts_seen = [], set()
        lines = []
        for call in self._parse(chunk[:end]):
            for m in call.get('messages') or []:
                if m.get('prompt_id') and 'text' in m:
                    if m['prompt_id'] not in self.prompts_seen:
                        self.prompts_seen.add(m['prompt_id'])
                        lines.append(js_call('dfPrompt', m['prompt_id'], m['text']))
                    del m['text']
            lines.append(js_call('dfCall', call))
            self.calls.append({k: call.get(k) for k in ('start', 'end', 'seconds', 'caller', 'model', 'error',
                                                        'timeout', 'eval_count', 'eval_duration')})
        if rebuild:
            atomic(target, ''.join(lines))
            self.call_offset = end
        else:
            with target.open('a', encoding='utf-8') as f:
                f.write(''.join(lines))
            self.call_offset += end
        return True

    def health(self):
        """How Ollama is doing: speed, timeouts and errors, by the code that asked."""
        calls = self.calls
        hist_timeouts = [e for e in self.events if e.get('event') in ('priority_unavailable', 'writing_failed',
                                                                     'season_plan_failed')
                         and 'time' in str(e.get('error', '')).lower()]
        now = time.time()
        out = {'calls': len(calls), 'logged': bool(calls), 'history_timeouts': len(hist_timeouts),
               'history_timeouts_hour': sum(1 for e in hist_timeouts if now - e.get('time', 0) < 3600)}
        if not calls:
            return out
        by = {}
        for c in calls:
            b = by.setdefault(c.get('caller') or 'unknown', {'calls': 0, 'seconds': 0.0, 'max': 0.0, 'timeouts': 0,
                                                            'errors': 0, 'tokens': 0, 'eval_ns': 0})
            b['calls'] += 1
            s = float(c.get('seconds') or 0)
            b['seconds'] += s
            b['max'] = max(b['max'], s)
            if c.get('timeout'):
                b['timeouts'] += 1
            elif c.get('error'):
                b['errors'] += 1
            b['tokens'] += c.get('eval_count') or 0
            b['eval_ns'] += c.get('eval_duration') or 0
        rows = []
        for caller, b in sorted(by.items(), key=lambda kv: -kv[1]['calls']):
            rows.append({'caller': caller, 'calls': b['calls'], 'avg': round(b['seconds'] / b['calls'], 1),
                         'max': round(b['max'], 1), 'timeouts': b['timeouts'], 'errors': b['errors'],
                         'tokens_per_s': round(b['tokens'] / (b['eval_ns'] / 1e9), 1) if b['eval_ns'] else None})
        hour = [c for c in calls if now - (c.get('end') or 0) < 3600]
        out.update({
            'by_caller': rows,
            'timeouts': sum(r['timeouts'] for r in rows),
            'errors': sum(r['errors'] for r in rows),
            'avg': round(sum(float(c.get('seconds') or 0) for c in calls) / len(calls), 1),
            'hour_calls': len(hour),
            'hour_timeouts': sum(1 for c in hour if c.get('timeout')),
            'models': sorted({str(c.get('model')) for c in calls if c.get('model')}),
            'last_call': max((c.get('end') or 0) for c in calls),
        })
        return out

    # -- stuck detector -----------------------------------------------------
    def stuck(self, now=None):
        """Things that keep repeating without progress, as plain sentences."""
        now = now or time.time()
        warnings = []
        decisions = {}
        for e in self.events:
            name = e.get('event', '')
            if name.startswith('ollama_') and isinstance(e.get('decision'), dict):
                decisions.setdefault(name, []).append(e)
        for name, items in decisions.items():
            last = choice_of(items[-1].get('decision'))
            if not last:
                continue
            run = 0
            for e in reversed(items):
                if choice_of(e.get('decision')) != last:
                    break
                run += 1
            first = items[-run].get('time', now)
            span = items[-1].get('time', now) - first
            if run >= 6 and span >= 1800 and now - items[-1].get('time', 0) < 3 * 3600:
                label = name.replace('ollama_', '').replace('_decision', '').replace('_', ' ')
                reason = str((items[-1].get('decision') or {}).get('reason') or '')
                waiting = re.search(r"waiting for '?([A-Z_]{3,})'?", reason)
                warnings.append({'kind': 'repeat', 'key': '%s:%s' % (name, last), 'level': 'warn',
                                 'since': first, 'count': run,
                                 'text': 'Ollama has made the same %s decision, "%s", %d times in a row over %s%s.' % (
                                     label, last, run, duration(span),
                                     ' (still waiting for %s)' % waiting.group(1) if waiting else '')})
        # The same blocker named in most recent decisions, whatever was chosen.
        recent = [e for e in self.events if str(e.get('event', '')).startswith('ollama_')
                  and isinstance(e.get('decision'), dict)][-12:]
        blockers = {}
        for e in recent:
            for m in re.finditer(r"waiting for '?([A-Za-z_ ]{3,30}?)'?[ ,.)]", str(e['decision'].get('reason') or '') + ' '):
                blockers.setdefault(m.group(1).strip(), []).append(e)
        for blocker, items in blockers.items():
            items = list({id(e): e for e in items}.values())
            span = items[-1]['time'] - items[0]['time']
            if len(items) >= 6 and len(items) >= len(recent) * 0.6 and span >= 1800 and now - items[-1]['time'] < 3 * 3600:
                warnings.append({'kind': 'blocker', 'key': 'blocker:' + blocker, 'level': 'warn', 'since': items[0]['time'],
                                 'count': len(items),
                                 'text': 'Ollama keeps saying it is waiting for %s: %d of its last %d decisions over %s.' % (
                                     blocker, len(items), len(recent), duration(span))})
        # A project whose status has not moved for hours of real time.
        for name, label in (('well_progress', 'well'), ('quarry_progress', 'quarry'), ('core_progress', 'core')):
            items = [e for e in self.events if e.get('event') == name]
            if not items or str(items[-1].get('status')) in WELL_DONE | {'dug', 'quarried', 'given_up'}:
                continue
            status = items[-1].get('status')
            since = items[-1]['time']
            for e in reversed(items):
                if e.get('status') != status:
                    break
                since = e['time']
            if now - since > 2 * 3600 and not self.info.get('fallen'):
                warnings.append({'kind': 'project', 'key': '%s:%s' % (label, status), 'level': 'warn', 'since': since,
                                 'text': 'The %s has been "%s" for %s.' % (label, str(status).replace('_', ' '),
                                                                         duration(now - since))})
        services = {}
        for e in self.events[-400:]:
            if now - e.get('time', 0) < 3600 and e.get('event') in ('service_retry_pending', 'autonomy_retry_scheduled') \
                    and e.get('error'):
                services.setdefault(e.get('service') or 'autonomy', []).append(e)
        for service, items in services.items():
            if len(items) >= 5:
                error = str(items[-1].get('error'))
                if 'timed out' in error:
                    error = 'a DFHack command timed out'
                warnings.append({'kind': 'service', 'key': 'service:' + service, 'level': 'warn',
                                 'since': items[0]['time'], 'count': len(items),
                                 'text': 'The %s service failed %d times in the last hour: %s.' % (
                                     service, len(items), error[:160])})
        h = self.health()
        timeouts = max(h.get('hour_timeouts') or 0, h.get('history_timeouts_hour') or 0)
        if timeouts >= 3:
            warnings.append({'kind': 'ollama', 'key': 'ollama:timeouts', 'level': 'warn', 'count': timeouts,
                             'text': 'Ollama timed out %d times in the last hour.' % timeouts})
        if self.events and not self.info.get('fallen'):
            quiet = now - self.events[-1].get('time', now)
            if quiet > 900 and now - (self.info.get('updated') or 0) < 1800:
                warnings.append({'kind': 'silence', 'key': 'silence', 'level': 'bad',
                                 'text': 'No events for %s while the fort is loaded.' % duration(quiet)})
        emergencies = [e for e in self.events if e.get('event') == 'thirst_emergency']
        if emergencies and emergencies[-1].get('active') and not self.info.get('fallen'):
            warnings.insert(0, {'kind': 'thirst', 'key': 'thirst', 'level': 'bad', 'text': 'Thirst emergency is active.'})
        return warnings

    # -- time: real seconds <-> game time ------------------------------------
    def time_pairs(self):
        """(real time, game time) pairs from everything that carries both."""
        pairs = []
        for row in read_jsonl(self.dir / 'series.jsonl'):
            g = game_time(row.get('year'), row.get('tick'))
            if g is not None and row.get('time'):
                pairs.append((row['time'], g))
        for e in self.events:
            g = game_time(e.get('year'), e.get('tick'))
            if g is None and isinstance(e.get('beat'), dict) and e['beat'].get('kind') != 'announcement':
                g = game_time(e['beat'].get('year'), e['beat'].get('tick'))
            if g is not None and e.get('time'):
                pairs.append((e['time'], g))
        dates = {d.get('date'): game_time(d.get('year'), d.get('tick')) for d in read_jsonl(self.dir / 'diary.jsonl')}
        for e in self.events:
            if e.get('event') == 'diary_entry' and dates.get(e.get('date')) is not None:
                pairs.append((e['time'], dates[e['date']]))
        pairs.sort()
        clean, best = [], None
        for t, g in pairs:  # Game time never runs backwards; drop pairs that say it did.
            if best is None or g >= best:
                clean.append((t, g))
                best = g
        return clean

    @staticmethod
    def to_game(pairs, t):
        if not pairs:
            return None
        if t <= pairs[0][0]:
            return pairs[0][1]
        if t >= pairs[-1][0]:
            return pairs[-1][1]
        lo, hi = 0, len(pairs) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if pairs[mid][0] <= t:
                lo = mid
            else:
                hi = mid
        (t0, g0), (t1, g1) = pairs[lo], pairs[hi]
        return g0 if t1 == t0 else g0 + (g1 - g0) * (t - t0) / (t1 - t0)

    # -- charts --------------------------------------------------------------
    def series(self):
        saga = read_json(self.dir / 'saga.json', {})
        points = {}
        for row in list(saga.get('stock_log') or []) + read_jsonl(self.dir / 'series.jsonl'):
            g = game_time(row.get('year'), row.get('tick'))
            if g is not None:
                points.setdefault(round(g, 4), {'g': g, 'citizens': row.get('citizens'), 'drink': row.get('drink'),
                                                'food': row.get('food')})
        deaths, births = [], []
        for c in (saga.get('cast') or {}).values():
            if not c.get('alive', True):
                d = c.get('death') or {}
                g = game_time(d.get('year'), d.get('tick')) or game_time(*(list(c.get('last_seen') or []) + [None, None])[:2])
                deaths.append({'g': g, 'name': c.get('name'), 'profession': c.get('profession'),
                               'cause': (d.get('cause') or 'unknown').replace('_', ' ').lower(), 'id': c.get('id')})
        for b in saga.get('beats') or []:
            if b.get('kind') == 'birth':
                births.append({'g': game_time(b.get('year'), b.get('tick')), 'text': b.get('text')})
        pairs = self.time_pairs()
        focus, last = [], None
        for e in self.events:
            if e.get('event') == 'ollama_priority_decision':
                f = choice_of(e.get('decision'))
                if f and f != last:
                    g = self.to_game(pairs, e['time'])
                    if g is not None:
                        focus.append({'g': g, 'focus': f, 'time': e['time']})
                    last = f
        mood = []
        for row in read_jsonl(self.dir / 'series.jsonl'):
            g = game_time(row.get('year'), row.get('tick'))
            if g is not None and isinstance(row.get('mood'), dict):
                mood.append(dict(row['mood'], g=g))
        return {'points': sorted(points.values(), key=lambda p: p['g']),
                'deaths': sorted([d for d in deaths if d['g'] is not None], key=lambda d: d['g']),
                'births': [b for b in births if b['g'] is not None], 'focus': focus,
                'ledger': ledger(self.dir), 'mood': sorted(mood, key=lambda m: m['g']),
                'mood_now': (self.info or {}).get('mood') or mood_counts(
                    ((read_json(self.dir / 'progress.json', {}).get('autonomy') or {}).get('observation') or {}).get('people'))}

    def record_series(self, info):
        """Append the current observation to series.jsonl (one row per game day at most)."""
        if info.get('year') is None or info.get('tick') is None:
            return
        key = (info['year'], int(info['tick']) // 1200)
        if key == self.stamps.get('series_last'):
            return
        self.stamps['series_last'] = key
        with (self.dir / 'series.jsonl').open('a', encoding='utf-8') as f:
            f.write(json.dumps({'time': time.time(), 'year': info['year'], 'tick': info['tick'],
                                'citizens': info.get('citizens'), 'drink': info.get('drink'),
                                'food': info.get('food'), 'mood': info.get('mood')}) + '\n')

    # -- cast -------------------------------------------------------------------
    def cast(self):
        stamp = (mtime(self.dir / 'saga.json'), mtime(self.dir / 'diary.jsonl'), mtime(self.dir / 'people.json'),
                 mtime(self.dir / 'revelations.json'),
                 mtime(self.dir / 'portraits.json'), mtime(self.dir / 'story-links.json'), mtime(self.dir / 'world.json'),
                 mtime(self.dir / 'sentences.json'), mtime(self.dir / 'survey.json'))
        if self._cast[0] == stamp:
            return self._cast[1]
        saga = read_json(self.dir / 'saga.json', {})
        diary = read_jsonl(self.dir / 'diary.jsonl')
        beats = saga.get('beats') or []
        people = []
        known = (read_json(self.dir / 'people.json', {}) or {}).get('people') or {}
        portraits = read_json(self.dir / 'portraits.json', {}) or {}
        links = read_json(self.dir / 'story-links.json', {}) or {}
        revealed = (read_json(self.dir / 'revelations.json', {}) or {}).get('revealed') or {}
        world = read_json(self.dir / 'world.json', {}) or {}
        register = (read_json(self.dir / 'sentences.json', {}) or {}).get('cases') or {}
        cast_ids = {str(k) for k in (saga.get('cast') or {})}
        for c in (saga.get('cast') or {}).values():
            first = (c.get('name') or '').split(' ')[0]
            mentions = []
            for d in diary:
                text = d.get('text') or ''
                i = text.find(first) if first and len(first) > 2 else -1
                if i >= 0:
                    start = max(text.rfind('. ', 0, i) + 2, 0) if text.rfind('. ', 0, i) >= 0 else 0
                    stop = text.find('.', i)
                    mentions.append({'date': d.get('date'), 'kind': d.get('kind'),
                                     'text': text[start:stop + 1 if stop >= 0 else len(text)].strip()})
            people.append({
                'id': c.get('id'), 'name': c.get('name'), 'english': c.get('name_english'),
                'profession': c.get('profession'), 'sex': c.get('sex'), 'age': c.get('age'),
                'alive': c.get('alive', True), 'death': c.get('death'), 'first_seen': c.get('first_seen'),
                'first_date': game_date(*(list(c.get('first_seen') or []) + [None, None])[:2]),
                'last_seen': c.get('last_seen'), 'in_squad': c.get('in_squad'),
                'death_date': game_date((c.get('death') or {}).get('year'), (c.get('death') or {}).get('tick')),
                'skills': c.get('skills') or [], 'traits': c.get('traits') or [], 'kin': c.get('kin') or [],
                'feelings': (c.get('feelings') or [])[-4:],
                'beats': [{'kind': b.get('kind'), 'date': game_date(b.get('year'), b.get('tick')), 'text': b.get('text')}
                          for b in beats if c.get('id') in (b.get('who') or []) and b.get('kind') != 'founding'],
                'mentions': mentions[-8:],
            })
            extra = known.get(str(c.get('id'))) or {}  # Friends and grudges (people_observe.lua).
            people[-1].update({'friends': extra.get('friends') or [], 'grudges': []})  # Grudges are not shown (owner, 2026-12-19).
            portrait = portraits.get(str(c.get('id')))
            if portrait and c.get('alive', True):
                from fortress_grave import scrub
                people[-1]['portrait'] = {'file': portrait.get('file'), 'date': portrait.get('date'),
                                          'place': portrait.get('place'), 'prompt': scrub(portrait.get('prompt') or '')}
            people[-1]['stories'] = links.get(str(c.get('id'))) or []
            try:  # Posts, squads, gods, masters, pets, kills (fortress_legends; masked: posts and squads only).
                import fortress_legends
                people[-1]['lore'] = fortress_legends.person_lore(world, c.get('id'), c.get('name'), cast_ids)
            except Exception as exc:
                people[-1]['lore_error'] = str(exc)[:120]
            try:  # Treatments, parts lost, their room and their old home (fortress_almanac).
                import fortress_almanac
                people[-1].update(fortress_almanac.person(self.dir, c.get('id')))
            except Exception as exc:
                people[-1]['almanac_error'] = str(exc)[:120]
            case = register.get(str(c.get('id')))
            if case:  # The Moot's sentences on them, and what was done (fortress_register).
                people[-1]['judged'] = [{'date': h.get('date'), 'sentence': h.get('sentence')} for h in case.get('hearings') or []]
                people[-1]['judged_outcome'] = case.get('outcome')
            from fortress_grave import masked
            if masked(c.get('name') or '') != (c.get('name') or ''):  # Going by another name: nothing of the own.
                people[-1].update({'english': None, 'age': None, 'kin': []})
            else:
                unmasked = revealed.get(str(c.get('id')))
                if unmasked:  # Found out: their own name now, and who they were known as.
                    people[-1]['known_as'] = {'shown': unmasked.get('shown'), 'cover': unmasked.get('cover'),
                                              'role': unmasked.get('role_words'), 'date': unmasked.get('date')}
        people.sort(key=lambda p: (not p['alive'], list(p.get('first_seen') or [0, 0]), p.get('name') or ''))
        self._cast = (stamp, people)
        return people

    # -- maps -------------------------------------------------------------------
    def maps_index(self):
        out = []
        for path in sorted((self.dir / 'maps').glob('*.js')):
            m = re.match(r'(\d+)-(\d)$', path.stem)
            if m:
                out.append({'file': 'maps/' + path.name, 'year': int(m.group(1)), 'season': int(m.group(2)),
                            'label': '%s of year %s' % (SEASONS[int(m.group(2))], m.group(1))})
        return out

    def snapshot(self, info):
        """One read-only DFHack call for this season's map. Returns the file written, or None if done already."""
        if info.get('year') is None or not info.get('save'):
            return None
        season = int(info.get('tick') or 0) // SEASON_TICKS
        target = self.dir / 'maps' / ('%s-%d.js' % (info['year'], season))
        if target.exists():
            return None
        payload = {'save': info['save'], 'site': info['site'], 'radius': 36, 'depth': 14}
        start = next((e.get('start') for e in self.events if e.get('event') == 'core_site_chosen'), None)
        if isinstance(start, dict) and {'x', 'y', 'z'} <= set(start):
            payload.update(x=start['x'], y=start['y'], z=start['z'])
        source = (ROOT / 'lua' / 'map_snapshot.lua').read_text(encoding='utf-8')
        code = 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + source
        # Its own DFHack call with a longer timeout than the harness's 20 s: reading
        # ~100k tiles can take a while when the game is busy. Read-only either way.
        settings = config()
        folder = RUNTIME / 'commands'
        folder.mkdir(parents=True, exist_ok=True)
        script = folder / 'map-snapshot.lua'
        script.write_text(code, encoding='utf-8')
        result = subprocess.run([settings['dfhack_executable'], 'lua', '-f', str(script)], cwd=settings.get('df_directory'),
                                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=90,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        output = (result.stdout or '') + (result.stderr or '')
        if result.returncode and 'MAP_SNAPSHOT:' not in output:
            raise RuntimeError(output.strip()[-300:] or 'dfhack-run failed')
        marker = output.rfind('MAP_SNAPSHOT:')
        if marker < 0:
            raise RuntimeError('map snapshot printed nothing')
        data = json.JSONDecoder().raw_decode(output[marker + len('MAP_SNAPSHOT:'):].lstrip())[0]
        data['label'] = '%s of year %s' % (SEASONS[season], info['year'])
        data['taken'] = time.time()
        atomic(target, js_call('dfMap', data))
        return target

    def observe_beasts(self, info):
        """Read-only: the great dangers the dwarves can see (beasts_observe.lua), folded
        into <fort>/beasts.json for the grave tidings and the front page."""
        if info.get('year') is None or not info.get('save'):
            return None
        from fortress_grave import merge, read
        payload = {'save': info['save'], 'site': info['site']}
        code = 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + \
            (ROOT / 'lua' / 'beasts_observe.lua').read_text(encoding='utf-8')
        settings = config()
        folder = RUNTIME / 'commands'
        folder.mkdir(parents=True, exist_ok=True)
        script = folder / 'beasts-observe.lua'
        script.write_text(code, encoding='utf-8')
        result = subprocess.run([settings['dfhack_executable'], 'lua', '-f', str(script)], cwd=settings.get('df_directory'),
                                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        output = (result.stdout or '') + (result.stderr or '')
        marker = output.rfind('BEASTS_RESULT:')
        if marker < 0:
            raise RuntimeError(output.strip()[-300:] or 'beast observation printed nothing')
        observed = json.JSONDecoder().raw_decode(output[marker + len('BEASTS_RESULT:'):].lstrip())[0]
        if isinstance(observed.get('invaders'), list):  # An empty Lua table arrives as [].
            observed['invaders'] = {}
        announcements = [row for row in read_jsonl(self.dir / 'announcements.jsonl') if isinstance(row, dict)]
        announcements += [b for b in (read_json(self.dir / 'saga.json', {}) or {}).get('beats') or []
                          if b.get('kind') in ('threat', 'announcement', 'death')]
        state = merge(read(self.dir / 'beasts.json'), observed, announcements)
        atomic(self.dir / 'beasts.json', json.dumps(state, ensure_ascii=False, indent=1))
        return state

    def observe_land(self, info):
        """Read-only: what the land around the fort looks like (land_observe.lua), for the
        pictures (fortress_pictures reads <fort>/land.json). What was once seen stays seen."""
        if info.get('year') is None or not info.get('save'):
            return None
        payload = {'save': info['save'], 'site': info['site'], 'radius': 40}
        code = 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + \
            (ROOT / 'lua' / 'land_observe.lua').read_text(encoding='utf-8')
        settings = config()
        folder = RUNTIME / 'commands'
        folder.mkdir(parents=True, exist_ok=True)
        script = folder / 'land-observe.lua'
        script.write_text(code, encoding='utf-8')
        result = subprocess.run([settings['dfhack_executable'], 'lua', '-f', str(script)], cwd=settings.get('df_directory'),
                                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=90,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        output = (result.stdout or '') + (result.stderr or '')
        marker = output.rfind('LAND_RESULT:')
        if marker < 0:
            raise RuntimeError(output.strip()[-300:] or 'land observation printed nothing')
        land = json.JSONDecoder().raw_decode(output[marker + len('LAND_RESULT:'):].lstrip())[0]
        for key in ('surface', 'trees', 'fungus', 'below', 'failed'):
            if land.get(key) == []:
                land[key] = {}
        old = read_json(self.dir / 'land.json', {}) or {}
        seen = dict(old.get('ever') or {})
        below = land.get('below') or {}
        for key, flag in (('caverns', below.get('CAVERN_GROWTH') or below.get('CAVERN_FLOOR_SOIL')),
                          ('magma', below.get('MAGMA') or (land.get('surface') or {}).get('LAVA')),
                          ('underground_water', below.get('WATER'))):
            if flag:
                seen[key] = seen.get(key) or [land.get('year'), land.get('tick')]
        land['ever'] = seen
        land['taken'] = time.time()
        atomic(self.dir / 'land.json', json.dumps(land, ensure_ascii=False, indent=1))
        return land

    def observe_scene(self, info, where):
        """Read-only: what is really at one place (scene_observe.lua), for a picture. `where`:
        zone / unit / name / x,y,z and radius. Returns the reading."""
        payload = {'save': info['save'], 'site': info['site']}
        payload.update({k: where[k] for k in ('zone', 'unit', 'name', 'x', 'y', 'z', 'radius', 'room_of') if k in where})
        code = 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + \
            (ROOT / 'lua' / 'scene_observe.lua').read_text(encoding='utf-8')
        settings = config()
        folder = RUNTIME / 'commands'
        folder.mkdir(parents=True, exist_ok=True)
        script = folder / 'scene-observe.lua'
        script.write_text(code, encoding='utf-8')
        result = subprocess.run([settings['dfhack_executable'], 'lua', '-f', str(script)], cwd=settings.get('df_directory'),
                                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        output = (result.stdout or '') + (result.stderr or '')
        marker = output.rfind('SCENE_RESULT:')
        if marker < 0:
            raise RuntimeError(output.strip()[-300:] or 'scene observation printed nothing')
        scene = json.JSONDecoder().raw_decode(output[marker + len('SCENE_RESULT:'):].lstrip())[0]
        for key in ('buildings', 'workshops', 'floor', 'walls', 'liquids', 'plants', 'others', 'failed', 'colours'):
            if scene.get(key) == []:
                scene[key] = {}
        from fortress_scene import cast_names  # The stories' names for everyone: never a second name.
        return cast_names(scene, (read_json(self.dir / 'saga.json', {}) or {}).get('cast'))

    def observe_script(self, info, name, marker, payload=None, timeout=90):
        """Run one read-only *_observe.lua of the project with `p` (save, site, payload); return its JSON."""
        if not re.fullmatch(r'[a-z_]+_observe\.lua', name) or not (ROOT / 'lua' / name).is_file():
            raise ValueError('not an observer: %s' % name)
        data = dict(payload or {}, save=info['save'], site=info['site'])
        code = 'local p=require("json").decode(' + lua_string(json.dumps(data)) + ');\n' + \
            (ROOT / 'lua' / name).read_text(encoding='utf-8')
        settings = config()
        folder = RUNTIME / 'commands'
        folder.mkdir(parents=True, exist_ok=True)
        script = folder / name.replace('_', '-')
        script.write_text(code, encoding='utf-8')
        result = subprocess.run([settings['dfhack_executable'], 'lua', '-f', str(script)], cwd=settings.get('df_directory'),
                                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        output = (result.stdout or '') + (result.stderr or '')
        at = output.rfind(marker)
        if at < 0:
            raise RuntimeError(output.strip()[-300:] or '%s printed nothing' % name)
        return json.JSONDecoder().raw_decode(output[at + len(marker):].lstrip())[0]

    def scene_requests(self, info):
        """Pictures redrawn from the chat or tests ask for a scene by dropping a request in
        autonomy-runtime/scene-requests/<name>.json; the reading goes to scene-results/<name>.json."""
        inbox, outbox = RUNTIME / 'scene-requests', RUNTIME / 'scene-results'
        if not inbox.exists():
            return
        outbox.mkdir(parents=True, exist_ok=True)
        for request in sorted(inbox.glob('*.json'))[:6]:
            try:
                where = json.loads(request.read_text(encoding='utf-8'))
                if where.get('script'):  # Any read-only observer of the project, by name.
                    answer = self.observe_script(info, where['script'], where.get('marker') or 'RESULT:', where.get('p'))
                else:
                    answer = self.observe_scene(info, where)
            except Exception as exc:
                answer = {'status': 'failed', 'error': ('%s: %s' % (type(exc).__name__, exc))[-300:]}
            atomic(outbox / request.name, json.dumps(answer, ensure_ascii=False, indent=1))
            try:
                request.unlink()
            except OSError:
                pass

    # The places the writers may describe (fortress_desk: the_hold_as_it_looks), one a turn.
    PLACES = (('gate', 'the gate', None), ('dining', 'the dining hall', 9), ('city_tavern', 'the tavern', 9),
              ('tavern', 'the old tavern', 8), ('city_temple', 'the temple', 9), ('city_library', 'the library', 8),
              ('city_hospital', 'the hospital', 9), ('burial_hall', 'the hall of the dead', 9),
              ('offices', 'the offices', 8), ('drill_hall', 'the drill hall', 9), ('great1', 'the great hall', 10),
              ('civic_jail', 'the jail', 6))

    def observe_places(self, info):
        """Read one place of the hold (scene_observe.lua, read-only) into <fort>/scenes.json."""
        skills = ((read_json(self.dir / 'progress.json', {}) or {}).get('autonomy') or {}).get('skills') or {}
        rooms = (skills.get('rooms') or {})
        scenes = read_json(self.dir / 'scenes.json', {}) or {}
        places = scenes.setdefault('places', {})
        turn = scenes.get('turn', 0)
        choices = []
        for key, label, radius in self.PLACES:
            if key == 'gate':
                gate = rooms.get('gate') or {}
                if gate.get('x') is not None:
                    choices.append((key, label, {'x': gate['x'], 'y': gate['y'], 'z': gate['z'], 'radius': 16}))
                continue
            room = (rooms.get('rooms') or {}).get(key) or {}
            if room.get('zone') is not None and room.get('status') in ('done', 'furnishing'):
                choices.append((key, label, {'zone': room['zone'], 'radius': radius}))
        if not choices:
            return None
        key, label, where = choices[turn % len(choices)]
        scenes['turn'] = turn + 1
        try:
            reading = self.observe_scene(info, where)
            if reading.get('status') == 'observed':
                places[key] = {'label': label, 'reading': reading, 'taken': time.time(),
                               'date': game_date(reading.get('year'), reading.get('tick'))}
        finally:
            atomic(self.dir / 'scenes.json', json.dumps(scenes, ensure_ascii=False, indent=1))
        return key

    def portraits(self, info):
        """One living dwarf a turn drawn in their own room, for their page (owner, 2026-12-08: "picture
        in own room"). Only what is there is drawn (fortress_scene); a dwarf with no room of their own
        is drawn where they are. Each portrait is renewed after three days."""
        import fortress_scene
        import fortress_beastlook
        saga = read_json(self.dir / 'saga.json', {}) or {}
        cast = [c for c in (saga.get('cast') or {}).values() if c.get('alive')]
        if not cast:
            return None
        index = read_json(self.dir / 'portraits.json', {}) or {}
        followed = set((saga.get('followed') or {}).keys())
        lead = re.compile(r'leader|mayor|baron|count|duke|manager|bookkeeper|broker|militia|captain|sheriff|chief|hammerer', re.I)
        ranked = sorted(cast, key=lambda c: (str(c['id']) not in followed, not lead.search(str(c.get('profession') or '')),
                                             -(c.get('beats') or 0)))
        due = [c for c in ranked if time.time() - (index.get(str(c['id'])) or {}).get('taken', 0) > 3 * 86400]
        if not due:
            return None
        person = due[0]
        try:
            reading = self.observe_scene(info, {'room_of': person['id'], 'radius': 4})
            place = 'in their own room'
        except Exception:
            reading = self.observe_scene(info, {'unit': person['id'], 'radius': 6})
            place = 'where they were found'
        if reading.get('status') != 'observed':
            raise RuntimeError('not observed')
        land = read_json(self.dir / 'land.json', {}) or {}
        name = str(person.get('name') or '')
        extra = {'seed': int(person['id']) % 97, 'looks': fortress_beastlook.known(self.dir),
                 'note': 'A portrait of %s %s, as the hold stood on %s.' % (name, place,
                                                                         game_date(reading.get('year'), reading.get('tick')))}
        folder = self.dir / 'pictures'
        folder.mkdir(exist_ok=True)
        file = 'pictures/portrait-%s.png' % person['id']
        fortress_scene.draw('followed', reading, land, extra).png(self.dir / file)
        index[str(person['id'])] = {'file': file, 'taken': time.time(), 'place': place,
                                    'date': game_date(reading.get('year'), reading.get('tick')),
                                    'prompt': fortress_scene.prompt('followed', reading, land, name, extra)}
        atomic(self.dir / 'portraits.json', json.dumps(index, ensure_ascii=False, indent=1))
        return person['id']

    # -- writing everything -------------------------------------------------
    def write_status(self, now=None):
        info = self.identity()
        self.info = info
        info['stuck'] = self.stuck(now)
        info['health'] = self.health()
        info['last_event'] = self.events[-1].get('time') if self.events else None
        info['events'] = len(self.events)
        atomic(self.dir / 'status.js', js_call('dfStatus', info))
        return info

    def write_extras(self):
        atomic(self.dir / 'series.js', js_call('dfSeries', self.series()))
        atomic(self.dir / 'cast.js', js_call('dfCast', self.cast()))
        atomic(self.dir / 'maps.js', js_call('dfMaps', self.maps_index()))

    def write_page(self, blog_href='../Dwarf Civilization Blog.html'):
        info = self.info or self.identity()
        template = (ROOT / 'live_template.html').read_text(encoding='utf-8')
        page = (template.replace('__INFO__', json.dumps(info, ensure_ascii=True, default=str).replace('</', '<\\/'))
                .replace('__BLOG__', blog_href)
                .replace('__TITLE__', html.escape(str(info.get('fort'))) + ' &middot; live history'))
        atomic(self.dir / PAGE_NAME, with_months(page))

    def summary(self):
        """Numbers for the blog's comparison table and fort cards."""
        if not self.events:  # Read only: the syncer owns the .js files.
            self.events = read_jsonl(self.dir / 'history.jsonl')
            self.calls = [{k: c.get(k) for k in ('start', 'end', 'seconds', 'caller', 'model', 'error', 'timeout',
                                                 'eval_count', 'eval_duration')}
                          for c in read_jsonl(self.dir / 'ollama-calls.jsonl')]
        info = self.info = self.info or self.identity()
        series = self.series()
        pts = series['points']
        start = pts[0]['g'] if pts else None
        first_year = [p for p in pts if start is not None and p['g'] - start <= 1.0 and p.get('drink') is not None]
        pairs = self.time_pairs()
        well = next((e for e in self.events if e.get('event') == 'well_progress' and e.get('status') in WELL_DONE), None)
        well_g = self.to_game(pairs, well['time']) if well else None
        decisions = [e for e in self.events if str(e.get('event', '')).startswith('ollama_')]
        problems = [e for e in self.events if e.get('error') or e.get('ok') is False]
        rungs = [e.get('rung') for e in self.events if e.get('event') == 'ladder_rung_passed']
        h = self.health()
        span = (pts[-1]['g'] - start) if pts else None
        return {
            'folder': self.dir.name, 'fort': info.get('fort'), 'native': info.get('native'),
            'fallen': info.get('fallen'), 'epitaph': info.get('epitaph'), 'world': info.get('world'),
            'founded': info.get('founded') or (int(start) if start else None), 'last_year': info.get('last_year'),
            'years': round(span, 2) if span is not None else None,
            'peak': info.get('peak') or max((p.get('citizens') or 0 for p in pts), default=None),
            'deaths': info.get('deaths'), 'citizens': info.get('citizens'), 'drink': info.get('drink'),
            'causes': sorted({d['cause'] for d in series['deaths']}),
            'well_days': round((well_g - start) * 336) if well_g is not None and start is not None else None,
            'well_status': next((e.get('status') for e in reversed(self.events) if e.get('event') == 'well_progress'), None),
            'first_year_min_drink': min((p['drink'] for p in first_year), default=None),
            'rungs': list(dict.fromkeys(r for r in rungs if r)),
            'decisions': len(decisions), 'problems': len(problems),
            'ollama_avg': h.get('avg'), 'ollama_timeouts': (h.get('timeouts') or 0) + (h.get('history_timeouts') or 0),
            'first_event': self.events[0].get('time') if self.events else None,
            'last_event': self.events[-1].get('time') if self.events else None,
            'cast': len(self.cast()), 'maps': len(self.maps_index()),
            'stuck': self.stuck(), 'series': series,
        }


def fort_folders():
    return sorted({p.parent for p in __import__('fortress_paths').glob2(ROOT, '*-progress/history.jsonl')})


def active_folder(forts):
    """The fort the harness is playing now: the one whose progress.json changed last, recently."""
    best, when = None, 0
    for fort in forts:
        m = mtime(fort.dir / 'progress.json')
        if m > when:
            best, when = fort, m
    return best if best and time.time() - when < 1800 else None


# ----------------------------------------------------------------- dashboard

def write_dashboard(forts, active):
    play = read_json(RUNTIME / 'play-status.json', {})
    last_event = max((f.events[-1].get('time', 0) for f in forts if f.events), default=0)
    beat = max(play.get('time') or 0, last_event, (active.info.get('updated') or 0) if active else 0)
    shown, names = [], set()
    for f in sorted(forts, key=lambda f: (f is not active, -len(f.events))):  # One card per fortress name.
        if f.info.get('fort') and (f.info.get('has_saga') or f is active) and f.info['fort'] not in names:
            names.add(f.info['fort'])
            shown.append(f)
    data = {
        'written': time.time(),
        'syncer': read_json(LOCK, {}),
        'harness': {'last_heartbeat': beat or None, 'play_status': play, 'alive': bool(beat) and time.time() - beat < 600,
                    'stop_requested': (RUNTIME / 'stop').exists()},
        'active': active.dir.name if active else None,
        'forts': [{**{k: f.info.get(k) for k in ('fort', 'native', 'world', 'site', 'save', 'fallen', 'date', 'citizens',
                                                  'drink', 'focus', 'focus_reason', 'peak', 'deaths', 'founded',
                                                  'updated', 'paused', 'epitaph')},
                   'folder': f.dir.name, 'stuck': f.info.get('stuck') or [],
                   'food': f.info.get('food'), 'stores_words': stores_words(f.info),
                   'health': {k: (f.info.get('health') or {}).get(k) for k in (
                       'calls', 'avg', 'hour_calls', 'hour_timeouts', 'timeouts', 'models', 'last_call', 'logged',
                       'history_timeouts_hour')},
                   'last_event': f.events[-1] if f.events else None,
                   'recent_problems': [e for e in f.events[-300:] if e.get('error') or e.get('ok') is False][-6:],
                   'recent_decisions': [e for e in f.events[-400:] if str(e.get('event', '')).startswith('ollama_')][-6:]}
                  for f in sorted(shown, key=lambda f: (f is not active, f.info.get('fallen'), -(f.info.get('updated') or 0)))],
        'notifications': read_jsonl(NOTIFY_LOG)[-15:],
        'pages': read_json(RUNTIME / 'pages-published.json', {}),
        'settings': {k: config().get(k) for k in ('notifications', 'desktop_notifications', 'map_snapshots', 'publish_pages')},
        'phone': bool(config().get('ntfy_topic')),
    }
    atomic(ROOT / 'live-dashboard.js', js_call('dfDashboard', data))


def stores_words(info):
    """Drink and food as the fort would speak of them (fortress_inworld), for the dashboard."""
    try:
        from fortress_inworld import scale, DRINK, FOOD
        people = info.get('citizens') or 1
        return {'drink': scale(DRINK, info['drink'], people) if info.get('drink') is not None else '',
                'food': scale(FOOD, info['food'], people) if info.get('food') is not None else ''}
    except Exception:
        return {}


def with_months(page):
    """What every page shares: month names in coloured bubbles (month_bubbles.html) and the
    layout for computer screens (site_desktop.html). Also wraps a blog page's story in a
    reading column with the story filter beside it (fortress_blog_extras.widescreen)."""
    if '</body>' not in page:
        return page
    for name, marker in (('site_desktop.html', 'id="site-desktop"'), ('month_bubbles.html', 'id="month-bubbles"')):
        if marker in page:
            continue
        try:
            snippet = (ROOT / name).read_text(encoding='utf-8')
        except OSError:
            continue
        page = page.replace('</body>', snippet + '</body>', 1)
    try:
        from fortress_blog_extras import widescreen
        page = widescreen(page)
    except Exception as exc:
        print('widescreen skipped: %s' % exc)
    return page


def write_dashboard_page():
    SITE.mkdir(exist_ok=True)
    atomic(DASHBOARD, with_months((ROOT / 'dashboard_template.html').read_text(encoding='utf-8')))


# ----------------------------------------------------------------- notifications

def notify(title, text, settings):
    try:
        with NOTIFY_LOG.open('a', encoding='utf-8') as f:
            f.write(json.dumps({'time': time.time(), 'title': title, 'text': text}) + '\n')
    except OSError:
        pass
    if settings.get('desktop_notifications', True) and os.name == 'nt':
        script = (
            "[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]>$null;"
            "$t=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
            "[Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
            "$x=$t.GetElementsByTagName('text');"
            "$x.Item(0).AppendChild($t.CreateTextNode($env:DF_TITLE))>$null;"
            "$x.Item(1).AppendChild($t.CreateTextNode($env:DF_TEXT))>$null;"
            "$id='{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe';"
            "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show("
            "[Windows.UI.Notifications.ToastNotification]::new($t))")
        try:
            subprocess.Popen(['powershell', '-NoProfile', '-NonInteractive', '-WindowStyle', 'Hidden', '-Command', script],
                             env=dict(os.environ, DF_TITLE=title, DF_TEXT=text),
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
    topic = settings.get('ntfy_topic')
    if topic:  # Phone: install the free ntfy app and subscribe to the same topic.
        try:
            import urllib.request
            request = urllib.request.Request('https://ntfy.sh/' + topic, data=text.encode('utf-8'),
                                             headers={'Title': title.encode('ascii', 'replace').decode()})
            urllib.request.urlopen(request, timeout=10).read()
        except Exception:
            pass


def check_notifications(forts, active):
    settings = config()
    if settings.get('notifications') is False:
        return
    state = read_json(NOTIFY_STATE, None)
    first_run = state is None
    state = state or {}
    changed = first_run
    for fort in forts:
        if not fort.info.get('has_saga'):
            continue
        s = state.setdefault(fort.dir.name, {})
        name = fort.info.get('fort')
        dead = {str(c['id']): c for c in fort.cast() if not c.get('alive', True)}
        known = set(s.get('dead') or [])
        new = [c for i, c in dead.items() if i not in known]
        if new and not first_run and 'dead' in s:
            who = ', '.join('%s (%s)' % (c['name'], ((c.get('death') or {}).get('cause') or 'unknown cause').replace('_', ' ').lower())
                            for c in new[:4])
            notify('%s: %s' % (name, 'a dwarf died' if len(new) == 1 else '%d dwarves died' % len(new)), who, settings)
        if 'dead' not in s or set(dead) != known:
            s['dead'] = sorted(dead)
            changed = True
        if fort.info.get('fallen') and not s.get('fallen'):
            if not first_run and s.get('seen'):
                notify('%s has fallen' % name, fort.info.get('epitaph') or 'The fortress is lost.', settings)
            s['fallen'] = True
            changed = True
        if fort is active:
            current = {w['key']: w for w in fort.info.get('stuck') or []}
            told = set(s.get('warned') or [])
            for k, w in current.items():
                if k not in told and not first_run:
                    notify('%s needs a look' % name, w['text'], settings)
            if set(current) != told:
                s['warned'] = sorted(current)
                changed = True
        if not s.get('seen'):
            s['seen'] = True
            changed = True
    if changed:
        atomic(NOTIFY_STATE, json.dumps(state))


# ----------------------------------------------------------------- GitHub Pages

PATH_PATTERN = re.compile(r'(Users(?:\\\\|\\|/))[^\\/"\s]+', re.I)
PAGE_FILES = (PAGE_NAME, 'history.js', 'status.js', 'calls.js', 'series.js', 'cast.js', 'maps.js', 'book.html')


def export_pages(forts):
    """Make site/ the whole site: the pages fortress_blog built there, scrubbed in place (the Windows user name
    taken out of any file path, fair play), and every fort's pages, maps and pictures copied in, each fort's
    folder afresh. (Until the clean-up's phase 2 this copied everything to autonomy-runtime/pages.)"""
    PAGES_DIR.mkdir(parents=True, exist_ok=True)
    for fort in forts:
        shutil.rmtree(PAGES_DIR / fort.dir.name, ignore_errors=True)
    for old in ROOT.glob('Dwarf Civilization *.html'):  # Pages still written at the top level by a process started before
        new = SITE / old.name                               # phase 2 (the harness, until its next restart): the newer wins.
        if 'capability audit' not in old.name and (not new.exists() or old.stat().st_mtime > new.stat().st_mtime + 1):
            shutil.copyfile(old, new)

    def copy(src, dest):
        if not src.exists():
            return
        dest.parent.mkdir(parents=True, exist_ok=True)  # src may be dest (a page built in site/): scrubbed in place.
        text = PATH_PATTERN.sub(r'\1you', src.read_text(encoding='utf-8', errors='replace'))
        try:  # Fair play on the public site too: no killer named for a death by drained blood.
            from fortress_grave import public
            text = public(text)
        except ImportError:
            pass
        dest.write_text(text, encoding='utf-8')

    blog = SITE / 'Dwarf Civilization Blog.html'
    copy(blog, PAGES_DIR / 'index.html')
    copy(blog, PAGES_DIR / 'Dwarf Civilization Blog.html')
    copy(SITE / 'Dwarf Civilization Charts.html', PAGES_DIR / 'Dwarf Civilization Charts.html')
    if (SITE / 'Dwarf Civilization Goals.html').exists():  # fortress_goalpage
        copy(SITE / 'Dwarf Civilization Goals.html', PAGES_DIR / 'Dwarf Civilization Goals.html')
    copy(SITE / 'Dwarf Civilization Older Forts.html', PAGES_DIR / 'Dwarf Civilization Older Forts.html')
    if (SITE / 'Dwarf Civilization Year in Review.html').exists():  # fortress_site.year_in_review
        copy(SITE / 'Dwarf Civilization Year in Review.html', PAGES_DIR / 'Dwarf Civilization Year in Review.html')
    for name in ('Dwarf Civilization World.html', 'Dwarf Civilization Artifacts.html', 'Dwarf Civilization Wars.html',
                 'Dwarf Civilization Justice.html', 'Dwarf Civilization Battles.html',
                 'Dwarf Civilization Through Time.html'):
        if (SITE / name).exists():  # fortress_legends, fortress_almanac
            copy(SITE / name, PAGES_DIR / name)
    copy(DASHBOARD, PAGES_DIR / 'Dwarf Civilization Live.html')
    copy(ROOT / 'live-dashboard.js', PAGES_DIR / 'live-dashboard.js')
    for fort in forts:
        for name in PAGE_FILES:
            copy(fort.dir / name, PAGES_DIR / fort.dir.name / name)
        for path in (fort.dir / 'maps').glob('*.js'):
            copy(path, PAGES_DIR / fort.dir.name / 'maps' / path.name)
        try:  # The harness's pictures of important moments; only those fair to show (fair_picture).
            from fortress_blog_extras import drained_names, fair_picture
            drained = drained_names(fort.dir)
            for row in read_jsonl(fort.dir / 'pictures.jsonl'):
                path = fort.dir / str(row.get('file') or '')
                if isinstance(row, dict) and row.get('file') and path.is_file() and fair_picture(row, fort.dir, drained):
                    target = PAGES_DIR / fort.dir.name / row['file']
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, target)
            for row in (read_json(fort.dir / 'portraits.json', {}) or {}).values():  # Portraits for the dwarves' pages.
                path = fort.dir / str(row.get('file') or '')
                if row.get('file') and path.is_file():
                    target = PAGES_DIR / fort.dir.name / row['file']
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, target)
        except Exception as exc:
            print('pictures not exported: %s' % exc)
    (PAGES_DIR / '.nojekyll').write_text('', encoding='utf-8')
    return PAGES_DIR


def publish_pages(forts):
    """Commit the exported site to the gh-pages branch, without touching the
    working tree, the index or main, and push it. GitHub serves it once Pages
    is turned on for the gh-pages branch."""
    export_pages(forts)
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='never',
               GIT_INDEX_FILE=str(RUNTIME / 'pages-index'))
    git = ['git', '--git-dir', str(ROOT / '.git'), '--work-tree', str(PAGES_DIR)]

    def run(*args, check=True):
        result = subprocess.run([*git, *args], cwd=str(PAGES_DIR), env=env, capture_output=True, text=True,
                                timeout=180, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if check and result.returncode:
            raise RuntimeError((result.stdout + result.stderr).strip()[-400:])
        return result.stdout.strip()

    run('read-tree', '--empty')
    run('add', '-A', '-f', '.')
    tree = run('write-tree')
    parent = run('rev-parse', '-q', '--verify', 'refs/heads/gh-pages', check=False)
    if parent and run('rev-parse', parent + '^{tree}', check=False) == tree:
        return {'time': time.time(), 'ok': True, 'output': 'nothing new to publish'}
    args = ['commit-tree', tree, '-m', 'Publish the Dwarf Civilization blog']
    if parent:
        args += ['-p', parent]
    commit = run(*args)
    run('update-ref', 'refs/heads/gh-pages', commit)
    # The site can live in its own public repo (free Pages) while the code repo stays private.
    target = config().get('publish_pages_repo') or 'origin'
    branch = config().get('publish_pages_branch') or 'gh-pages'
    run('push', target, '+refs/heads/gh-pages:refs/heads/' + branch)
    return {'time': time.time(), 'ok': True, 'output': 'published', 'commit': commit}


def build_running():
    """True while a site build runs (owner, 2026-12-22 21:19: "The charts for the currently running fort look broken,
    everything is missing!?"): a build writes the bare charts page first and adds the 3D views and the almanac a minute
    later, and a publish that fell in between put the bare page online. A build holds autonomy-runtime/blog-build.lock
    (the top-level fortress_blog.py), whoever started it; the syncer's own build is also watched directly."""
    job = globals().get('_BLOG', {}).get('job')
    if job is not None and job.poll() is None:
        return True
    if os.name != 'nt':
        return False
    import msvcrt
    try:
        f = open(RUNTIME / 'blog-build.lock', 'a+')
    except OSError:
        return False
    try:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        f.close()
        return True
    try:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    except OSError:
        pass
    f.close()
    return False


def maybe_publish(forts, stamps):
    settings = config()
    if not settings.get('publish_pages'):
        return
    if time.time() - stamps.get('pages', 0) < float(settings.get('publish_pages_minutes', 60)) * 60:
        return
    if build_running():  # Never publish half a site: wait for the build to finish (it is tried again next pass).
        return
    stamps['pages'] = time.time()
    try:
        result = publish_pages(forts)
    except Exception as exc:
        result = {'time': time.time(), 'ok': False, 'output': str(exc)[-400:]}
    atomic(RUNTIME / 'pages-published.json', json.dumps(result))


# ----------------------------------------------------------------- driving it

def refresh(directories=None):
    """Called by the blog: one full pass, so the pages exist even without the syncer."""
    forts = [Fort(d) for d in (directories or fort_folders()) if (Path(d) / 'history.jsonl').exists()]
    alive = syncer_alive()
    for fort in forts:
        try:
            if alive:  # The syncer owns the data files while it runs; only refresh the page itself.
                fort.info = fort.identity()
            else:
                fort.sync_history()
                fort.sync_calls()
                fort.write_status()
                fort.write_extras()
            fort.write_page()
        except Exception as exc:
            print('live pages: %s: %s' % (fort.dir.name, exc))
    if not alive:
        write_dashboard(forts, active_folder(forts))
    write_dashboard_page()
    return forts


_HOLD = None  # This process's hold on SYNC_HOLD while it is the syncer.
SYNC_HOLD = RUNTIME / 'live-sync.hold'


def _take_hold():
    """Take the one syncer's place (0.100.20): an OS file lock, released when the process ends,
    however it ends. Returns the open file, or None when another syncer holds it.
    (The heartbeat alone was not enough: one long pass left it 376 s old, every blog render
    started another syncer, and 16 of them took seven cores from the game.)"""
    if os.name != 'nt':
        return True
    import msvcrt
    RUNTIME.mkdir(exist_ok=True)
    f = open(SYNC_HOLD, 'a+')
    try:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        return f
    except OSError:
        f.close()
        return None


def syncer_alive():
    if _HOLD is not None:
        return True
    hold = _take_hold()
    if hold is None:
        return True  # Another syncer holds the place, busy or not.
    if hold is not True:
        import msvcrt
        try:
            hold.seek(0)
            msvcrt.locking(hold.fileno(), msvcrt.LK_UNLCK, 1)
        finally:
            hold.close()
    return time.time() - read_json(LOCK, {}).get('beat', 0) < 15


# The heavy game readings' times survive a restart (owner, 2026-12-21 17:24 brought it to light: a restart at 17:37
# took the world, depths, whole-fort map, bonds, masks and almanac all at once, each holding up the game while it ran, so
# the overseer's own commands timed out). Only when each was last taken is kept, in autonomy-runtime/live-stamps.json.
KEPT_STAMP = re.compile(r'^(?:\w+_at|survey_\w+|map_season|map_try)$')
STAMPS_FILE = RUNTIME / 'live-stamps.json'
_SAVED = {'last': None}


def load_stamps():
    saved = read_json(STAMPS_FILE, {})
    if not isinstance(saved, dict):
        return {}
    return {k: (tuple(v) if k == 'map_season' and isinstance(v, list) else v) for k, v in saved.items()
            if KEPT_STAMP.match(k) and not k.endswith('_error')}


def save_stamps(stamps):
    keep = {k: v for k, v in stamps.items() if KEPT_STAMP.match(k) and not k.endswith('_error')}
    if keep != _SAVED['last']:
        try:
            atomic(STAMPS_FILE, json.dumps(keep))
            _SAVED['last'] = dict(keep)
        except OSError:
            pass


_BLOG = {'job': None, 'started': 0.0}


def maybe_build_blog(stamps, now):
    """The chronicler builds the website (owner, 2026-12-21 12:59: the overseer no longer does, 0.100.317): every
    ten minutes (config "blog_minutes") the whole blog is rebuilt in a fresh process of its own, so the syncer goes
    on syncing meanwhile and changed page code is used at once; when a build ends the site is published soon after."""
    job = _BLOG['job']
    if job is not None:
        if job.poll() is None:
            if now - _BLOG['started'] > 900:  # Stuck: stop it; the next turn starts afresh.
                job.kill()
            return
        _BLOG['job'] = None
        stamps['blog_built'], stamps['blog_rc'] = now, job.returncode
        stamps['pages'] = 0  # Publish the new pages at the next chance.
    if now - _BLOG['started'] < float(config().get('blog_minutes', 10)) * 60:
        return
    _BLOG['started'] = now
    try:
        log = open(RUNTIME / 'blog-build.log', 'w', encoding='utf-8')
        _BLOG['job'] = subprocess.Popen([sys.executable, str(ROOT / 'fortress_blog.py')], cwd=str(ROOT), stdout=log,
                                        stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        log.close()
    except Exception as exc:
        stamps['blog_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]


def ensure_syncer():
    """Start the background syncer if none is running (Windows only, no window)."""
    if os.name != 'nt' or syncer_alive():
        return False
    exe = Path(sys.executable)
    quiet = exe.with_name('pythonw.exe')
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) | getattr(subprocess, 'DETACHED_PROCESS', 0)
    subprocess.Popen([str(quiet if quiet.exists() else exe), str(ROOT / 'harness' / 'fortress_live.py'), '--watch'],
                     cwd=str(ROOT), creationflags=flags, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def watch(interval=2.0, idle_exit=6 * 3600):
    """Keep everything current. Exits after six quiet hours."""
    global _HOLD
    _HOLD = _take_hold()
    if _HOLD is None:
        return  # Another syncer holds the place (0.100.20).
    RUNTIME.mkdir(exist_ok=True)
    forts, stamps, last_change = {}, dict(load_stamps(), started=time.time()), time.time()
    write_dashboard_page()
    code = [ROOT / 'harness' / 'fortress_live.py', ROOT / 'fortress_live.py', ROOT / 'live_template.html', ROOT / 'dashboard_template.html']
    versions = [mtime(p) for p in code]
    while time.time() - last_change < idle_exit:
        now = time.time()
        if [mtime(p) for p in code] != versions:  # Updated code: hand over to a fresh syncer.
            atomic(LOCK, json.dumps({'beat': 0}))
            if _HOLD not in (None, True):
                _HOLD.close()  # Give up the place first, so the fresh syncer can take it.
            _HOLD = None
            time.sleep(1)
            ensure_syncer()
            return
        atomic(LOCK, json.dumps({'pid': os.getpid(), 'beat': now, 'started': stamps['started'],
                                 'map_error': stamps.get('map_error')}))
        present = fort_folders()
        for directory in present:
            forts.setdefault(directory, Fort(directory))
        for directory in [d for d in forts if d not in present]:  # A fort folder deleted or moved: forget it, never
            del forts[directory]                                    # write into it again (old test folders came back).
        listed = list(forts.values())
        active = active_folder(listed)
        for fort in listed:
            try:
                new = fort.sync_history()
                fort.sync_calls()
                progress = mtime(fort.dir / 'progress.json')
                saga = mtime(fort.dir / 'saga.json')
                first = 'page' not in fort.stamps
                if first or fort is active or new or now - fort.stamps.get('status', 0) > 60:
                    fort.write_status(now)  # The stuck detector and event ages move with the clock.
                    fort.stamps['status'] = now
                if new or progress != fort.stamps.get('progress'):
                    last_change = now
                if progress != fort.stamps.get('progress'):
                    fort.stamps['progress'] = progress
                    if not first:
                        fort.record_series(fort.info)
                if first or saga != fort.stamps.get('saga') or (fort is active and now - fort.stamps.get('extras', 0) > 60):
                    fort.stamps['saga'], fort.stamps['extras'] = saga, now
                    fort.write_extras()
                if first:
                    fort.write_page()
                    fort.stamps['page'] = now
            except Exception as exc:
                print('live pages: %s: %s' % (fort.dir.name, exc))
        if active and not active.info.get('fallen') and os.name == 'nt' and config().get('map_snapshots', True):
            season = (active.dir.name, active.info.get('year'), int(active.info.get('tick') or 0) // SEASON_TICKS)
            if season != stamps.get('map_season') and now - stamps.get('map_try', 0) > 300:
                stamps['map_try'] = now
                try:
                    active.snapshot(active.info)
                    stamps['map_season'], stamps['map_error'] = season, None
                    active.write_extras()
                except Exception as exc:  # Try again in five minutes; the game may be busy.
                    stamps['map_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]
        if active and not active.info.get('fallen') and os.name == 'nt':
            try:
                active.scene_requests(active.info)
            except Exception as exc:
                print('scene requests: %s' % exc)
        if active and not active.info.get('fallen') and os.name == 'nt' and now - stamps.get('places_at', 0) > 300:
            stamps['places_at'] = now
            for job in ('observe_places', 'portraits', 'portraits', 'portraits'):
                try:  # The writers' view of the hold, and a portrait for one dwarf's page.
                    getattr(active, job)(active.info)
                    stamps[job + '_error'] = None
                except Exception as exc:
                    stamps[job + '_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]
        if active and not active.info.get('fallen') and os.name == 'nt':
            try:  # Footsteps, battles, needs, rooms, stores and more for the charts page (fortress_almanac).
                import fortress_almanac
                fortress_almanac.tick(active, stamps, now)
            except Exception as exc:
                stamps['almanac_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]
        if active and not active.info.get('fallen') and os.name == 'nt' and now - stamps.get('numbers_at', 0) > 1800:
            stamps['numbers_at'] = now
            try:  # Wealth, deaths and crimes for the charts page (fortress_numbers).
                import fortress_numbers
                fortress_numbers.collect(active, active.info)
                stamps['numbers_error'] = None
            except Exception as exc:
                stamps['numbers_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]
        if active and not active.info.get('fallen') and os.name == 'nt' and now - stamps.get('depth_at', 0) > 10800:
            stamps['depth_at'] = now
            try:  # What lies under the hold, level by level (fortress_depths names the depths from it).
                found = active.observe_script(active.info, 'depth_observe.lua', 'DEPTH_RESULT:', timeout=150)
                if found.get('status') == 'observed':
                    found['taken'] = time.time()
                    atomic(active.dir / 'depth.json', json.dumps(found))
                stamps['depth_error'] = None
            except Exception as exc:
                stamps['depth_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]
        if active and not active.info.get('fallen') and os.name == 'nt' and now - stamps.get('world_at', 0) > 10800:
            stamps['world_at'] = now
            try:  # The hold in its world (fortress_legends: world, peoples, artifacts, wars, dwarf pages).
                import fortress_legends
                fortress_legends.store(active.dir, active.observe_script(active.info, 'world_observe.lua', 'WORLD_RESULT:', timeout=150))
                stamps['world_error'] = None
            except Exception as exc:
                stamps['world_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]
            try:  # The whole fort, floor by floor, for the charts page's 3D view (fortress_stack).
                import fortress_stack
                fortress_stack.refresh(active)
                stamps['stack_error'] = None
            except Exception as exc:
                stamps['stack_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]
            try:  # Who is bound to whom, the dead included, for the charts page (fortress_bonds).
                import fortress_bonds
                fortress_bonds.refresh(active)
                stamps['bonds_error'] = None
            except Exception as exc:
                stamps['bonds_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]
        if active and not active.info.get('fallen') and os.name == 'nt' and now - stamps.get('people_at', 0) > 1800:
            stamps['people_at'] = now
            try:  # Who goes by a name not their own (fortress_grave.masked uses it everywhere).
                masks = active.observe_script(active.info, 'identity_observe.lua', 'IDENTITY_RESULT:')
                if masks.get('masked') == []:
                    masks['masked'] = []
                masks['taken'] = time.time()
                atomic(active.dir / 'identities.json', json.dumps(masks, ensure_ascii=False, indent=1))
                justice = active.observe_script(active.info, 'justice_observe.lua', 'JUSTICE_RESULT:')
                import fortress_masks  # Only what the dwarves know; a mask falls only when they find out.
                saga = read_json(active.dir / 'saga.json', {}) or {}
                fresh = fortress_masks.update(active.dir, masks, justice, (saga.get('beats') or [])[-400:])
                if fresh:
                    print('revelation: %s' % ', '.join(fresh))
            except Exception as exc:
                stamps['identity_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]
            try:  # Friends and grudges for the dwarves' pages.
                found = active.observe_script(active.info, 'people_observe.lua', 'PEOPLE_RESULT:')
                if found.get('people') == []:
                    found['people'] = {}
                found['taken'] = time.time()
                atomic(active.dir / 'people.json', json.dumps(found, ensure_ascii=False, indent=1))
                stamps['people_error'] = None
            except Exception as exc:
                stamps['people_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]
        if active and not active.info.get('fallen') and os.name == 'nt' and now - stamps.get('land_at', 0) > 1800:
            stamps['land_at'] = now
            try:
                active.observe_land(active.info)
                stamps['land_error'] = None
            except Exception as exc:  # The game may be busy; try again in half an hour.
                stamps['land_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]
                print('land: %s' % stamps['land_error'])
        if active and not active.info.get('fallen') and os.name == 'nt' and now - stamps.get('beasts_at', 0) > 300:
            stamps['beasts_at'] = now
            try:
                active.observe_beasts(active.info)
                stamps['beasts_error'] = None
            except Exception as exc:  # The game may be busy; try again in five minutes.
                stamps['beasts_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]
                print('beasts: %s' % stamps['beasts_error'])
        try:
            check_notifications(listed, active)
        except Exception as exc:
            print('notifications: %s' % exc)
        try:
            write_dashboard(listed, active)
        except Exception as exc:
            print('dashboard: %s' % exc)
        maybe_build_blog(stamps, now)  # The chronicler builds the website (owner, 2026-12-21).
        maybe_publish(listed, stamps)
        save_stamps(stamps)
        time.sleep(interval)


if __name__ == '__main__':
    if '--watch' in sys.argv:
        watch()
    elif '--publish' in sys.argv:
        print(publish_pages(refresh()))
    elif '--export' in sys.argv:  # Open Blog.cmd: the whole site in site/, to open locally.
        print(export_pages(refresh()))
    else:
        for fort in refresh():
            print(fort.dir / PAGE_NAME)
