"""The chronicler's desk, part two (owner, 2026-12-15):

  1. open threads: loose ends (someone missing, a strange mood, a sentence not yet done, a beast
     still about) given to the writer only when there is news of them, never again without it;
  2. the holds before us: every earlier fort, in the order they were played, and how each ended;
  3. the last days of a dying hold, and a last page for a fallen one, written by a traveller who
     came upon it and read its tomes;
  5. fewer, better stories, all by Claude: low-value requests are not queued, the backlog of forts
     no longer played is trimmed, and a story written for a fort no longer played is committed here
     (the harness only commits for the fort it plays, so those stories used to wait for ever);
  7. an automatic repetition review, weekly, at no cost (`review`).

Claude-side parts run at `story_queue.py show/put/list` time; the queue gate (`worth_queueing`) is
called by fortress_scribe.Scribe.request in the harness.
"""
import json
import os
import re
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
YEAR, SEASON, MONTH, DAY = 403200, 100800, 33600, 1200
LOW_VOICES = ('at-the-season-s-reckoning', 'a-masterwork', 'a-new-post')


def story_rules():
    """How many stories (setup_wizard, chronicle-settings.json): the diary's spacing and the routine pages."""
    try:
        import fortress_settings
        rules = fortress_settings.stories()
        return rules['entry_ticks'], rules['low_voices']
    except Exception:
        return SEASON, False
KEEP_WHEN_FALLEN = ('epitaph', 'dispatch', 'tidings', 'year')


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def read_jsonl(path):
    out = []
    try:
        with Path(path).open(encoding='utf-8') as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def stamp(year, tick):
    return int(year or 0) * YEAR + int(tick or 0)


