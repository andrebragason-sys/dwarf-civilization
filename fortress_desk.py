"""The writer's desk: what every storyteller sees before writing, and the fact check after.

Owner, 2026-12-08 22:26: "for the storyteller do number 1, 3, 4, 5" and "make the chronicles of
the year be written by the council of those in leadership positions, as notes taken down during a
meeting, so they can interject their thoughts (keeping to their feelings and character about
events during the year)".

`enrich(record, fort)` adds to a story request, at the moment the writer reads it:
  - repeated events merged ("Snatcher! Protect the children!" three times is one line, noted);
  - `the_hold_as_it_looks`: the real places of the hold as last read (scenes.json, kept by the
    live-page syncer from scene_observe.lua): rooms, furniture, who is there and how they feel;
  - `the_story_so_far`: for the dwarves this story is about, what earlier stories told of them;
  - for the year's chronicle, `the_council`: the dwarves in leadership positions, each with their
    character, feelings and what the year did to them, and the brief for council minutes.

`check(record, text, fort)` is the fact check run before a story is saved (story_queue put, the
harness's scribe): names, numbers, dates, pronouns and buildings that are not in the facts, and
whole phrases copied from earlier stories. `mend(record, text, fort)` cuts the sentences that fail,
for the local model's fallback stories, which cannot be sent back.

Stdlib only, apart from an optional look at saga.json through fortress_story.
"""
import json
import re
import unicodedata
from pathlib import Path

MONTHS = ('Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena', 'Limestone', 'Sandstone', 'Timber',
          'Moonstone', 'Opal', 'Obsidian')
