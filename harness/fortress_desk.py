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
    try:
        import fortress_depths
        table, gate = fortress_depths.load(fort)
    except Exception:
        table, gate = None, None
    for place, row in (scenes.get('places') or {}).items():
        words = scene_words(row.get('reading'))
        if words:
            centre = (row.get('reading') or {}).get('centre') or {}
            at = fortress_depths.where(fort, centre.get('z'), centre.get('x'), centre.get('y'), table, gate) \
                if table and centre else None
            out[row.get('label') or place] = ((at[0].upper() + at[1:] + '. ') if at else '') + words + \
                ' (as seen %s)' % row.get('date', 'lately')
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
    keepers = (read_json(Path(fort) / 'overseers.json', {}) or {}).get('leaders') or []
    condemned = str(keepers[-1]['id']) if keepers and keepers[-1].get('keeper') == 'council' else None
    for key, person in cast.items():
        if not person.get('alive') or not LEADERS.search(str(person.get('profession') or '')):
            continue
        if key == condemned:  # Condemned by the Moot: still in office in name, not at the council's table.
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


def council_keeper(fort, facts, kind):
    """When the council keeps the diary (fortress_overseer, owner 2026-12-10), the writer is the council."""
    data = read_json(Path(fort) / 'overseers.json', {}) or {}
    leaders = data.get('leaders') or []
    if not leaders or leaders[-1].get('keeper') != 'council' or kind not in ('entry', 'dispatch', 'tidings'):
        return facts
    keeper = leaders[-1]
    saga = read_json(Path(fort) / 'saga.json', {}) or {}
    cast = saga.get('cast') or {}
    condemned = cast.get(str(keeper['id'])) or {}
    members = [p.get('name') + ' the ' + str(p.get('profession')).lower() for p in cast.values()
               if p.get('alive') and re.search(r'bookkeeper|manager|militia commander|captain of the guard|sheriff|chief medical',
                                               str(p.get('profession') or ''), re.I)]
    facts = dict(facts)
    facts.pop('you_have_just_taken_over', None)
    facts['the_overseer'] = {
        'name': keeper.get('label'), 'since': keeper.get('from'),
        'role': 'the council of the hold keeps this diary, in the bookkeeper\'s hand, until a new leader is chosen',
        'members': members,
        'the_condemned_leader': {'name': condemned.get('name'), 'post': condemned.get('profession'),
                                 'what_became_of_them': leaders[-2].get('ended') if len(leaders) > 1 else None},
        'how_to_write': 'First person plural ("we"), the council\'s voice, plain and careful. The condemned leader is '
                        'spoken of in the third person, by name; she does not write here any more.'}
    start = tuple(keeper.get('from') or (0, 0))
    told = any(r.get('kind') in ('entry', 'dispatch', 'tidings') and (r.get('year'), r.get('tick') or 0) >= start
               for r in read_jsonl(Path(fort) / 'diary.jsonl'))
    if not told:
        facts['the_council_has_taken_the_diary'] = ('This is the first page the council writes: open by saying the '
                                                    'council keeps this diary now because the leader was condemned; '
                                                    'say it plainly, from what is supplied.')
    return facts