def game_date(year, tick):
    months = ('Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena', 'Limestone', 'Sandstone', 'Timber',
              'Moonstone', 'Opal', 'Obsidian')
    if year is None:
        return None
    tick = int(tick or 0)
    return '%d %s, year %s' % (tick % MONTH // DAY + 1, months[min(11, tick // MONTH)], year)


def current_fort():
    try:
        return (ROOT / 'autonomy-runtime' / 'current-fort.txt').read_text(encoding='utf-8').strip()
    except OSError:
        return None


# ---------------------------------------------------------------- 2. the holds before us

def forts():
    """Every fort in world-history.json that has a folder, in the order they were played."""
    out = []
    for key, f in ((read_json(ROOT / 'world-history.json', {}) or {}).get('fortresses') or {}).items():
        name = f.get('name') or {}
        english = name.get('english') if isinstance(name, dict) else str(name)
        folder = ROOT / 'forts' / ('%s-progress' % str(english or '').lower().replace(' ', '-'))
        first = None
        if folder.is_dir():
            try:
                with (folder / 'history.jsonl').open(encoding='utf-8') as h:
                    first = json.loads(h.readline()).get('time')
            except (OSError, ValueError):
                first = None
        out.append({'key': key, 'name': english, 'native': name.get('native') if isinstance(name, dict) else None,
                    'folder': folder.name if folder.is_dir() else None, 'first_played': first or 0,
                    'first_year': f.get('first_year'), 'last_year': f.get('last_year'), 'peak_citizens': f.get('peak_citizens'),
                    'deaths': f.get('deaths'), 'fallen': bool(f.get('fallen')), 'epitaph': f.get('epitaph')})
    return sorted(out, key=lambda f: (f['first_played'] or 9e18, f['first_year'] or 0))


def ending(fort):
    """How a fort ended, in a line: its epitaph's first sentence, or 'abandoned'."""
    if not fort.get('fallen'):
        return 'the overseer left it; its record ends there' if fort.get('folder') != current_fort() else None
    first = re.split(r'(?<=[.!?])\s', (fort.get('epitaph') or '').strip())[0]
    return first or 'fell'


def earlier_holds(directory):
    """The forts played before this one, oldest first: what the dwarves of this hold know of them."""
    name = Path(directory).name
    order = forts()
    index = next((i for i, f in enumerate(order) if f['folder'] == name), len(order))
    rows = []
    for f in order[:index]:
        rows.append({'hold': f['name'], 'years': '%s to %s' % (f['first_year'], f['last_year']) if f['first_year'] != f['last_year']
                     else 'year %s' % f['first_year'], 'most_dwarves_at_once': f['peak_citizens'], 'dead': f['deaths'],
                     'how_it_ended': ending(f)})
    return rows


# ---------------------------------------------------------------- 1. open threads

def threads_now(directory):
    """{id: {'what', 'opened', 'state', 'news', 'changed'}} from the fort's own records."""
    directory = Path(directory)
    saga = read_json(directory / 'saga.json', {}) or {}
    beats = saga.get('beats') or []
    cast = saga.get('cast') or {}
    out = {}

    def name(uid):
        c = cast.get(str(uid)) or {}
        return '%s the %s' % (c.get('name'), str(c.get('profession') or '').lower()) if c.get('name') else 'a dwarf'
    for b in beats:
        when, who = stamp(b.get('year'), b.get('tick')), (b.get('who') or [None])[0]
        date = game_date(b.get('year'), b.get('tick'))
        if b.get('kind') == 'missing' and who is not None:
            out['missing-%s' % who] = {'what': '%s went missing on %s' % (name(who), date), 'opened': when, 'state': 'open',
                                       'news': None, 'changed': when}
        elif b.get('kind') == 'mood' and who is not None:
            out['mood-%s' % who] = {'what': b.get('text') + ' (%s)' % date, 'opened': when, 'state': 'open', 'news': None,
                                    'changed': when}
        elif b.get('kind') in ('returned', 'death', 'artifact') and who is not None:
            for key in ('missing-%s' % who, 'mood-%s' % who):
                t = out.get(key)
                if t and t['state'] == 'open' and when >= t['opened']:
                    t.update(state='closed', news='%s (%s)' % (b.get('text'), date), changed=when)
    try:
        import fortress_register
        for key, c in ((read_json(directory / 'sentences.json', {}) or {}).get('cases') or {}).items():
            o = c.get('outcome') or {}
            first = (c.get('hearings') or [{}])[0]
            t = {'what': 'the Moot sentenced %s' % c.get('name'), 'opened': stamp(first.get('year'), first.get('tick')),
                 'changed': stamp(o.get('year'), o.get('tick'))}
            if o.get('state') in ('pending', 'banishing'):
                t.update(state='open', news=o.get('words'))
            elif o.get('state') in ('banished', 'executed', 'gone', 'dead'):
                t.update(state='closed', news='%s (%s)' % (o.get('words'), o.get('date')))
            else:
                continue  # Watched and judged again each season: routine, not a thread.
            out['sentence-%s' % key] = t
    except Exception:
        pass
    for key, beast in ((read_json(directory / 'beasts.json', {}) or {}).get('known') or {}).items():
        seen = beast.get('first_seen') or {}
        heard = beast.get('last_heard') or seen
        t = {'what': '%s, seen %s' % (beast.get('readable') or beast.get('name'), game_date(seen.get('year'), seen.get('tick')) or ''),
             'opened': stamp(seen.get('year'), seen.get('tick')), 'changed': stamp(heard.get('year'), heard.get('tick'))}
        status = str(beast.get('status') or '')
        if re.search(r'dead|slain|killed', status, re.I):
            t.update(state='closed', news='%s is dead' % (beast.get('name') or 'it'))
        elif beast.get('on_map'):
            t.update(state='open', news=None, changed=t['opened'])  # Each new sighting is no news.
        else:
            continue
        out['beast-%s' % key] = t
    return out


def threads_with_news(directory, record_id='', mark=True):
    """The threads with news since the writer last heard of them (opened, or moved, or closed).
    A thread with no news is not given again: no loose end is brought up without progress. The same
    story asked for again (show, then the fact check at put) gets the same threads."""
    directory = Path(directory)
    path = directory / 'threads.json'
    data = read_json(path, {}) or {}
    told, given = data.setdefault('told', {}), data.setdefault('given', {})
    if record_id and record_id in given:
        return given[record_id]
    now = threads_now(directory)
    fresh = []
    for key, t in sorted(now.items(), key=lambda kv: kv[1]['changed']):
        if told.get(key) == [t['state'], t['changed']]:
            continue
        row = {'thread': t['what'], 'now': 'resolved' if t['state'] == 'closed' else 'still open'}
        if t.get('news'):
            row['news'] = t['news']
        fresh.append((key, t, row))
    fresh = fresh[-5:]
    rows = [row for _, _, row in fresh]
    if mark and fresh:
        for key, t, _ in fresh:
            told[key] = [t['state'], t['changed']]
        if record_id:
            given[record_id] = rows
            for old in list(given)[:-40]:
                given.pop(old)
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        temp.replace(path)
    return rows


# ---------------------------------------------------------------- 3. the last days and the last page

def last_days(directory):
    """When the hold is down to its last few: who is left and what is running out."""
    directory = Path(directory)
    rows = [r for r in read_jsonl(directory / 'series.jsonl') if r.get('citizens') is not None]
    if not rows:
        return None
    last = rows[-1]
    peak = max(r['citizens'] for r in rows)
    if last['citizens'] > 3 or peak < 5:
        return None
    return {'dwarves_left': last['citizens'], 'most_there_ever_were': peak, 'drink': last.get('drink'), 'food': last.get('food'),
            'how_to_write': 'These may be the hold\'s last days. Write them as such, plainly, from the facts: who is left, '
                            'what is running out. Do not foretell the end; it has not happened.'}


LAST_BRIEF = ('The last page. The hold has fallen. A traveller came upon the empty hold, found its tomes (the diary '
              'and the chronicles) and wrote this last page in them. Write it in the traveller\'s voice, first person, '
              'unnamed: what the tomes tell of the hold, from its founding to its end, and what the traveller sees of '
              'what they read. Every fact must come from the facts given (the tomes); the traveller invents nothing, '
              'names no one not in them, and does not say who they are or that they ever visited before. First line: a '
              'short title alone.')


def tome(directory):
    directory = Path(directory)
    diary = [d for d in read_jsonl(directory / 'diary.jsonl') if d.get('text')]
    saga = read_json(directory / 'saga.json', {}) or {}
    cast = saga.get('cast') or {}
    beats = saga.get('beats') or []
    causes = Counter(str((c.get('death') or {}).get('cause') or 'unknown').replace('_', ' ').lower()
                     for c in cast.values() if c.get('death'))
    leaders = [l.get('label') or l.get('name') for l in (read_json(directory / 'overseers.json', {}) or {}).get('leaders') or []]

    def first_sentence(t):
        return re.split(r'(?<=[.!?])\s', t.strip())[0][:300]
    return {
        'the_hold': saga.get('fort_name'),
        'founded': next((game_date(b.get('year'), b.get('tick')) for b in beats if b.get('kind') == 'founding'), None),
        'the_founding_words': first_sentence(diary[0]['text']) if diary else None,
        'its_leaders_in_turn': leaders[:8],
        'how_many_lived_there_in_all': len(cast),
        'how_they_died': dict(causes.most_common(6)),
        'births': sum(1 for b in beats if b.get('kind') == 'birth'),
        'marriages': sum(1 for b in beats if b.get('kind') == 'marriage') // 2,
        'works_of_legend': [b.get('text') for b in beats if b.get('kind') == 'artifact'][:5],
        'the_last_pages_of_the_diary': [{'date': d.get('date'), 'by': d.get('author'), 'opening': first_sentence(d['text'])}
                                        for d in diary[-4:]],
    }


def queue_last_pages():
    """A last page for each fallen fort that has none (once), in that fort's queue."""
    made = []
    current = current_fort()
    for f in forts():
        if not f['fallen'] or not f['folder'] or f['folder'] == current:
            continue
        directory = __import__('fortress_paths').fort_dir(f['folder'], ROOT)
        queue = directory / 'story-queue'
        job_id = 'lastpage'
        if any((queue / sub / ('%s%s' % (job_id, ext))).exists() for sub, ext in (('pending', '.json'), ('archive', '.json'))):
            continue
        if not (directory / 'diary.jsonl').exists():
            continue
        facts = tome(directory)
        facts['how_it_ended'] = ending(f)
        facts['the_overseer'] = {'name': 'A traveller who found the hold empty'}
        facts['the_holds_before_it'] = earlier_holds(directory)
        diary = read_jsonl(directory / 'diary.jsonl')
        last = diary[-1] if diary else {}
        job = {'kind': 'tidings', 'grave': 'last page', 'heading': 'The last page', 'year': last.get('year'),
               'tick': last.get('tick'), 'date': last.get('date')}
        (queue / 'pending').mkdir(parents=True, exist_ok=True)
        record = {'id': job_id, 'kind': 'tidings', 'about': 'The last page of %s' % f['name'], 'requested_at': time.time(),
                  'word_limit': 330, 'write_to': 'story-queue/done/%s.md' % job_id, 'brief': LAST_BRIEF, 'facts': facts,
                  'rejected': [], 'local_failures': 0, 'job': job}
        path = queue / 'pending' / (job_id + '.json')
        path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding='utf-8')
        made.append(f['name'])
    return made


