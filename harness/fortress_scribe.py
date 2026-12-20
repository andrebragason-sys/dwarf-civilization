"""Stories written by Claude instead of the local model, through a queue of files.

The overseer never waits for a story. A request is a file in
<state>/story-queue/pending/<id>.json holding the brief and the facts. Claude's
scheduled writing session reads the waiting requests and writes each story to
story-queue/done/<id>.md (see STORYTELLER.md). On its next cycle the overseer
commits the text exactly where the local model's stories went: the diary, the
dispatches, the season chapters and the year's chronicle.

Nothing waits silently: a request nobody answered within `wait_minutes` is
written by the local model instead, and a request that fails every way is
closed with an event that says so. Turn it on with "story_writer": "claude"
in config.json ("story_fallback_minutes" sets the wait, 45 by default).
"""
import json
import re
import time

from fortress_loop import atomic_write

YEAR = 403200
DIARY_KINDS = ('entry', 'dispatch')
RANK = {'season': 1, 'year': 2}  # Everything else is written (and committed) first.
WORDS = {'dispatch': 200, 'tidings': 330, 'entry': 220, 'voice': 260, 'epitaph': 45, 'season': 500, 'year': 1000}
SAFE = re.compile(r'[^A-Za-z0-9_-]')
MAX_REJECTS = 2
MAX_LOCAL_FAILURES = 2


def words(text):
    return len(re.findall(r'\S+', text))


def trim(text, limit):
    """Cut an over-long story at the last sentence that fits."""
    kept, count = [], 0
    for sentence in re.split(r'(?<=[.!?])\s+', text):
        count += words(sentence)
        if count > limit and kept:
            break
        kept.append(sentence)
    return ' '.join(kept)