def enrich(record, fort):
    """The request as the writer should see it."""
    record = dict(record)
    fort = Path(fort)
    facts = merged(record.get('facts') or {})
    try:
        facts = council_keeper(fort, facts, record.get('kind'))
    except Exception as exc:
        facts['council_keeper_error'] = str(exc)[:200]
    try:  # Loose ends with news, the holds before us, the last days, the worn phrases (fortress_chronicler).
        import fortress_chronicler
        facts = fortress_chronicler.enrich(facts, fort, record.get('kind'), record.get('id') or '')
    except Exception as exc:
        facts['chronicler_error'] = str(exc)[:200]
    if record.get('kind') in ('entry', 'dispatch', 'season', 'year', 'voice'):
        try:  # What the hold longs for most, and its latest fight (fortress_almanac, owner 2026-12-20).
            import fortress_almanac
            facts.update(fortress_almanac.writer_facts(fort))
        except Exception as exc:
            facts['almanac_error'] = str(exc)[:200]
    try:  # The Moot's register: open sentences and sentences done (owner, 2026-12-11: notes kept).
        import fortress_register
        register = fortress_register.facts(fort)
        if register['open_cases'] or register['sentences_carried_out']:
            facts['the_moots_register'] = register
    except Exception as exc:
        facts['moots_register_error'] = str(exc)[:200]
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
    if record.get('kind') in ('year', 'season'):
        year = facts.get('year') or (record.get('job') or {}).get('year')
        members = council(fort, year)
        if members:
            facts['the_council'] = members
            if record.get('kind') == 'year':
                record['brief'] = (record.get('brief') or '') + '\n\n' + COUNCIL_BRIEF
        if record.get('kind') == 'year' and year is not None:
            try:  # Progress and accomplishments, and what kind of year it was.
                facts['the_state_of_the_hold'] = state_of_the_hold(fort, int(year))
                record['brief'] = (record.get('brief') or '') + '\n\n' + STATE_BRIEF
            except Exception as exc:
                facts['the_state_of_the_hold_error'] = str(exc)[:200]
            else:  # The season chapter may give a leader's view, as the council's record shows it.
                facts['the_council'].append({'note': 'The hold\'s leaders. A chapter may give their views as '
                                                     'councils_and_plans records them; never put new words in their mouths.'})
    try:  # Variety: worn phrases, the head count, records, tastes, works, mood, beasts, a focus.
        more = variety(record, fort, facts)
        if more:
            facts.update(more)
            record['brief'] = (record.get('brief') or '') + '\n\n' + VARIETY_BRIEF
    except Exception as exc:
        facts['variety_error'] = str(exc)[:200]
    try:  # Fresher stories: shapes, routine, stores, confessions, the overseer's temper, habits (owner, 2026-12-10).
        from fortress_freshness import freshen
        facts, brief = freshen(record, fort, facts)
        record['brief'] = (record.get('brief') or '') + '\n\n' + brief
    except Exception as exc:
        facts['freshness_error'] = str(exc)[:200]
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
        from fortress_grave import public_scrub
        facts = public_scrub(facts)
    except Exception:
        pass
    try:  # Depths and directions as the dwarves say them (fortress_depths, owner 2026-12-09).
        import fortress_depths
        facts = fortress_depths.rewrite_all(facts, fort)
        bands = fortress_depths.legend(fort)
        if bands:
            facts['the_depths_of_the_hold'] = {
                'bands': bands,
                'note': 'Say where things are as the dwarves would: by these depths ("high in the deep halls", "on the '
                        'second floor of the upper halls") and by the points of the compass from the gate ("north of the '
                        'gate"), never in counted levels, and never "outward", "inward" or "onward". Give a direction only '
                        'when the facts give one.'}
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


def earlier_texts(fort, kind=None, count=15, exclude=None):
    """The stories finished before this one (fortress_freshness.cutoff): the archive, the diary, and
    the stories of this round already written. Never later ones: a story is not sent back at commit
    for what a story written after it said (owner, 2026-12-10)."""
    try:
        from fortress_freshness import cutoff, texts_before
        until = cutoff(fort, exclude)
        mine = [t for _, _, _, t in texts_before(fort, exclude, count)]
    except Exception:
        until, mine = None, []
    rows = []
    for path in (Path(fort) / 'story-queue' / 'archive').glob('*.json'):
        if exclude and path.name.startswith(str(exclude)):
            continue
        r = read_json(path, {}) or {}
        if r.get('text') and (until is None or (r.get('finished_at') or 0) < until):
            rows.append((r.get('finished_at') or 0, r['text']))
    return list(dict.fromkeys([t for _, t in sorted(rows)[-count:]] + mine))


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

    # Worn phrases: what the last stories said too often.
    worn = [p.rsplit(' (', 1)[0] for p in ((facts.get('phrases_to_avoid') or {}).get('phrases') or [])]
    used = [p for p in worn if p in fold(body)]
    if used:
        problems.append('phrases worn out by the last stories: "%s". Say it another way.' % '"; "'.join(used[:4]))

    # Depths and directions as the dwarves say them, not "outward" or a count of levels.
    vague = re.findall(r'\b(outward|inward|onward|levels? (?:below|beneath|under) the gate|z-?levels?)\b', body, re.I)
    if vague:
        problems.append('say where as the dwarves would (the_depths_of_the_hold, the compass from the gate), not "%s".'
                        % '", "'.join(dict.fromkeys(v.lower() for v in vague)))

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
    for t in (earlier if earlier is not None else earlier_texts(fort, exclude=record.get('id'))):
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