# ---------------------------------------------------------------- 5. fewer stories, all by Claude

def worth_queueing(kind, job_id, job=None, queue=None):
    """The gate on new requests (harness, fortress_scribe.Scribe.request): the season's-reckoning,
    masterwork and new-post pages are not asked for; a diary entry at most once a season (dispatches
    carry the news in between)."""
    job_id = str(job_id)
    spacing, low_voices = story_rules()
    if kind == 'voice' and not low_voices and any(k in job_id for k in LOW_VOICES):
        return False
    if kind == 'entry' and queue is not None and job:
        here = stamp(job.get('year'), job.get('tick'))
        for folder in ('pending', 'archive'):
            for path in Path(queue, folder).glob('entry-*.json'):
                m = re.match(r'entry-(\d+)-(\d+)\.json$', path.name)
                if m and 0 <= here - stamp(m.group(1), m.group(2)) < spacing:
                    return False
    return True


def trim(queue_root=ROOT, dry=False):
    """Forts no longer played: their low-value waiting stories are set aside (archived as skipped,
    never written); the ones that matter (epitaphs, dispatches, tidings, mourning pages, the year's
    chronicle) stay. Returns {fort: count}."""
    current = current_fort()
    done = {}
    for queue in sorted(__import__('fortress_paths').glob2(Path(queue_root), '*-progress/story-queue')):
        playing = queue.parent.name == current
        kept_entries = sorted(stamp(*re.match(r'entry-(\d+)-(\d+)', p.name).groups()) for p in (queue / 'archive').glob('entry-*.json')
                              if re.match(r'entry-\d+-\d+\.json$', p.name))
        for path in sorted((queue / 'pending').glob('*.json'), key=lambda p: p.name):
            record = read_json(path, {}) or {}
            kind, rid = record.get('kind'), str(record.get('id') or path.stem)
            if playing:  # The fort being played: the same rules as the gate, for what already waits.
                spacing, low_voices = story_rules()
                keep = low_voices or not (kind == 'voice' and any(k in rid for k in LOW_VOICES))
                m = re.match(r'entry-(\d+)-(\d+)$', rid)
                if keep and m:
                    here = stamp(m.group(1), m.group(2))
                    keep = not any(0 <= here - t < spacing for t in kept_entries)
                    if keep:
                        kept_entries.append(here)
            else:
                keep = kind in KEEP_WHEN_FALLEN or (kind == 'voice' and 'mourning' in rid) or rid == 'lastpage'
            if keep or (queue / 'done' / (rid + '.md')).exists():
                continue
            done[queue.parent.name] = done.get(queue.parent.name, 0) + 1
            if dry:
                continue
            (queue / 'archive').mkdir(exist_ok=True)
            (queue / 'archive' / (rid + '.json')).write_text(json.dumps(
                dict(record, text='', written_by='skipped', finished_at=time.time(),
                     skipped='the fort is no longer played; a routine story (owner, 2026-12-15: fewer, better stories)'),
                ensure_ascii=False), encoding='utf-8')
            os.replace(path, queue / 'archive' / (rid + '.pending-skipped.json'))
    return done