class Scribe:
    def __init__(self, directory, wait_minutes=45):
        self.directory = directory
        self.root = directory / 'story-queue'
        self.pending, self.done, self.archive = (self.root / name for name in ('pending', 'done', 'archive'))
        for folder in (self.pending, self.done, self.archive):
            folder.mkdir(parents=True, exist_ok=True)
        self.wait = max(5.0, float(wait_minutes or 45)) * 60

    def path(self, job_id):
        return self.pending / (job_id + '.json')

    def has(self, job_id):
        return self.path(job_id).exists()

    def request(self, job_id, kind, facts, job=None, about=None):
        """Queue one story. False when it is already waiting or already written."""
        job_id = SAFE.sub('-', str(job_id))
        if self.has(job_id) or (self.archive / (job_id + '.json')).exists():
            return False
        try:  # Fewer, better stories (owner, 2026-12-15): routine pages are not asked for (fortress_chronicler).
            from fortress_chronicler import worth_queueing
            if not worth_queueing(kind, job_id, job, self.root):
                return False
        except Exception:
            pass
        from fortress_readable import readable
        from fortress_storyteller import KINDS
        from fortress_inworld import in_world as in_world_facts  # Stores and the plan's judgement in the fort's own words.
        atomic_write(self.path(job_id), {
            'id': job_id, 'kind': kind, 'about': about, 'requested_at': time.time(),
            'word_limit': WORDS[kind], 'write_to': 'story-queue/done/%s.md' % job_id,
            'brief': KINDS['chronicle' if kind == 'year' else kind], 'facts': in_world_facts(readable(facts), self.pending.parent.parent), 'rejected': [], 'local_failures': 0, 'job': job})
        return True

    def waiting(self):
        rows = []
        for path in self.pending.glob('*.json'):
            try:
                rows.append(json.loads(path.read_text(encoding='utf-8')))
            except (OSError, ValueError):
                continue
        return sorted(rows, key=lambda r: (RANK.get(r.get('kind'), 0), r.get('requested_at', 0)))

    def text(self, job_id):
        """A finished story, once its file has settled."""
        path = self.done / (job_id + '.md')
        try:
            if not path.exists() or 0 <= time.time() - path.stat().st_mtime < 2:
                return None
            return path.read_text(encoding='utf-8-sig').strip() or None
        except OSError:
            return None

    @staticmethod
    def problems(record, text):
        found = []
        limit = record.get('word_limit') or WORDS.get(record.get('kind'), 500)
        if words(text) > limit * 1.15:
            found.append('it has %d words; the limit is %d' % (words(text), limit))
        if record.get('kind') in ('season', 'year', 'tidings') and len(text.strip().splitlines()) < 2:
            found.append('put a short title alone on the first line, then the story')
        return found

    def fact_problems(self, record, text):
        """The fact check (fortress_desk), unless the writer confirmed it at put."""
        if (self.done / (record['id'] + '.checked.json')).exists():
            return []
        try:
            from fortress_desk import check
            return check(record, text, self.directory)
        except Exception:
            return []

    def reject(self, record, problems):
        """Send a story back with what is wrong; the writer sees it on the next round."""
        record.setdefault('rejected', []).append({'at': time.time(), 'problems': list(problems)})
        atomic_write(self.path(record['id']), record)
        done = self.done / (record['id'] + '.md')
        if done.exists():
            done.replace(self.archive / ('%s.rejected-%d.md' % (record['id'], len(record['rejected']))))

    def local_failure(self, record):
        record['local_failures'] = record.get('local_failures', 0) + 1
        if self.has(record['id']):
            atomic_write(self.path(record['id']), record)
        return record['local_failures']

    def finish(self, record, text, writer):
        closed = {**record, 'text': text, 'written_by': writer, 'finished_at': time.time()}
        atomic_write(self.archive / (record['id'] + '.json'), closed)
        for path in (self.path(record['id']), self.done / (record['id'] + '.md'), self.done / (record['id'] + '.checked.json')):
            try:
                path.unlink()
            except OSError:
                pass

    def overdue(self, record):
        return (time.time() - record.get('requested_at', 0) >= self.wait
                or len(record.get('rejected') or []) > MAX_REJECTS)

    def status(self):
        rows = self.waiting()
        oldest = min([r.get('requested_at', time.time()) for r in rows] or [time.time()])
        return {'waiting': len(rows), 'oldest_minutes': int((time.time() - oldest) // 60),
                'kinds': sorted({r.get('kind') for r in rows}), 'fallback_after_minutes': int(self.wait // 60)}


def diary_id(job):
    return '%s-%d-%06d' % (job['kind'], job['year'], job['tick'])


def request_diary(controller, job):
    """Queue a diary entry or dispatch. The diary's place is moved forward now, so
    the next entry is due at the game's pace and not at the writer's."""
    scribe, data = controller.scribe, controller.saga.data
    if not scribe.request(diary_id(job), job['kind'], job['payload'], job, about=job['payload'].get('date')):
        return None
    if job['cursor'] is not None:
        data['diary_cursor'] = max(data['diary_cursor'], job['cursor'])
    data['last_entry_at'] = job['year'] * YEAR + job['tick']
    controller.saga.save()
    controller.a['plan_changed'] = False
    controller.loop.event('story_requested', story=diary_id(job), story_kind=job['kind'])
    return None


def chapter_job(controller, snapshot, key):
    """The evidence for one season chapter or one year's chronicle: what
    Chronicle.prepare_pending builds, for any waiting chapter and with more of
    the diary, since the writer has room for it."""
    from fortress_chronicle import PROMPT_SAMPLES, SEASON, SEASONS, chapter, compact, select_events, spread
    chronicle = controller.chronicle
    kind, year, season = chapter(key)
    name = ('year-%d' % year) if kind == 'year' else 'season-%s' % key
    evidence = chronicle.data['years'][str(year)]
    samples, events = evidence['samples'], evidence['events']
    low, high = (season * SEASON, (season + 1) * SEASON) if kind == 'season' else (0, YEAR)
    if kind == 'season':
        samples = [x for x in samples if low <= (x.get('tick') or 0) < high]
        events = [e for e in events if low <= (e.get('tick') or e.get('time') or 0) < high] or events[-20:]
    picked = spread(samples, PROMPT_SAMPLES)
    payload = {'year': year, 'fortress': chronicle.data['fortress'],
               'coverage': {'first_tick': evidence['first_tick'], 'last_tick': evidence['last_tick'],
                            'samples_recorded': len(samples), 'samples_omitted': evidence['omitted_samples'],
                            'warning': 'Periodic observations, not a complete event history. Only selected samples/events are supplied.'},
               'samples': [compact(x, i in (0, len(picked) - 1)) for i, x in enumerate(picked)],
               'events': select_events(events)}
    if kind == 'season':
        payload['season'] = SEASONS[season]
    if controller.tell_story:
        pages = [e for e in controller.diary.entries(year) if low <= (e.get('tick') or 0) < high]
        diary = [e for e in pages if e.get('kind') != 'voice']  # The overseer's own entries.
        voices = [e for e in pages if e.get('kind') == 'voice']
        payload.update(controller.saga.year_material(year, season))
        payload.update(
            overseer_diary=[e['date'] + ': ' + e['text'] for e in spread(diary, 40 if kind == 'year' else 14)],
            pages_from_the_dwarves=['%s, by %s: %s' % (e['date'], e.get('author'), e['text']) for e in voices[-6:]],
            earlier_fortresses_in_this_world=controller.history.predecessors(snapshot),
            lessons_learned_this_year=[l['text'] for l in controller.lessons.data['lessons'] if l['year'] == year][:6])
        # Diary pages for this stretch that are still in the queue: the writer
        # writes those first and may draw on them.
        payload['diary_still_being_written'] = [
            r['id'] for r in controller.scribe.waiting() if r.get('kind') in DIARY_KINDS + ('voice',)
            and (r.get('job') or {}).get('year') == year and low <= ((r.get('job') or {}).get('tick') or 0) < high]
        if kind == 'year':
            chapters = {}
            for index in range(3):
                path = chronicle.directory / ('season-%d-%d.txt' % (year, index))
                if path.exists():
                    chapters[SEASONS[index]] = path.read_text(encoding='utf-8').strip()
            payload['season_chapters_already_told'] = chapters
        try:
            from fortress_lore import story_extras
            payload.update(story_extras(controller, snapshot, kind, year, season))
        except Exception as exc:
            controller.loop.event('story_extras_failed', error=str(exc))
    return {'year': year, 'key': key, 'kind': kind, 'path': str(chronicle.directory / (name + '.txt')),
            'payload': json.loads(json.dumps(payload, default=str))}


def request_chapters(controller, snapshot):
    """Queue every season chapter and year chronicle that is due."""
    from fortress_chronicle import SEASONS, chapter
    chronicle, scribe = controller.chronicle, controller.scribe
    for key in list(chronicle.data['pending']):
        kind, year, season = chapter(key)
        name = ('year-%d' % year) if kind == 'year' else 'season-%s' % key
        if (chronicle.directory / (name + '.txt')).exists() or str(year) not in chronicle.data['years']:
            chronicle.data['pending'].remove(key)
            atomic_write(chronicle.path, chronicle.data)
            continue
        if scribe.has(name):
            continue
        about = 'year %d' % year if kind == 'year' else '%s of year %d' % (SEASONS[season], year)
        if scribe.request(name, kind, (job := chapter_job(controller, snapshot, key))['payload'], job, about=about):
            controller.loop.event('story_requested', story=name, story_kind=kind)
    return None


def commit(controller, record, text, writer):
    """Put a finished story where the local model's stories go."""
    from fortress_readable import plain
    kind, job = record['kind'], record.get('job') or {}
    text = plain(text)  # Any code name that slipped through.
    if kind in DIARY_KINDS:
        data = controller.saga.data
        cursor, last = data.get('diary_cursor', 0), data.get('last_entry_at')
        entry = controller.diary.commit(controller.saga, job, text)
        # The request already moved these forward; a late story must not move them back.
        data['diary_cursor'] = max(cursor, data.get('diary_cursor', 0))
        data['last_entry_at'] = max(x for x in (last, data.get('last_entry_at')) if x is not None)
        controller.saga.save()
        controller.loop.event('diary_entry', entry_kind=entry['kind'], date=entry['date'], writer=writer)
        if kind == 'dispatch':
            print('\n----- DISPATCH, %s -----\n%s\n' % (entry['date'], entry['text']), flush=True)
        return 'Diary updated (%s, written by %s).' % (entry['date'], writer)
    if kind in ('season', 'year'):
        chronicle = controller.chronicle
        path = chronicle.commit(job, text)
        if job.get('key') in chronicle.data['pending']:
            chronicle.data['pending'].remove(job['key'])
            atomic_write(chronicle.path, chronicle.data)
        controller.loop.event('annual_chronicle_written' if kind == 'year' else 'season_chapter_written',
                              path=str(path), writer=writer)
        if kind == 'year' and getattr(controller, 'deliver_chronicle', False):
            from fortress_autonomy import deliver
            deliver(path)
        return '%s saved (written by %s): %s' % ('Annual chronicle' if kind == 'year' else 'Season chapter', writer, path)
    if kind == 'tidings':  # Grave tidings: the diary and the dispatches, with a title of their own.
        from fortress_grave import commit as commit_tidings
        entry = commit_tidings(controller, record, text)
        controller.loop.event('grave_tidings', grave=entry.get('grave'), title=entry.get('title'),
                              date=entry.get('date'), writer=writer)
        print('\n----- GRAVE TIDINGS, %s: %s -----\n%s\n' % (entry['date'], entry['title'], entry['text']), flush=True)
        return 'Grave tidings written (%s, by %s): %s' % (entry['date'], writer, entry['title'])
    from fortress_lore import commit_story
    return commit_story(controller, record, text, writer)


def local_work(controller, record):
    """The local model's way of writing the same story: the fallback."""
    kind, job = record['kind'], record.get('job') or {}
    if kind in DIARY_KINDS:
        client, model = controller.steward.client(timeout=600), controller.steward.model
        from fortress_story import Diary
        return lambda: Diary.compose(client, model, job)
    if kind in ('season', 'year'):
        client, model = controller.steward.client(timeout=1200), controller.writer_model or controller.steward.model
        from fortress_chronicle import Chronicle
        return lambda: Chronicle.compose(client, model, job)
    from fortress_lore import compose_locally
    return compose_locally(controller, record)


def start_fallback(controller, record):
    scribe = controller.scribe

    def done(text):
        if not scribe.has(record['id']):
            return None  # Claude's story arrived while the local model was writing.
        try:  # The local model's story cannot be sent back: cut what the facts do not hold (fortress_desk).
            from fortress_desk import mend
            text = mend(record, text, controller.loop.directory) or text
        except Exception as exc:
            controller.loop.event('fact_check_failed', story=record['id'], error=str(exc)[:200])
        message = commit(controller, record, text, 'the local model')
        scribe.finish(record, text, 'ollama')
        return message

    def failed():
        if scribe.local_failure(record) >= MAX_LOCAL_FAILURES and scribe.has(record['id']):
            scribe.finish(record, '', 'nobody')
            controller.loop.event('story_abandoned', story=record['id'],
                                  reason='neither Claude nor the local model produced a usable story')

    controller.loop.event('story_fallback', story=record['id'],
                          waited_minutes=int((time.time() - record.get('requested_at', 0)) // 60))
    return controller.write('Fallback story ' + record['id'], local_work(controller, record), done, failed)


# Shadow drafts (0.100.271; steering plan Part 2, phase 1, owner 2026-12-19): in idle turns the local model writes its
# own draft of a story Claude has been asked for. The draft is never committed or published; it is kept in
# <fort>/shadow/<id>.txt and judged by the same checks as Claude's (form and facts), each result a line of
# <fort>/shadow.jsonl. The pass rate over the last hundred is the measure for letting the local model write a kind.
SHADOW = True
SHADOW_KINDS = ('entry', 'dispatch', 'epitaph', 'voice')


def shadow_stats(directory, last=100):
    """Of the last `last` shadow drafts: how many, how many passed every check, by kind."""
    import json
    path = directory / 'shadow.jsonl'
    if not path.exists():
        return {'drafts': 0, 'passed': 0, 'kinds': {}}
    rows = []
    for line in path.read_text(encoding='utf-8').splitlines()[-last:]:
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass
    # 0.100.281: one row per draft, the first (until 0.100.280 a failed event wrote a second 'the local model failed'
    # row after the real one).
    first = {}
    for r in rows:
        first.setdefault(r.get('id'), r)
    rows = list(first.values())
    kinds = {}
    for r in rows:
        k = kinds.setdefault(r.get('kind'), {'drafts': 0, 'passed': 0})
        k['drafts'] += 1
        k['passed'] += 1 if not r.get('problems') else 0
    return {'drafts': len(rows), 'passed': sum(1 for r in rows if not r.get('problems')), 'kinds': kinds}


def start_shadow(controller, record):
    import json
    scribe = controller.scribe
    directory = controller.loop.directory

    def done(text):
        text = (text or '').strip()
        problems = (scribe.problems(record, text) + scribe.fact_problems(record, text)) if text else ['no text']
        folder = directory / 'shadow'
        folder.mkdir(exist_ok=True)
        (folder / (record['id'] + '.txt')).write_text(text, encoding='utf-8')
        with open(directory / 'shadow.jsonl', 'a', encoding='utf-8') as handle:
            handle.write(json.dumps({'id': record['id'], 'kind': record['kind'], 'time': time.time(),
                                     'words': len(text.split()), 'problems': problems[:6]}, ensure_ascii=False) + '\n')
        controller.loop.event('shadow_draft', story=record['id'], story_kind=record['kind'], passed=not problems)
        return None

    def failed():
        with open(directory / 'shadow.jsonl', 'a', encoding='utf-8') as handle:
            handle.write(json.dumps({'id': record['id'], 'kind': record['kind'], 'time': time.time(), 'words': 0,
                                     'problems': ['the local model failed']}) + '\n')

    return controller.write('Shadow draft ' + record['id'], local_work(controller, record), done, failed)


def step(controller, snapshot):
    """Commit the stories that have arrived; hand an overdue one to the local model."""
    scribe = getattr(controller, 'scribe', None)
    if scribe is None:
        return None
    messages = []
    for record in scribe.waiting():
        text = scribe.text(record['id'])
        if not text:
            continue
        problems = scribe.problems(record, text) + scribe.fact_problems(record, text)
        if problems and len(record.get('rejected') or []) < MAX_REJECTS:
            scribe.reject(record, problems)
            controller.loop.event('story_sent_back', story=record['id'], problems=problems)
            continue
        if problems:
            text = trim(text, record.get('word_limit') or 500)
            try:  # Sent back too often: keep what the facts hold, cut the rest (fortress_desk).
                from fortress_desk import mend
                text = mend(record, text, controller.loop.directory) or text
            except Exception:
                pass
        try:
            message = commit(controller, record, text, 'Claude')
        except Exception as exc:
            scribe.reject(record, ['it could not be saved: ' + str(exc)[:200]])
            controller.loop.event('story_commit_failed', story=record['id'], error=str(exc))
            continue
        scribe.finish(record, text, 'claude')
        if message:
            messages.append(message)
    if not getattr(controller, '_writing', None):
        for record in scribe.waiting():
            if scribe.overdue(record) and not scribe.text(record['id']):
                result = start_fallback(controller, record)
                if result:
                    messages.append(result)
                break  # One at a time: the local model is slow.
    # A controller can turn the shadow drafts off (chronicle-only mode with Claude alone writing has no local model).
    if SHADOW and getattr(controller, 'shadow', True) and getattr(controller, 'background_writing', False) \
            and not getattr(controller, '_writing', None):
        shadowed = controller.a.setdefault('shadowed', [])
        for record in scribe.waiting():
            if record['kind'] in SHADOW_KINDS and record['id'] not in shadowed:
                shadowed.append(record['id'])
                del shadowed[:-300]
                start_shadow(controller, record)
                break
    controller.a['stories'] = scribe.status()
    return ' '.join(messages) or None