# ---------- variety (owner, 2026-12-09: "make the stories more interesting (without fabricating) and less
# repetitive"): what has been said too often, a focus for quiet entries, the hold's tastes and world,
# records, anniversaries and open questions. All of it from the record; none of it invented.

STOP = set('the a an and of to in on at by for with from was were is are be been it its his her their our we i'
           ' that this these those as or but not no had has have he she they them us my me'.split())


def phrases_to_avoid(fort, count=20, limit=14, exclude=None):
    """Four-word phrases and openings used three times or more in the last stories: those finished
    before this one, including this round's stories not yet committed (fortress_freshness)."""
    try:
        from fortress_freshness import texts_before
        rows = [{'text': t} for _, _, _, t in texts_before(fort, exclude, count)]
    except Exception:
        rows = [r for r in read_jsonl(Path(fort) / 'diary.jsonl') if r.get('text')][-count:]
    grams, openings = {}, {}
    for r in rows:
        words = re.findall(r"[a-z']+", fold(r['text']))
        seen = set()
        for i in range(len(words) - 3):
            g = ' '.join(words[i:i + 4])
            if g in seen or sum(1 for w in words[i:i + 4] if w in STOP) >= 3:
                continue
            seen.add(g)
            grams[g] = grams.get(g, 0) + 1
        opening = ' '.join(r['text'].split()[:3])
        openings[opening] = openings.get(opening, 0) + 1
    worn = sorted(((n, g) for g, n in grams.items() if n >= 3), reverse=True)
    # Keep the longest distinct ones: drop a phrase inside another already kept.
    kept = []
    for n, g in worn:
        if not any(g in k or k in g for _, k in kept):
            kept.append((n, g))
    return {'phrases': ['%s (%d times)' % (g, n) for n, g in kept[:limit]],
            'openings': [o for o, n in openings.items() if n >= 2]}


def head_count(fort, facts):
    """Say the head count only when it changed: the number at the last story and now."""
    saga = read_json(Path(fort) / 'saga.json', {}) or {}
    log = saga.get('stock_log') or []
    rows = [r for r in read_jsonl(Path(fort) / 'diary.jsonl') if r.get('year') is not None]
    if not log or not rows:
        return None
    last = rows[-1]
    at = (last['year'], last.get('tick') or 0)
    before = [r for r in log if (r.get('year'), r.get('tick') or 0) <= at]
    then = before[-1]['citizens'] if before else None
    now = log[-1].get('citizens')
    if then is None or now is None:
        return None
    change = now - then
    return {'then': then, 'now': now, 'rule': ('The head count has changed by %d since the last story: you may give it.' % change
                                                if abs(change) >= 5 else 'The head count has barely changed (%d then, %d now): '
                                                'leave it out.' % (then, now))}


def tastes(fort):
    """The hold's own tastes and gods (fortCharacter.json), for colour."""
    data = (read_json(Path(fort) / 'fortCharacter.json', {}) or {}).get('current') or {}
    fav = data.get('favourites') or {}
    out = {k: fav[k] for k in ('stone', 'metal', 'gem', 'wood', 'motif') if fav.get(k)}
    leanings = data.get('leanings') or {}
    strong = sorted(((v, k) for k, v in leanings.items() if isinstance(v, (int, float)) and abs(v - 50) >= 15),
                    key=lambda vk: -abs(vk[0] - 50))[:2]
    words = {'splendour': ('thrift', 'splendour'), 'arms': ('peace', 'arms'), 'learning': ('plain work', 'learning'),
             'company': ('solitude', 'company'), 'ways': ('new ways', 'the old ways'), 'depth': ('the surface', 'the deep'),
             'faith': ('the everyday', 'the gods')}
    if strong:
        out['what_the_hold_leans_to'] = ['%s%s' % ('strongly ' if abs(v - 50) >= 25 else '', words.get(k, (k, k))[v > 50])
                                         for v, k in strong]
    gods = fav.get('gods') or []
    if gods:
        out['gods'] = ['%s, god of %s (%s worshippers)' % (g['name'], ' and '.join(s.lower() for s in g.get('spheres') or []),
                                                           g.get('worshippers')) for g in gods[:3]]
    return out