class _Loop:
    def __init__(self, directory):
        self.directory = directory

    def event(self, name, **data):
        with (self.directory / 'history.jsonl').open('a', encoding='utf-8') as f:
            f.write(json.dumps(dict({'time': time.time(), 'event': name}, **data), ensure_ascii=False) + '\n')


class Offline:
    """Enough of the harness's controller to commit a story for a fort that is not being played."""
    def __init__(self, directory):
        from fortress_chronicle import Chronicle
        from fortress_story import Diary, Saga
        self.saga, self.diary, self.chronicle = Saga(directory), Diary(directory), Chronicle(directory)
        self.loop = _Loop(directory)


def commit_offline(queue_root=ROOT):
    """Commit the written stories of forts no longer played (the harness commits only the fort it
    plays). Each is committed once: its files are moved into the archive."""
    from fortress_scribe import commit
    current = current_fort()
    done = []
    for queue in sorted(__import__('fortress_paths').glob2(Path(queue_root), '*-progress/story-queue')):
        if queue.parent.name == current:
            continue
        written = sorted((queue / 'done').glob('*.md'))
        if not written:
            continue
        controller = None
        for path in written:
            rid = path.stem
            if (queue / 'archive' / (rid + '.json')).exists():
                continue
            record = read_json(queue / 'pending' / (rid + '.json'))
            if not record:
                continue
            text = path.read_text(encoding='utf-8-sig').strip()
            if not text:
                continue
            controller = controller or Offline(queue.parent)
            (queue / 'archive').mkdir(exist_ok=True)  # An old fort's queue may never have had one (Aquagorges).
            job = record.get('job') if isinstance(record.get('job'), dict) else None
            if job and job.get('path'):  # Chapters queued with a path relative to the old layout (Windows): this fort's own.
                old = str(job['path']).replace('\\', '/')
                if not Path(old).is_absolute():
                    job['path'] = str(queue.parent / Path(old).parent.name / Path(old).name) if Path(old).parent.name == 'chronicles' \
                        else str(queue.parent / Path(old).name)
            try:
                import contextlib
                import io
                with contextlib.redirect_stdout(io.StringIO()):  # The harness prints each dispatch; not here.
                    commit(controller, record, text, 'Claude')
            except Exception as exc:
                print('could not commit %s/%s: %s' % (queue.parent.name, rid, str(exc)[:160]))
                continue
            (queue / 'archive' / (rid + '.json')).write_text(json.dumps(
                dict(record, text=text, written_by='claude', finished_at=time.time(), committed='offline'), ensure_ascii=False),
                encoding='utf-8')
            os.replace(queue / 'pending' / (rid + '.json'), queue / 'archive' / (rid + '.pending-done.json'))
            os.replace(path, queue / 'archive' / (rid + '.md'))
            checked = queue / 'done' / (rid + '.checked.json')
            if checked.exists():
                os.replace(checked, queue / 'archive' / (rid + '.checked.json'))
            done.append('%s/%s' % (queue.parent.name, rid))
    return done