NUMBER_WORDS = {'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
                'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14, 'fifteen': 15, 'sixteen': 16,
                'seventeen': 17, 'eighteen': 18, 'nineteen': 19, 'twenty': 20, 'thirty': 30, 'forty': 40,
                'fifty': 50, 'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90, 'hundred': 100, 'dozen': 12}
# Things a writer is tempted to add to a fortress that may not be there: only allowed when the facts name them.
STRUCTURES = ('battlement', 'rampart', 'parapet', 'moat', 'drawbridge', 'palisade', 'portcullis', 'gatehouse',
              'tower', 'banner', 'flag', 'catapult', 'ballista', 'throne', 'courtyard', 'fountain', 'bell', 'archer',
              'archers', 'crossbowmen', 'cage', 'lever', 'bridge', 'statue', 'garden', 'forge', 'furnace', 'well')
STRUCTURE_PHRASES = (r'\bon the walls?\b', r'\batop the walls?\b', r'\bouter walls?\b', r'\bthe city walls?\b',
                     r'\bfrom the walls?\b', r'\bwall-walk\b')
COMMON = set("""I A An The This That These Those It Its He She His Her Him They Them Their We Our Us You Your
And But Or Nor So Yet For If When While After Before Since Until Then There Here Now Later Once Still Even Only
No Not Nothing None Some Every Each All Both Few Many Most Much More Less One Two Three Four Five Six Seven
Eight Nine Ten Who What Where Why How Which Whose Whatever Whoever Spring Summer Autumn Winter Year Years
Day Days Month Months Overseer Mayor Council Hold Fortress Fort Dwarves Dwarf Children Child Armok Mother
Father Brother Sister Son Daughter Lover Spouse Wife Husband Minutes Present Kept Item Agreed Resolved Noted
Chair Absent Matters Matter Next Note Notes Sir Madam Militia Commander Captain Bookkeeper Manager Broker
Expedition Leader Chief Medical Sheriff Guard Hammerer Baron Baroness Count Countess Duke Duchess King Queen
Forgotten Beast Titan Elves Elf Goblins Goblin Humans Human Kobolds Kobold Night Creature Mountainhome
Phantomstandard Zimeshlorbam Like Yes Perhaps Ah Well Oh Let Lest Though Although Whether Again Also Then
Because Despite During Without Within Into Upon Over Under Above Below Beyond Between Through Across Among
Against Towards Toward Around About Above Behind Beside Besides""".split()) | set(MONTHS)
PRONOUNS = {'he': 'male', 'him': 'male', 'his': 'male', 'himself': 'male',
            'she': 'female', 'her': 'female', 'hers': 'female', 'herself': 'female'}
LEADERS = re.compile(r'expedition leader|mayor|baron|count|duke|monarch|king|queen|manager|bookkeeper|broker|'
                     r'militia commander|militia captain|captain of the guard|sheriff|chief medical|hammerer|'
                     r'outpost liaison|high priest', re.I)
SEASON_WORDS = ('spring', 'summer', 'autumn', 'winter')


def fold(text):
    """Lower case without accents, for matching names the way a reader would."""
    text = unicodedata.normalize('NFKD', str(text or ''))
    return ''.join(ch for ch in text if not unicodedata.combining(ch)).lower()


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return default


def read_jsonl(path):
    rows = []
    try:
        for line in Path(path).read_text(encoding='utf-8').splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    return rows


def sentences(text):
    return [s for s in re.split(r'(?<=[.!?])["”’)]*\s+', text.strip()) if s.strip()]


# ---------- what the writer sees ----------

DATE_PREFIX = re.compile(r'^\s*(\d+\s+(?:%s)(?:,\s*year\s+\d+)?\s*:\s*)(?=.*[a-zA-Z].{8})' % '|'.join(MONTHS))


def merge_repeats(values):
    """The same line said again and again becomes one line that says how often."""
    if not isinstance(values, list) or not values or not all(isinstance(v, str) for v in values):
        return values
    order, seen = [], {}
    for v in values:
        m = DATE_PREFIX.match(v)
        body = v[m.end():] if m else v
        key = fold(body).strip()
        if key in seen:
            seen[key]['dates'].append(m.group(1).strip(' :,-') if m else None)
        else:
            seen[key] = {'line': v, 'body': body, 'dates': [m.group(1).strip(' :,-') if m else None]}
            order.append(key)
    out = []
    for key in order:
        row = seen[key]
        n = len(row['dates'])
        if n == 1:
            out.append(row['line'])
            continue
        dates = [d for d in row['dates'] if d]
        when = (' (%d times, %s to %s)' % (n, dates[0], dates[-1]) if len(dates) >= 2 else ' (%d times)' % n)
        out.append(row['body'].rstrip() + when)
    return out


def merged(facts):
    if isinstance(facts, dict):
        return {k: merged(v) for k, v in facts.items()}
    if isinstance(facts, list):
        facts = merge_repeats(facts)
        return [merged(v) for v in facts]
    return facts


def scene_words(reading):
    """A scene reading in a writer's words: what is there and who, nothing more."""
    if not reading:
        return None
    parts = []
    things = reading.get('buildings') or {}
    if things:
        parts.append('furnished with ' + ', '.join('%d %s' % (n, k.lower()) for k, n in sorted(things.items(), key=lambda kv: -kv[1])[:8]))
    shops = reading.get('workshops') or {}
    if shops:
        parts.append('workshops: ' + ', '.join('%d %s' % (n, k.lower()) for k, n in shops.items()))
    liquids = reading.get('liquids') or {}
    if liquids.get('water'):
        parts.append('water')
    if liquids.get('magma'):
        parts.append('magma')
    plants = reading.get('plants') or {}
    if plants.get('tree'):
        parts.append('trees')
    dwarves = reading.get('dwarves') or []
    if dwarves:
        who = []
        for d in dwarves[:6]:
            f = d.get('feeling') or {}
            feel = str(f.get('emotion') or '').lower()
            about = None
            if f.get('about') and f.get('about') != 'None':
                try:
                    from fortress_scene import thought_words
                    about = thought_words(f.get('about'))
                except Exception:
                    about = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', str(f.get('about'))).lower()
            feel = '' if feel in ('', 'anything') else ', ' + feel + (' at ' + about if about else '')
            who.append('%s (%s%s)' % (str(d.get('name') or '').split(',')[0], d.get('band') or 'calm', feel))
        parts.append('%d dwarves there when last seen: %s%s' % (len(dwarves), '; '.join(who), ' and others' if len(dwarves) > 6 else ''))
    others = reading.get('others') or {}
    if others:
        parts.append('also there: ' + ', '.join('%d %s' % (n, k) for k, n in others.items()))
    return ('outdoors; ' if reading.get('outside') else '') + '; '.join(parts) if parts else None


def hold_as_it_looks(fort):
    scenes = read_json(Path(fort) / 'scenes.json', {}) or {}
    out = {}
    for place, row in (scenes.get('places') or {}).items():
        words = scene_words(row.get('reading'))
        if words:
            out[row.get('label') or place] = words + ' (as seen %s)' % row.get('date', 'lately')
    if out:
        out['note'] = ('How these places really look, for detail. Use them to set a scene truly; do not move anyone '
                       'into a place the story does not put them, and the dwarves listed were there only when it was read.')
    return out


def names_in(facts):
    """Every 'name' given in the facts, with the sex when the facts give it."""
    found = {}

    def walk(v):
        if isinstance(v, dict):
            name = v.get('name')
            if isinstance(name, str) and name:
                found.setdefault(name, v.get('sex'))
                if v.get('sex'):
                    found[name] = v.get('sex')
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(facts)
    return found


def short_name(name):
    """'Tobul Zanosid Musöd the mayor' -> 'Tobul Zanosid Musöd'; 'Meng "X", Child' -> 'Meng'."""
    name = str(name or '').split(',')[0].split(' "')[0]
    name = re.split(r'\s+the\s+', name)[0]
    return name.strip()


def story_so_far(record, fort, limit=6):
    """What earlier stories told of the dwarves this story is about: a thread to pick up."""
    facts = record.get('facts') or {}
    text = fold(json.dumps(facts, ensure_ascii=False))
    saga = read_json(Path(fort) / 'saga.json', {}) or {}
    cast = [c for c in (saga.get('cast') or {}).values() if c.get('name')]
    counted = []
    for c in cast:
        n = fold(c['name'])
        k = text.count(n)
        if k:
            counted.append((k, c))
    counted.sort(key=lambda kc: -kc[0])
    diary = read_jsonl(Path(fort) / 'diary.jsonl')
    out = []
    for _, c in counted[:limit]:
        full = c['name']
        first = full.split(' ')[0]
        told = []
        for d in diary:
            body = d.get('text') or ''
            if full in body or (len(first) > 3 and re.search(r'\b%s\b' % re.escape(first), body) and
                                fold(full.split(' ')[-1]) in fold(body)):
                line = next((s for s in sentences(body) if first in s), '')
                told.append({'date': d.get('date'), 'kind': d.get('kind'), 'title': d.get('title'), 'line': line[:260]})
        if told:
            out.append({'who': full, 'alive': c.get('alive', True), 'told_before': told[-3:],
                        'times_told': len(told)})
    if out:
        out.append({'note': 'Earlier stories about these dwarves. Pick up a thread where this story touches it; '
                            'never repeat an earlier line, and never let it contradict the facts of this story.'})
    return out


def council(fort, year):
    """The dwarves in leadership positions, as the year ends, for the council's minutes."""
    try:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from fortress_story import Saga
        saga = Saga(Path(fort))
    except Exception:
        return []
    rows = []
    cast = saga.data.get('cast') or {}
    beats = saga.data.get('beats') or []
    for key, person in cast.items():
        if not person.get('alive') or not LEADERS.search(str(person.get('profession') or '')):
            continue
        profile = saga.profile(key) or {}
        mine = [b for b in beats if b.get('year') == year and person.get('id') in (b.get('who') or [])]
        losses = [k for k in profile.get('kin') or [] if '(died' in k and ('year %s)' % year) in k]
        try:  # A dwarf going by another name: no age (a hidden curse may fake a birthday).
            from fortress_grave import masked
            hide = masked(person.get('name') or '') != (person.get('name') or '')
        except Exception:
            hide = False
        rows.append({'masked': hide, 'name': profile.get('name') or person.get('name'), 'position': person.get('profession'),
                     'age': profile.get('age'), 'sex': profile.get('sex'), 'traits': profile.get('traits'),
                     'best_skills': profile.get('best_skills'), 'kin': profile.get('kin'),
                     'recent_feelings': [f for f in profile.get('recent_feelings') or [] if not f.startswith('anything')][-5:],
                     'their_year': [b.get('text') for b in mine[-6:]], 'kin_lost_this_year': losses})
    order = ['expedition leader', 'mayor', 'baron', 'count', 'duke', 'manager', 'bookkeeper', 'broker', 'militia commander',
             'captain', 'sheriff', 'chief medical', 'hammerer']
    rank = lambda r: next((i for i, o in enumerate(order) if o in str(r['position']).lower()), 99)
    return sorted(rows, key=rank)[:9]


COUNCIL_BRIEF = '''THE YEAR'S CHRONICLE IS THE COUNCIL'S MINUTES (owner, 2026-12-08). Write it as the notes taken
down at the council of the hold's leaders, met at the turning of the year to go over the year just past.
`the_council` lists who sits on it: the dwarves in leadership positions, with their character, feelings,
kin lost and what the year did to each. Open with a title line, then a heading line in plain words
(the council of the hold, the date the year turned, who is present, who keeps the notes: the bookkeeper
if there is one, else the manager, else the chair). Then the matters of the year, in order, each set
down plainly from the facts as the minute-taker would; after each, the members interject, each in their
own temper: a greedy broker on the stores, a fearful mayor on the beast in the caverns, a commander who
lost a lover this year on the fallen. Give an interjection only to a member listed, and let it be
opinion, worry, grief, pride or a wish, never a new fact. Write them as minutes: "The commander said
that ...", or a short line in quotes with the speaker named. Grave moments get the most room and the
quietest voices. Close with what the council resolved or hoped for the year ahead, only as the facts
allow (a plan, a charter, a prophecy), in the future tense. Third person throughout, plain text.'''


def enrich(record, fort):
    """The request as the writer should see it."""
    record = dict(record)
    fort = Path(fort)
    facts = merged(record.get('facts') or {})
    try:
        looks = hold_as_it_looks(fort)
        if looks:
            facts['the_hold_as_it_looks'] = looks
    except Exception as exc:
        facts['the_hold_as_it_looks_error'] = str(exc)[:200]
    try:
        threads = story_so_far(record, fort)
        if threads:
            facts['the_story_so_far'] = threads
    except Exception as exc:
        facts['the_story_so_far_error'] = str(exc)[:200]
    if record.get('kind') == 'year':
        year = facts.get('year') or (record.get('job') or {}).get('year')
        members = council(fort, year)
        if members:
            facts['the_council'] = members
            record['brief'] = (record.get('brief') or '') + '\n\n' + COUNCIL_BRIEF
    try:  # Found out: how to name them now (fortress_masks).
        import fortress_masks
        text = json.dumps(facts, ensure_ascii=False)
        found = [r for r in fortress_masks.revealed(fort).values() if r.get('shown') in text or r.get('own') in text]
        if found:
            facts['the_revealed'] = [{'name_now': r['own'], 'introduce_them_as': fortress_masks.known_as(r),
                                      'what_they_really_are': r.get('role_words'), 'found_out': r.get('date'),
                                      'how': r.get('how')} for r in found]
            facts['the_revealed'].append({'note': 'The hold has found these out. Call them by the name they really '
                                                  'have; the first time, introduce them as given in introduce_them_as.'})
    except Exception:
        pass
    try:  # Everyone by the name the fort sees, never a hidden one (fortress_grave.masked).
        from fortress_grave import scrub, masked

        def hide(v):  # One who goes by another name has no age or kin the fort could know.
            if isinstance(v, dict):
                if isinstance(v.get('name'), str) and masked(v['name']) != v['name']:
                    for k in ('age', 'kin', 'born', 'birth'):
                        v.pop(k, None)
                for x in v.values():
                    hide(x)
            elif isinstance(v, list):
                for x in v:
                    hide(x)
        hide(facts)
        facts = scrub(facts)
        for member in facts.get('the_council') or []:
            if member.get('masked'):
                member.pop('age', None)
                member.pop('masked', None)
    except Exception:
        pass
    record['facts'] = facts
    record['fact_check'] = ('Before it is saved the story is checked against these facts: names, numbers, dates, '
                            '"he"/"she" for each dwarf, buildings, and phrases copied from earlier stories. '
                            'Anything not in the facts is sent back.')
    return record


# ---------- the fact check ----------

def known_numbers(facts):
    nums = set()

    def walk(v):
        if isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            nums.add(len(v))
            for x in v:
                walk(x)
        elif isinstance(v, bool):
            pass
        elif isinstance(v, (int, float)):
            nums.add(int(v))
        elif isinstance(v, str):
            for m in re.findall(r'\b\d+\b', v):
                nums.add(int(m))
            for _, n in numbers_in(v):
                nums.add(n)
    walk(facts)
    return nums


UNITS = dict(NUMBER_WORDS, one=1, a=None, an=None)
NUMBER_RUN = re.compile(r"\b(?:\d+|(?:%s)(?:(?:[\s-]+(?:and[\s-]+)?)(?:%s))*)\b" % (
    '|'.join(sorted(NUMBER_WORDS, key=len, reverse=True)),
    '|'.join(sorted(list(NUMBER_WORDS) + ['one'], key=len, reverse=True))), re.I)


def number_value(phrase):
    if phrase.isdigit():
        return int(phrase)
    total, current = 0, 0
    for w in re.findall(r'[a-z]+', phrase.lower()):
        if w == 'and':
            continue
        v = NUMBER_WORDS.get(w, 1 if w == 'one' else None)
        if v is None:
            continue
        if w == 'hundred':
            current = max(1, current) * 100
        elif w == 'dozen':
            current = max(1, current) * 12
        else:
            current += v
    return total + current


def numbers_in(text):
    """[(phrase, value)] for every number written in the text, words or digits."""
    out = []
    for m in NUMBER_RUN.finditer(text):
        phrase = m.group(0)
        before = text[max(0, m.start() - 6):m.start()].lower()
        if re.search(r'\byear\s*$', before):
            continue  # "year 263" is a date, checked with the dates.
        if re.match(r'\s*(?:%s)\b' % '|'.join(MONTHS), text[m.end():m.end() + 12]):
            continue  # "6 Limestone" likewise.
        out.append((phrase, number_value(phrase)))
    return out


def cast_sexes(fort):
    saga = read_json(Path(fort) / 'saga.json', {}) or {}
    return {c.get('name'): c.get('sex') for c in (saga.get('cast') or {}).values() if c.get('name')}


def earlier_texts(fort, kind=None, count=15):
    rows = []
    for path in (Path(fort) / 'story-queue' / 'archive').glob('*.json'):
        r = read_json(path, {}) or {}
        if r.get('text'):
            rows.append((r.get('finished_at') or 0, r['text']))
    return [t for _, t in sorted(rows)[-count:]]


def shingles(text, n=6):
    words = re.findall(r"[\w'’-]+", fold(text))
    return {' '.join(words[i:i + n]) for i in range(len(words) - n + 1)}


def check(record, text, fort, earlier=None):
    """What in the story is not in the facts: a list of plain problems (empty when it passes)."""
    full = enrich(record, fort)
    facts = full.get('facts') or {}
    known = fold(json.dumps(facts, ensure_ascii=False) + ' ' + str(full.get('brief') or '') + ' ' +
                 str(record.get('about') or ''))
    problems = []
    body = text.strip()
    lines = body.splitlines()
    if record.get('kind') in ('season', 'year', 'tidings') and len(lines) > 1:
        body = '\n'.join(lines[1:])  # The title may be a figure of speech.

    # A name the fort does not know: someone's own name under the one they are shown by.
    try:
        from fortress_grave import masks
        secret = [own for own, _ in masks() if own in body]
    except Exception:
        secret = []
    if secret:
        problems.append('a name the fort does not know is in the story; use the name the facts give for that dwarf.')

    # Names: capitalised words inside a sentence that the facts never mention.
    strange = []
    for s in sentences(body):
        words = re.findall(r"[\wÀ-ÿ'’-]+", s)
        for i, w in enumerate(words):
            if i == 0 or not w[:1].isupper() or w in COMMON or w.rstrip("'’s") in COMMON:
                continue
            stem = re.sub(r"['’]s$", '', w)
            if len(stem) < 3 or fold(stem) in known:
                continue
            if stem not in strange:
                strange.append(stem)
    if strange:
        problems.append('names or proper nouns not in the facts: %s. Use only names the facts give.' % ', '.join(strange[:8]))

    # Numbers ("one hundred and forty", "sixty-three" read whole).
    nums = known_numbers(facts)
    odd = []
    for phrase, n in numbers_in(body):
        if n not in nums and phrase not in odd:
            odd.append(phrase)
    if odd:
        problems.append('numbers the facts do not give: %s. Count from the facts or leave the number out.' % ', '.join(odd[:6]))

    # Dates.
    bad_dates = []
    for m in re.finditer(r'\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(%s)\b' % '|'.join(MONTHS), body):
        if fold('%s %s' % (m.group(1), m.group(2))) not in known:
            bad_dates.append(m.group(0))
    for m in re.finditer(r'\byear\s+(\d{3})\b', body):
        if fold('year %s' % m.group(1)) not in known and fold('"year": %s' % m.group(1)) not in known \
                and m.group(1) not in re.findall(r'\b\d{3}\b', known):
            bad_dates.append(m.group(0))
    if bad_dates:
        problems.append('dates not in the facts: %s.' % ', '.join(dict.fromkeys(bad_dates)))

    # He and she: only as the record gives each dwarf.
    sexes = dict(cast_sexes(fort))
    sexes.update({k: v for k, v in names_in(facts).items() if v})
    people = {}
    for name, sex in sexes.items():
        short = short_name(name)
        if len(short) > 3:
            people[short] = sex
    wrong = []
    ss = sentences(body)
    for i, s in enumerate(ss):
        named = [n for n in people if n in s]  # Full names first; a shared first name is ambiguous.
        if not named:
            named = [n for n in people if len(n.split(' ')[0]) > 3 and re.search(r'\b%s\b' % re.escape(n.split(' ')[0]), s)]
        named = list(dict.fromkeys(named))
        if len(named) != 1:
            continue
        who = named[0]
        sex = people[who]
        # Only a plain "he"/"she" after the name in the same sentence, or opening the next one:
        # a possessive ("his spouse") may belong to someone else.
        at = s.find(who) if who in s else s.find(who.split(' ')[0])
        scope = s[at:]
        if i + 1 < len(ss) and re.match(r'\s*(He|She)\b', ss[i + 1]):
            scope += ' ' + ss[i + 1].split(' ')[0]
        said = {PRONOUNS[p] for p in re.findall(r'\b(he|she|himself|herself)\b', scope.lower())}
        others_in_quote = '"' in scope or '“' in scope
        if not said or others_in_quote:
            continue
        if sex in ('male', 'female') and said == {('female' if sex == 'male' else 'male')}:
            wrong.append('%s is %s' % (who, sex))
        elif sex not in ('male', 'female') and len(said) == 1:
            wrong.append("%s's sex is not given; use the name, not %s" % (who, '"he"' if 'male' in said else '"she"'))
    if wrong:
        problems.append('he/she: %s.' % '; '.join(dict.fromkeys(wrong)))

    # Buildings and fittings the hold may not have.
    added = []
    low = fold(body)
    for word in STRUCTURES:
        if re.search(r'\b%ss?\b' % word, low) and not re.search(r'\b%s' % word, known):
            added.append(word)
    for pattern in STRUCTURE_PHRASES:
        m = re.search(pattern, low)
        if m and not re.search(pattern, known):
            added.append(m.group(0))
    if added:
        problems.append('places or things not in the facts: %s. Describe only what the facts or the_hold_as_it_looks show.'
                        % ', '.join(dict.fromkeys(added)))

    # Word for word from earlier stories.
    old = set()
    for t in (earlier if earlier is not None else earlier_texts(fort)):
        old |= shingles(t, 7)
    fact_bits = shingles(known, 4)
    copied = [s for s in shingles(body, 7) if s in old and not re.search(r'\d', s)
              and not any(' '.join(s.split()[i:i + 4]) in fact_bits for i in range(4))]
    if copied:
        problems.append('repeats earlier stories word for word: "%s". Say it fresh.' % '"; "'.join(sorted(copied)[:2]))
    return problems


def mend(record, text, fort):
    """For the local model's stories, which cannot be sent back: cut each sentence that fails."""
    keep = []
    title, rest = None, text.strip()
    if record.get('kind') in ('season', 'year', 'tidings') and '\n' in rest:
        title, rest = rest.split('\n', 1)
    for para in re.split(r'\n\s*\n', rest):
        good = [s for s in sentences(para) if not check({**record, 'kind': 'entry'}, s, fort, earlier=[])]
        if good:
            keep.append(' '.join(good))
    body = '\n\n'.join(keep)
    return (title + '\n\n' + body) if title else body