def works_lately(fort, facts):
    saga = read_json(Path(fort) / 'saga.json', {}) or {}
    arts = sorted((saga.get('artifacts') or {}).values(), key=lambda a: tuple(a.get('first_seen') or (0, 0)))[-5:]
    out = []
    for a in arts:
        name, what = a.get('name_english') or a.get('name'), str(a.get('description') or '').strip('()«»☼ ')
        out.append(what if name and name in what else '%s, %s' % (name, what))
    return out


def world_line(fort, key):
    try:  # The wars, rulers and settlements in words (fortress_freshness).
        from fortress_freshness import world_lines
        lines = world_lines(fort)
        if lines:
            return lines[zlib_hash(key) % len(lines)]
    except Exception:
        pass
    legends = read_json(Path(fort) / 'legends.json', {}) or {}
    lines = []
    civ = legends.get('civilization') or {}
    if civ.get('name'):
        lines.append('The hold belongs to %s, a civilization of %s.' % (civ['name'], civ.get('race') or 'dwarves'))
    for r in legends.get('rulers') or []:
        lines.append('%s is the %s of the civilization.' % (r.get('name'), r.get('title')))
    for w in legends.get('wars') or []:
        lines.append('War: %s.' % (w if isinstance(w, str) else w.get('name') or json.dumps(w, ensure_ascii=False)))
    count = (legends.get('settlements') or {}).get('count')
    if count:
        lines.append('The civilization holds %s settlements.' % count)
    return lines[zlib_hash(key) % len(lines)] if lines else None


def zlib_hash(text):
    import zlib
    return zlib.crc32(str(text).encode('utf-8'))