def order_key(queue, record):
    """Write order: the fort being played first; within a fort, grave and last things first."""
    rank = {'lastpage': 0}.get(record.get('id'), None)
    if rank is None:
        rank = {'tidings': 1, 'epitaph': 2, 'dispatch': 3, 'voice': 4, 'entry': 5, 'season': 6, 'year': 7}.get(record.get('kind'), 5)
    return (queue.parent.name != current_fort(), rank, record.get('requested_at', 0))


# ---------------------------------------------------------------- 7. the repetition review

def review(directory, count=60, force=False):
    """Weekly, at no cost: phrases, openings and words the last stories lean on, in
    <fort>/repetition.json; the writer's phrases_to_avoid reads it."""
    directory = Path(directory)
    path = directory / 'repetition.json'
    old = read_json(path, {}) or {}
    if not force and time.time() - (old.get('at') or 0) < 7 * 86400:
        return old
    rows = [d for d in read_jsonl(directory / 'diary.jsonl') if d.get('text')][-count:]
    if len(rows) < 8:
        return old
    grams, openings, words = Counter(), Counter(), Counter()
    names = set()
    for c in ((read_json(directory / 'saga.json', {}) or {}).get('cast') or {}).values():
        names.update(w.lower() for w in str(c.get('name') or '').split())
    for r in rows:
        text = r['text'].lower()
        tokens = re.findall(r"[a-z']+", text)
        seen = set()
        for n in (4, 5, 6):
            for i in range(len(tokens) - n + 1):
                g = ' '.join(tokens[i:i + n])
                if g not in seen and not (set(tokens[i:i + n]) & names):
                    seen.add(g)
                    grams[g] += 1
        for sentence in re.split(r'(?<=[.!?])\s+', r['text']):
            opening = ' '.join(re.findall(r"[a-z']+", sentence.lower())[:3])
            if opening and not (set(opening.split()) & names):
                openings[opening] += 1
        words.update(set(t for t in tokens if len(t) > 6 and t not in names))
    limit = max(3, len(rows) // 12)
    phrases = [g for g, n in grams.most_common(200) if n >= limit]
    phrases = [g for g in phrases if not any(g != o and g in o for o in phrases)][:20]
    out = {'at': time.time(), 'stories_read': len(rows),
           'phrases': phrases,
           'openings': [o for o, n in openings.most_common(12) if n >= limit][:10],
           'favourite_words': [w for w, n in words.most_common(40) if n >= len(rows) // 3][:12]}
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    temp.replace(path)
    return out


# ---------------------------------------------------------------- the writer's facts (fortress_desk.enrich)

def enrich(facts, directory, kind, record_id=''):
    directory = Path(directory)
    facts = dict(facts)
    if record_id == 'lastpage':
        return facts
    fresh = threads_with_news(directory, record_id)
    if fresh:
        facts['loose_ends_with_news'] = fresh
    if kind in ('year', 'season', 'dispatch', 'tidings'):
        holds = earlier_holds(directory)
        if holds:
            facts['the_holds_before_us'] = holds
    dying = last_days(directory)
    if dying and kind in ('entry', 'dispatch', 'tidings', 'voice'):
        facts['the_last_days'] = dying
    rep = review(directory)
    if rep.get('phrases') or rep.get('openings'):
        facts['this_hold_s_worn_phrases'] = {'phrases': rep.get('phrases', [])[:12], 'sentence_openings': rep.get('openings', [])[:8],
                                            'words_leaned_on': rep.get('favourite_words', [])[:8]}
    return facts


if __name__ == '__main__':
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'trim':
        print(trim(dry='--dry' in sys.argv))
    elif cmd == 'commit':
        print(commit_offline())
    elif cmd == 'lastpages':
        print(queue_last_pages())
    elif cmd == 'review':
        print(json.dumps(review(ROOT / (current_fort() or ''), force=True), ensure_ascii=False, indent=1))
    else:
        print(__doc__)