def mood_trend(fort):
    rows = read_jsonl(Path(fort) / 'moods.jsonl')
    if len(rows) < 2:
        return None
    now = rows[-1]
    then = next((r for r in reversed(rows) if (now['year'] * 403200 + now['tick']) - (r['year'] * 403200 + r['tick']) >= 100800), rows[0])
    share = lambda r, k: round(100 * (r.get('bands') or {}).get(k, 0) / max(1, r.get('citizens') or 1))
    return {'now': {k: share(now, k) for k in ('content', 'getting_by', 'unhappy', 'miserable')},
            'a_season_ago': {k: share(then, k) for k in ('content', 'getting_by', 'unhappy', 'miserable')},
            'what_they_lack_most': [re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', n).lower() for n, _ in (now.get('needs') or [])[:3]],
            'note': 'Percent of the hold in each mood band.'}


def records(fort):
    """Records, comparisons and anniversaries, all counted from the record."""
    fort = Path(fort)
    saga = read_json(fort / 'saga.json', {}) or {}
    cast = saga.get('cast') or {}
    log = saga.get('stock_log') or []
    if not log:
        return {}
    year, tick = log[-1]['year'], log[-1].get('tick') or 0
    out = []
    deaths = {}
    for p in cast.values():
        d = p.get('death') or {}
        if d.get('year') is not None:
            deaths[d['year']] = deaths.get(d['year'], 0) + 1
    if deaths:
        worst = max(deaths, key=deaths.get)
        out.append('Deaths this year so far: %d. The worst year was %d, with %d.' % (deaths.get(year, 0), worst, deaths[worst]))
    peak = saga.get('peak_citizens')
    if peak:
        out.append('The hold has %d dwarves now; at its height it had %d.' % (log[-1].get('citizens', 0), peak))
    wealth = read_jsonl(fort / 'wealth.jsonl')
    if len(wealth) >= 2:
        high = max(w.get('total', 0) for w in wealth)
        out.append('The hold is worth %s by the game\'s count%s.' % (format(wealth[-1].get('total', 0), ','),
                                                                     ' (its highest yet)' if wealth[-1].get('total') == high else ''))
    justice = read_json(fort / 'justice.json', {}) or {}
    crimes = [c for c in justice.get('crimes') or [] if 'discovered' in (c.get('flags') or [])]
    if crimes:
        unsolved = sum(1 for c in crimes if c.get('kind') == 'Murder' and (c.get('accused') or -1) < 0)
        convicted = sum(1 for c in crimes if 'sentenced' in (c.get('flags') or []))
        out.append('The hold knows of %d crimes; %d convicted; %d murders still unsolved.' % (len(crimes), convicted, unsolved))
    # Anniversaries: someone known to the stories died on this day (within ten days) in an earlier year.
    followed = set((saga.get('followed') or {}).keys())
    lead = re.compile(r'leader|mayor|manager|bookkeeper|broker|militia|captain|sheriff|chief', re.I)
    ann = []
    for key, p in cast.items():
        d = p.get('death') or {}
        if d.get('year') is None or d['year'] >= year:
            continue
        if abs((d.get('tick') or 0) - tick) <= 12000 and (key in followed or lead.search(str(p.get('profession') or ''))
                                                          or p.get('epitaph')):
            ann.append('%d years ago about now, %s the %s died.' % (year - d['year'], p.get('name'), str(p.get('profession') or '').lower()))
    return {'counts': out, 'anniversaries': ann[:4]}


LENSES = ('a portrait', 'a room', 'a thing made', 'a number', 'the world beyond', 'an open question')


def focus(record, fort, facts):
    """A quiet diary entry turns on one thing, a different kind each time (owner, 2026-12-09)."""
    if record.get('kind') != 'entry':
        return None
    events = ' '.join(str(e) for e in facts.get('events_since_last_entry') or [])
    if re.search(r'died|dead|drained|struck down|suffocat|missing|has come|siege|ambush', events, re.I):
        return None  # Grave news comes first; no focus to steer it.
    fort = Path(fort)
    start = zlib_hash(record.get('id'))
    for step in range(len(LENSES)):
        lens = LENSES[(start + step) % len(LENSES)]
        material = None
        if lens == 'a portrait':
            saga = read_json(fort / 'saga.json', {}) or {}
            living = [p for p in (saga.get('cast') or {}).values() if p.get('alive') and (p.get('age') or 0) >= 12]
            if living:
                p = living[start % len(living)]
                people = ((read_json(fort / 'people.json', {}) or {}).get('people') or {}).get(str(p.get('id'))) or {}
                portrait = (read_json(fort / 'portraits.json', {}) or {}).get(str(p.get('id'))) or {}
                material = {'name': p.get('name'), 'profession': p.get('profession'), 'age': p.get('age'), 'sex': p.get('sex'),
                            'skills': [s.get('name', '').replace('_', ' ').lower() for s in p.get('skills') or []],
                            'friends': [f.get('name') for f in people.get('friends') or []][:5],
                            'grudges': [g.get('name') for g in people.get('grudges') or []][:3],
                            'their_room': (portrait.get('prompt') or '').split('Inside the hold, ')[-1][:400] or None}
        elif lens == 'a room':
            places = (read_json(fort / 'scenes.json', {}) or {}).get('places') or {}
            if places:
                key = sorted(places)[start % len(places)]
                material = {'place': places[key].get('label'), 'as_seen': scene_words(places[key].get('reading')),
                            'when': places[key].get('date')}
        elif lens == 'a thing made':
            works = works_lately(fort, facts)
            if works:
                material = {'work': works[start % len(works)]}
        elif lens == 'a number':
            r = records(fort).get('counts') or []
            if r:
                material = {'the_number': r[start % len(r)]}
        elif lens == 'the world beyond':
            line = world_line(fort, record.get('id'))
            if line:
                material = {'from_the_world': line}
        elif lens == 'an open question':
            shadows = facts.get('shadows_over_the_hold') or []
            if shadows:
                s = shadows[start % len(shadows)]
                material = {'question': s.get('heading') if isinstance(s, dict) else s,
                            'what_is_known': (s.get('summary') if isinstance(s, dict) else None)}
        if material:
            return {'lens': lens, 'material': material,
                    'note': 'Let this entry turn on %s, told from the material here, as well as the news. Keep open '
                            'questions open.' % lens}
    return None


VARIETY_BRIEF = '''VARIETY (owner, 2026-12-09). `phrases_to_avoid` lists phrases and openings worn out by the last
stories: do not use them. `about_the_head_count` says whether to give the number of dwarves. Use
`records_and_anniversaries`, `the_holds_tastes`, `works_lately`, `the_holds_mood` and the rooms in
`the_hold_as_it_looks` for true detail a reader has not seen yet; one or two such details are enough.
`todays_focus`, when given, is what this quiet entry turns on. Never invent: if the material is thin,
write less.'''


def variety(record, fort, facts):
    out = {}
    avoid = phrases_to_avoid(fort, exclude=record.get('id'))
    known = fold(json.dumps({k: v for k, v in facts.items() if k not in ('shadows_over_the_hold',)}, ensure_ascii=False))
    saga = read_json(Path(fort) / 'saga.json', {}) or {}
    names = {fold(w) for p in (saga.get('cast') or {}).values() for w in str(p.get('name') or '').split(' ') if len(w) > 2}
    titles = fold(' | '.join(str(p.get('profession') or '') for p in (saga.get('cast') or {}).values()))
    # Names, titles and words the facts themselves use are not worn phrases: only the writing's own habits.
    avoid['phrases'] = [p for p in avoid['phrases'] if p.rsplit(' (', 1)[0] not in known and p.rsplit(' (', 1)[0] not in titles
                        and not any(w in names for w in p.rsplit(' (', 1)[0].split(' '))][:12]
    if avoid['phrases'] or avoid['openings']:
        out['phrases_to_avoid'] = avoid
    try:
        hc = head_count(fort, facts)
        if hc:
            out['about_the_head_count'] = hc['rule']
    except Exception:
        pass
    r = records(fort)
    if r.get('counts') or r.get('anniversaries'):
        out['records_and_anniversaries'] = r
    t = tastes(fort)
    if t:
        out['the_holds_tastes'] = t
    w = works_lately(fort, facts)
    if w:
        out['works_lately'] = w
    m = mood_trend(fort)
    if m:
        out['the_holds_mood'] = m
    beasts = ((read_json(Path(fort) / 'beasts.json', {}) or {}).get('known') or {}).values()
    text = json.dumps({k: v for k, v in facts.items() if k not in ('shadows_over_the_hold', 'records_and_anniversaries')},
                      ensure_ascii=False)
    seen = {}
    for b in beasts:
        name = b.get('name')
        if name and name in text:
            words = b.get('description') or re.sub(r'^.*? has come!\s*', '', b.get('announced') or '')
            if words:
                seen[name] = words
    if seen:
        out['how_the_beasts_look'] = seen
    f = focus(record, fort, facts)
    if f:
        out['todays_focus'] = f
    return out


# ---------- the state of the hold, for the council's minutes (owner, 2026-12-09: "the council speaks
# about the progress of the fort and its accomplishments, for example in this year the fortress lost a
# huge amount of its people, this must mean a dark age of the fort is upon it, and that they will need
# to work hard to recover and maintain balance. But at least we accomplished burying our dead.")

def year_times(fort, year):
    """The span of real time over which the game was in that year (series.jsonl)."""
    rows = [r for r in read_jsonl(Path(fort) / 'series.jsonl') if r.get('year') == year and r.get('time')]
    return (min(r['time'] for r in rows), max(r['time'] for r in rows)) if rows else (None, None)


def history_in(fort, year):
    """The harness's events during that year, and each room's first 'done' ever (to tell new rooms from old)."""
    start, end = year_times(fort, year)
    if start is None:
        return []
    out, first_done = [], {}
    try:
        with open(Path(fort) / 'history.jsonl', encoding='utf-8') as f:
            for line in f:
                if '"time"' not in line:
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if r.get('event') == 'room_progress' and r.get('status') == 'done':
                    first_done.setdefault(r.get('room'), r.get('time') or 0)
                if start <= (r.get('time') or 0) <= end + 600:
                    out.append(r)
    except OSError:
        pass
    return [r for r in out if not (r.get('event') == 'room_progress' and r.get('status') == 'done'
                                   and first_done.get(r.get('room')) != r.get('time'))]


def state_of_the_hold(fort, year):
    """The year in the record: how the people fared, what was built and done, and what kind of age it was."""
    fort = Path(fort)
    saga = read_json(fort / 'saga.json', {}) or {}
    cast = saga.get('cast') or {}
    series = [r for r in read_jsonl(fort / 'series.jsonl') if r.get('year') == year and r.get('citizens')]
    start = series[0]['citizens'] if series else None
    end = series[-1]['citizens'] if series else None
    deaths = [p for p in cast.values() if (p.get('death') or {}).get('year') == year]
    arrived = [p for p in cast.values() if (p.get('first_seen') or [None])[0] == year]
    founded = min([tuple(p.get('first_seen') or (9999, 0))[0] for p in cast.values()] or [year])
    born = [p for p in arrived if isinstance(p.get('age'), (int, float)) and year > founded
            and p['age'] - (((p.get('death') or {}).get('year') or (p.get('last_seen') or [year])[0]) - year) <= 1]
    people = {'at_the_start_of_the_year': start, 'at_its_end': end, 'died': len(deaths), 'born_here': len(born),
              'came_from_elsewhere': len(arrived) - len(born)}
    causes = {}
    for p in deaths:
        c = str((p.get('death') or {}).get('cause') or 'unknown').replace('_', ' ').lower()
        c = {'suffocate': 'suffocated', 'bleed': 'bled to death', 'drain blood': 'found drained of blood',
             'scare': 'frightened to death', 'drown': 'drowned', 'hunger': 'starved'}.get(c, c)
        causes[c] = causes.get(c, 0) + 1
    people['how_they_died'] = dict(sorted(causes.items(), key=lambda kv: -kv[1]))
    # What kind of year it was, judged from the numbers alone.
    lost = len(deaths) / start if start else 0
    change = (end - start) / start if start and end is not None else 0
    if start and (lost >= 0.4 or change <= -0.4):
        era = ('a dark age', 'the hold lost %d of the %d it began the year with; %d are left. The council must name it a '
                             'dark age, and speak of the hard work of recovery and of keeping the balance.' % (len(deaths), start, end))
    elif start and (lost >= 0.2 or change <= -0.2):
        era = ('a hard year', 'the hold lost %d of %d; it must rebuild.' % (len(deaths), start))
    elif start and change >= 0.2 and lost < 0.1:
        era = ('an age of growth', 'the hold grew from %d to %d and lost few.' % (start, end))
    else:
        era = ('a steady year', 'the hold held its numbers (%s to %s).' % (start, end))
    done = []
    events = history_in(fort, year)
    finished = []
    for e in events:
        if e.get('event') == 'room_progress' and e.get('status') == 'done' and e.get('room') not in finished:
            finished.append(e.get('room'))
    if finished:
        done.append('Rooms finished: %s.' % ', '.join(re.sub(r'\d+$', '', str(r).replace('_', ' ')).strip() for r in finished[:12]))
    count = lambda name: sum(1 for e in events if e.get('event') == name)
    memorials = count('memorial_placed')
    epitaphs = count('epitaph_written')
    coffins = sum(1 for b in saga.get('beats') or [] if b.get('year') == year and 'coffin' in str(b.get('text') or '').lower())
    catacomb = any('burial catacomb' in str(b.get('text') or '') for b in saga.get('beats') or [] if b.get('year') == year)
    if memorials or epitaphs or coffins or catacomb:
        done.append('The dead were honoured: %s.' % '; '.join(x for x in (
            ('%d memorial slabs set up' % memorials) if memorials else '',
            ('%d epitaphs written' % epitaphs) if epitaphs else '',
            ('%d coffins made' % coffins) if coffins else '',
            'a burial catacomb dug' if catacomb else '') if x))
    arts = [a for a in (saga.get('artifacts') or {}).values() if (a.get('first_seen') or [None])[0] == year]
    if arts:
        done.append('%d %s came to light (%s).' % (
            len(arts), 'work of legend, book or relic' if len(arts) == 1 else 'works of legend, books or relics', ', '.join(str(a.get('name_english') or a.get('name')) for a in arts[:4])))
    masterpieces = sum(1 for b in saga.get('beats') or [] if b.get('year') == year and 'masterpiece' in str(b.get('text') or ''))
    if masterpieces:
        done.append('%d %s made.' % (masterpieces, 'masterpiece' if masterpieces == 1 else 'masterpieces'))
    graded = [e for e in events if e.get('event') == 'season_graded']
    if graded:
        kept = sum((e.get('grade') or {}).get('met', 0) for e in graded)
        total = sum((e.get('grade') or {}).get('of', 0) for e in graded)
        done.append('The council kept %d of its %d seasonal promises.' % (kept, total))
    charter = [e for e in events if e.get('event') == 'charter_checked']
    if charter:
        held = sum(1 for e in charter if e.get('held'))
        done.append('The charter, %s, held in %d of %d seasons checked.' % (charter[-1].get('charter'), held, len(charter)))
    convicted, questioned = count('convicted'), count('interrogation_report')
    if convicted or questioned:
        done.append('Justice: %d questioned by the guard, %d convicted.' % (questioned, convicted))
    kills = (read_json(fort / 'kills.json', {}) or {}).get('deaths') or []
    slain = sum(1 for d in kills if d.get('year') == year and d.get('victim') in ('enemy', 'undead') and d.get('killer') == 'ours')
    beasts = sum(1 for d in kills if d.get('year') == year and d.get('victim') in ('forgotten beast', 'great beast'))
    if slain or beasts:
        done.append('The hold\'s defenders slew %d enemies and walking dead%s.' % (slain, (' and %d great beasts' % beasts) if beasts else ''))
    if born:
        done.append('%d %s born in the hold.' % (len(born), 'child was' if len(born) == 1 else 'children were'))
    return {'the_people': people, 'what_kind_of_year': era[0], 'why': era[1], 'what_was_achieved': done,
            'note': 'Counted from the record. The council speaks of these: the progress of the hold and its accomplishments, '
                    'and names the year as given in what_kind_of_year, with what must be done next.'}


STATE_BRIEF = '''THE STATE OF THE HOLD (owner, 2026-12-09). The council must speak of the hold's progress and its
accomplishments, from `the_state_of_the_hold`: how many it began with and how many are left, how they
died, what was built and done. Name the year as `what_kind_of_year` says and why. In a dark age they
speak of the hard work of recovery and of keeping the balance, and still mark what was achieved (the
dead buried and remembered, the works made). In a good year they speak of what made it so. Every
number and achievement from the record; their feelings about it in their own temper.'''


def interrogations_by_year(fort):
    """{year: interrogation reports}, in one pass over history.jsonl (for the charts)."""
    spans = {}
    for r in read_jsonl(Path(fort) / 'series.jsonl'):
        if r.get('year') is None or not r.get('time'):
            continue
        lo, hi = spans.get(r['year'], (r['time'], r['time']))
        spans[r['year']] = (min(lo, r['time']), max(hi, r['time']))
    out = {}
    try:
        with open(Path(fort) / 'history.jsonl', encoding='utf-8') as f:
            for line in f:
                if '"interrogation_report"' not in line:
                    continue
                t = json.loads(line).get('time') or 0
                for y, (lo, hi) in spans.items():
                    if lo <= t <= hi + 600:
                        out[y] = out.get(y, 0) + 1
                        break
    except (OSError, ValueError):
        pass
    return out
