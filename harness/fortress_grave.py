"""Grave moments: the times the hold is in real danger, told with the weight they deserve.

A titan at the gates, something out of the depths, a siege, werebeasts, the dead
walking, a child snatched, citizens found drained of blood. The beats already
record each of these, but one line among a hundred lines of combat. This module

- names them (`grave_key`, `moments`),
- follows the great beasts after they arrive (`merge`, fed by beasts_observe.lua
  through the live-page syncer, which writes <fort>/beasts.json),
- keeps the open questions open (`shadows`: who is draining the dwarves' blood,
  where did the titan go),
- and asks for a story of their own, "grave tidings" (`step`, from fortress_lore).

Fair play: only what the dwarves could know. A death by drained blood never names
a killer (`fair` scrubs the few old records that did), a beast is followed only
once it was announced or seen, and a beast out of sight is "not seen since".
"""
import json
import re
import time

YEAR = 403200
MONTH = 33600
DAY = 1200
MONTHS = ('Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena',
          'Limestone', 'Sandstone', 'Timber', 'Moonstone', 'Opal', 'Obsidian')
GROUP_TICKS = 3 * DAY  # Cries of one ambush, or one beast's arrival and its first blows, are one moment.

# key, heading on the page, pattern, beat kinds it may come from
GRAVE = (
    ('bloodless', 'Found drained of blood', re.compile(r'died of drain(?:ed)? blood', re.I), ('death',)),
    ('titan', 'A titan comes', re.compile(r'\btitan\b[^.!]*has come', re.I), ('threat', 'announcement')),
    ('forgotten', 'Something from the depths', re.compile(r'forgotten beast[^.!]*has come|has come![^.]*\b(?:depths|underworld)\b', re.I),
     ('threat', 'announcement')),
    ('beast', 'A great beast comes', re.compile(
        r'\b(?:dragon|hydra|roc|colossus|cyclops|ettin|giant|minotaur|demon|behemoth)\b[^.!]*has come', re.I), ('threat', 'announcement')),
    ('werebeast', 'A werebeast comes', re.compile(r'\bwere\w+\b[^.!]*has come|twisted into humanoid form', re.I),
     ('threat', 'announcement')),
    ('siege', 'Siege', re.compile(r'vile force of darkness|\bsiege\b(?! operator| engineer)|an ambush!|invaders? (?:have|has) (?:come|arrived)', re.I),
     ('threat', 'announcement')),
    ('snatcher', 'Snatchers about', re.compile(r'snatcher|(?:abducted|kidnapped|stolen away)', re.I), ('threat', 'announcement', 'missing')),
    ('undead', 'The dead walk', re.compile(r'necromancer gestures|the dead walk|rises? from the dead|raised from the dead|\bundead\b', re.I),
     ('threat', 'announcement')),
    ('madness', 'A dark mood', re.compile(r'entered an? (?:fell|macabre|berserk|raving|melancholy) mood|gone berserk|stark raving mad', re.I),
     ('mood', 'threat', 'announcement')),
)
HEADINGS = {key: heading for key, heading, _, _ in GRAVE}
HEADINGS['bloodshed'] = 'Blood in the halls'
HEADINGS['revelation'] = 'A mask falls'  # fortress_masks: the fort finds out who someone really is.
HEADINGS['judgement'] = 'The Moot\'s judgement'  # fortress_tribunal: the Moot sits in judgement, and what was done.
# A death at the hands of someone inside the hold (a citizen, a child, a guest) and not of an
# army or a beast: one killing is grave, and a run of them is one moment however long it lasts.
OUTSIDER = re.compile(r'\b(?:elf|elven|goblin|kobold|troll|ogre|titan|forgotten beast|dragon|hydra|ettin|cyclops|giant|'
                      r'minotaur|demon|were\w+|skeleton|corpse|zombie|undead|necromancer|bandit|ambusher|invader)\b', re.I)
GROUP = {'bloodshed': 15 * DAY}  # Group window by key; the rest use GROUP_TICKS.
# The words of each kind of moment for the reader: what the dwarves would call it.
KIND_WORDS = {'titan': 'a titan', 'megabeast': 'a great beast', 'forgotten beast': 'a forgotten beast',
              'great beast': 'a great beast', 'demon': 'a demon', 'werebeast': 'a werebeast', 'necromancer': 'a necromancer'}

ARRIVAL = re.compile(r'has come|has arrived|have arrived|is visiting', re.I)
DRAINED = re.compile(r'(drain(?:ed)? (?:of )?blood),? (?:killed )?by [^.<\n]*', re.I)


def fair(text):
    """A death by drained blood never names a killer: the dwarves do not know one. And everyone
    goes by the name the fort sees: a dwarf hiding a curse, or a visitor under a false identity,
    is never shown under their own name (masked)."""
    if not isinstance(text, str):
        return text
    if 'blood' in text:
        text = DRAINED.sub(r'\1', text)
    return masked(text)


def public(text):
    """fair(), and what readers see besides (owner, 2026-12-09): plain words for a cause of death
    ("died of suffocate" -> "suffocated") and no hidden nature in a visitor's title ("Human Poet
    necromancer" -> "Human Poet"). For pages and the writers only: the beats keep the game's words,
    which grave_key and the rest read."""
    text = fair(text)
    if not isinstance(text, str):
        return text
    if 'died of ' in text:
        text = DIED_OF.sub(lambda m: DIED_WORDS[m.group(1).lower()], text)
    if SECRET_TITLE.search(text):
        text = SECRET_TITLE.sub(r'\1', text)
    return text


def public_scrub(value):
    if isinstance(value, str):
        return public(value)
    if isinstance(value, list):
        return [public_scrub(v) for v in value]
    if isinstance(value, dict):
        return {k: public_scrub(v) for k, v in value.items()}
    return value


DIED_WORDS = {'suffocate': 'suffocated', 'bleed': 'bled to death', 'drain blood': 'was found drained of blood',
              'struck down': 'was struck down', 'thirst': 'died of thirst', 'infection': 'died of infection',
              'hunger': 'starved', 'drown': 'drowned', 'old age': 'died of old age', 'scare': 'was frightened to death',
              'shot': 'was shot', 'scuttle': 'was lost with a sinking boat', 'collapse': 'was crushed', 'cave in': 'was crushed in a cave-in',
              'burn': 'burned to death', 'melt': 'was burned in magma', 'freeze': 'froze', 'murder': 'was murdered'}
DIED_OF = re.compile(r'died of (%s)\b' % '|'.join(sorted((re.escape(k) for k in DIED_WORDS), key=len, reverse=True)), re.I)
SECRET_TITLE = re.compile(r'(\b[A-Z][a-z]+) (?:necromancer|risen one|(?!(?:the|a|an|no|any|this|that|each|every|some|'
                          r'one|which|old|young|great|good|bold|lone|first|last|our|their|his|her|its)\b)[a-z]+ (?:slayer|hunter|one))\b')


# ---------- names the fort does not know (owner, 2026-12-08: characters assume false identities) ----------
# Vampires among the citizens hide their curse under another name; spies, bandits and necromancers
# visit under false identities. identities_observe.lua (the live-page syncer, every half hour) writes
# <fort>/identities.json: each unit's own name and the name it is shown by. The site and the stories
# use only the shown name; the own name is never written until the game itself makes it known.
_MASKS = {'stamp': None, 'pairs': [], 'were': re.compile(r'(?<=", )Were[a-z]+ ')}


def masks():
    """[(own name, shown name)], longest first: every mask the fort has not seen through
    (revelations.json, kept by fortress_masks; identities.json, the latest reading)."""
    from pathlib import Path
    if time.time() - _MASKS.get('checked', 0) < 30 and _MASKS['stamp'] is not None:
        return _MASKS['pairs']  # Looked at the files a moment ago: fair() runs thousands of times a page.
    _MASKS['checked'] = time.time()
    root = Path(__file__).resolve().parent.parent
    files = sorted(__import__('fortress_paths').glob2(root, '*-progress/identities.json')) + sorted(__import__('fortress_paths').glob2(root, '*-progress/revelations.json'))
    stamp = tuple((str(f), f.stat().st_mtime) for f in files if f.exists())
    if stamp != _MASKS['stamp']:
        pairs, lifted = {}, set()
        files = sorted(files, key=lambda f: f.name != 'revelations.json')  # Revelations first.
        for f in files:
            try:
                data = json.loads(f.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if f.name == 'revelations.json':  # fortress_masks: a revealed mask is lifted, never put back.
                gone = data.get('revealed') or {}
                for key, row in (data.get('masks') or {}).items():
                    if key in gone:
                        lifted.add(row.get('own'))
                    elif row.get('own') and row.get('shown'):  # Kept even after they leave the map.
                        pairs[row['own']] = row['shown']
                        words = row['own'].split(' ')
                        if len(words) >= 3:
                            pairs.setdefault(' '.join(words[:2]), row['shown'])
                continue
            for row in data.get('masked') or []:
                own, shown = (row.get('own') or '').strip(), (row.get('shown') or '').strip()
                if own and shown and own != shown and not row.get('revealed') and own not in lifted:
                    pairs[own] = shown
                    words = own.split(' ')
                    if len(words) >= 3:  # "Tobul Zanosid Musöd" is also told as "Tobul Zanosid".
                        pairs.setdefault(' '.join(words[:2]), shown)
        _MASKS['pairs'] = sorted(pairs.items(), key=lambda kv: -len(kv[0]))
        _MASKS['stamp'] = stamp
        third = {}
        for own, _ in _MASKS['pairs']:
            words = own.split(' ')
            if len(words) >= 3:
                third[' '.join(words[:2])] = words[2]
        _MASKS['third'] = third
        _MASKS['any'] = re.compile('|'.join(re.escape(o) for o, _ in _MASKS['pairs'])) if _MASKS['pairs'] else None
    return _MASKS['pairs']


def masked(text):
    if not isinstance(text, str) or not text:
        return text
    pairs = masks()
    full_third = _MASKS.get('third') or {}
    if _MASKS.get('any') is None or not _MASKS['any'].search(text):
        return _MASKS['were'].sub('', text) if 'Were' in text else text
    for own, shown in pairs:
        if own in text:
            # The two-word form may be followed by the third name misspelt ("Musüsd"): take it too.
            tail = r'(?:\s+%s\w*)?' % re.escape(full_third.get(own, '')[:3]) if full_third.get(own) else ''
            text = re.sub(r'(?<![\w])%s%s(?![\w])' % (re.escape(own), tail), shown, text)
    if 'Were' in text:  # "Konli Surilgospo "Summitcrowd", Werecoati Bard": the curse is not shown.
        text = _MASKS['were'].sub('', text)
    return text


def scrub(value):
    if isinstance(value, str):
        return fair(value)
    if isinstance(value, list):
        return [scrub(v) for v in value]
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items()}
    return value


def game_date(year, tick):
    tick = int(tick or 0)
    return '%d %s, year %d' % (tick % MONTH // DAY + 1, MONTHS[min(11, tick // MONTH)], year)


def grave_key(beat):
    """Which kind of grave moment a beat belongs to, or None."""
    text = str(beat.get('text') or '')
    for key, _, pattern, kinds in GRAVE:
        if beat.get('kind') in kinds and pattern.search(text):
            return key
    if beat.get('kind') == 'death' and ', killed by ' in text:
        killer = text.split(', killed by ', 1)[1]
        if not OUTSIDER.search(killer):
            return 'bloodshed'
    return None


def moments(beats):
    """Grave beats grouped into moments, oldest first. A drained body is always its own moment."""
    from fortress_story import blow
    found = []
    for beat in sorted(beats, key=lambda b: (b.get('year', 0), b.get('tick', 0), b.get('n', 0))):
        key = grave_key(beat)
        if not key:
            continue
        when = beat.get('year', 0) * YEAR + (beat.get('tick') or 0)
        # The same kind of moment carries on across other news (a beast arriving mid-killing).
        last = next((m for m in reversed(found) if m['key'] == key), None)
        if last and last['key'] == key and key != 'bloodless' and when - last['last'] <= GROUP.get(key, GROUP_TICKS):
            last['last'] = when
            last['beats'].append(beat['n'])
            line = ' '.join(fair(beat['text']).replace('[B]', ' ').split())
            if line not in last['lines'] and len(last['lines']) < 8 and not blow(line):
                last['lines'].append(line)
            last['count'] += 1
            continue
        found.append({'id': 'tidings-%s-%d-%06d' % (key, beat.get('year', 0), beat.get('tick') or 0),
                      'key': key, 'heading': HEADINGS[key], 'year': beat.get('year', 0), 'tick': beat.get('tick') or 0,
                      'date': game_date(beat.get('year', 0), beat.get('tick')), 'first': when, 'last': when,
                      'beats': [beat['n']], 'who': list(beat.get('who') or []), 'count': 1,
                      'lines': [' '.join(fair(beat['text']).replace('[B]', ' ').split())]})
    return found


# ---------- the great beasts, followed after they arrive ----------

def merge(old, observed, announcements, now=None):
    """Fold one beasts_observe.lua reading into what is known. Only beasts that were
    announced or seen are kept; a beast never seen and never announced is not ours to know."""
    now = now or time.time()
    old = old or {}
    known = dict(old.get('known') or {})
    year, tick = observed.get('year'), observed.get('tick')
    stamp = {'year': year, 'tick': tick, 'date': game_date(year or 0, tick)}
    # Announcements as {text, year, tick}; plain strings are accepted too. Only an arrival
    # ("has come") counts: a name in a line of combat or a craftsdwarf's boast does not.
    every = [a if isinstance(a, dict) else {'text': a} for a in announcements or []]
    rows = [a for a in every if ARRIVAL.search(str(a.get('text') or ''))]
    for b in observed.get('beasts') or []:
        key = str(b.get('id'))
        names = [n for n in (b.get('name'), b.get('readable')) if n]
        announced = next((a for a in rows if any(n in str(a['text']) for n in names)), None)
        entry = known.get(key)
        if entry is None and not (b.get('where') or announced):
            continue
        if entry is None:
            came = stamp
            if announced and announced.get('year') is not None:
                came = {'year': announced['year'], 'tick': announced.get('tick') or 0,
                        'date': game_date(announced['year'], announced.get('tick'))}
            entry = {'first_seen': came, 'announced': ' '.join(str(announced['text']).split()) if announced else None}
        entry = dict(entry)
        # The last line of the record that speaks of it ("the swamp titan attacks the miner").
        words = [n for n in names + ['the ' + str(b.get('race') or '').lower()] if n and n != 'the ']
        heard = [a for a in every if a.get('year') is not None and any(w in str(a.get('text') or '').lower()
                                                                         if w.startswith('the ') else w in str(a.get('text') or '')
                                                                         for w in words)]
        if heard:
            last = max(heard, key=lambda a: (a['year'], a.get('tick') or 0))
            entry['last_heard'] = {'year': last['year'], 'tick': last.get('tick') or 0,
                                   'date': game_date(last['year'], last.get('tick')), 'line': ' '.join(str(last['text']).split())[:200]}
        entry['on_map'] = b.get('on_map')  # For the owner's eyes; the stories only say "not seen since".
        entry.update({k: b.get(k) for k in ('name', 'name_english', 'kind', 'race', 'readable')})
        for k in ('description', 'colour'):  # How it looks (fortress_beastlook): kept once known.
            if b.get(k):
                entry[k] = b[k]
        entry['victims'] = [v for v in b.get('victims') or [] if v.get('name')][:20]
        before = entry.get('status')
        if not b.get('alive') and b.get('death_seen'):
            status = 'slain'
            entry['slain'] = {'date': game_date(*(lambda d: (d.get('year') or year or 0, d.get('tick') or 0))(b.get('died') or {})),
                              'by': b.get('killed_by')}
        elif b.get('where'):
            status = 'in sight'
            entry['last_seen'] = dict(stamp, surface=b['where'].get('surface'), z=b['where'].get('z'))
        else:
            status = 'unseen'  # Out of sight, gone from the map, or dead where no dwarf has been.
        entry['status'] = status
        if status != before:
            entry.setdefault('changes', []).append(dict(stamp, status=status))
            entry['changes'] = entry['changes'][-12:]
        known[key] = entry
    invaders = {race: row for race, row in (observed.get('invaders') or {}).items() if isinstance(row, dict)
                and (row.get('seen') or row.get('slain'))}
    return {'taken': now, 'year': year, 'tick': tick, 'known': known, 'invaders_now': invaders,
            'undead_now': observed.get('undead') or {}}


def beast_words(entry):
    """One line a reader can follow: what it is, when it came, where it is now."""
    what = entry.get('name') or 'an unnamed creature'
    race = str(entry.get('race') or '').lower()
    kind = KIND_WORDS.get(entry.get('kind'), 'a creature')
    if race and race not in kind:
        kind = '%s (%s)' % (kind, race)
    came = (entry.get('first_seen') or {}).get('date')
    status = entry.get('status')
    if status == 'slain':
        slain = entry.get('slain') or {}
        now = 'slain on %s%s' % (slain.get('date'), ', by ' + slain['by'] if slain.get('by') else '')
    elif status == 'in sight':
        seen = entry.get('last_seen') or {}
        now = 'still here, last seen %s on %s' % ('on the surface' if seen.get('surface') else 'below ground', seen.get('date'))
    else:
        seen = max((x for x in (entry.get('last_seen'), entry.get('last_heard'), entry.get('first_seen')) if x),
                   key=lambda x: (x.get('year') or 0, x.get('tick') or 0)).get('date')
        now = 'not seen since %s; no one knows where it went' % seen
    dead = [v['name'] for v in entry.get('victims') or [] if v.get('citizen')]
    return {'name': what, 'what': kind, 'came': came, 'now': now,
            'citizens_it_killed': dead or None}


def read(path, default=None):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def shadows(directory, saga_data=None):
    """The open questions of the hold, as the dwarves know them."""
    saga_data = saga_data if saga_data is not None else (read(directory / 'saga.json') or {})
    rows = []
    drained = []
    for person in (saga_data.get('cast') or {}).values():
        death = person.get('death') or {}
        if str(death.get('cause') or '').upper() == 'DRAIN_BLOOD':
            from fortress_story import label
            drained.append((death.get('year', 0), death.get('tick', 0), label(person)))
    if drained:
        drained.sort()
        rows.append({'thread': 'bloodless', 'heading': 'Found drained of blood',
                     'summary': '%d citizen%s found dead with the blood gone from them; no one has seen who or what did it.' % (
                         len(drained), '' if len(drained) == 1 else 's'),
                     'the_dead': ['%s (%s)' % (name, game_date(y, t)) for y, t, name in drained],
                     'last': game_date(*drained[-1][:2])})
    beasts = (read(directory / 'beasts.json') or {}).get('known') or {}
    for key, entry in sorted(beasts.items(), key=lambda kv: ((kv[1].get('first_seen') or {}).get('year') or 0,
                                                              (kv[1].get('first_seen') or {}).get('tick') or 0)):
        words = beast_words(entry)
        if entry.get('name'):  # The record's own word on whom it killed: deaths that name it.
            from fortress_story import label
            killed = [label(p) for p in (saga_data.get('cast') or {}).values()
                      if entry['name'] in str((p.get('death') or {}).get('killer') or '')]
            words['citizens_it_killed'] = killed or words['citizens_it_killed']
        rows.append({'thread': 'beast-' + key, 'heading': words['name'], 'summary': '%s, came %s; %s.' % (
            words['what'][0].upper() + words['what'][1:], words['came'], words['now']),
            'status': entry.get('status'), 'citizens_it_killed': words['citizens_it_killed']})
    return rows


# ---------- grave tidings: a story of their own ----------

def tidings_facts(controller, snapshot, moment=None, beast=None):
    saga = controller.saga
    from fortress_story import distinct
    facts = {'date': game_date(snapshot['year'], snapshot['tick']), 'fortress_name': saga.data.get('fort_name'),
             'citizens': snapshot.get('citizens'), 'shadows_over_the_hold': shadows(controller.loop.directory, saga.data)}
    try:  # The hold's leader writes the tidings too.
        from fortress_overseer import facts as overseer_facts
        facts.update({k: v for k, v in overseer_facts(controller, 'tidings').items() if k == 'the_overseer'})
    except Exception:
        pass
    if moment:
        earlier = [m for m in moments(saga.data['beats']) if m['key'] == moment['key'] and m['first'] < moment['first']]
        facts.update({'what_kind_of_moment': moment['heading'], 'when': moment['date'],
                      'what_the_record_says': distinct(moment['lines']),
                      'how_many_reports': moment['count'],
                      'earlier_moments_like_this': [m['date'] for m in earlier][-6:],
                      'people_involved': [p for p in (saga.profile(u) for u in moment['who'][:6]) if p]})
        if moment['key'] == 'bloodless':
            facts['this_is_the_body_number'] = len(earlier) + 1
    if beast:
        words = beast_words(beast)
        facts.update({'what_kind_of_moment': 'What became of %s' % words['name'], 'the_creature': words,
                      'how_it_went': [c['date'] + ': ' + c['status'] for c in beast.get('changes') or []]})
    return json.loads(json.dumps(scrub(facts), default=str))


def step(controller, snapshot):
    """Queue grave tidings for new grave moments and for a beast's fate. Claude writes
    them (the scribe); without the scribe the ordinary dispatch tells the moment."""
    scribe = getattr(controller, 'scribe', None)
    if scribe is None:
        return None
    lore = controller.a.setdefault('lore', {})
    state = lore.setdefault('grave', {})
    beats = controller.saga.data['beats']
    if 'told_through' not in state:  # First run: start from now; older moments were told by hand.
        state['told_through'] = beats[-1]['n'] if beats else 0
        state['told'] = {}
        return None
    asked = []
    # A moment still unfolding (cries of one ambush) waits until it has been quiet a while.
    now = snapshot['year'] * YEAR + snapshot['tick']
    # Each moment is asked for once, when it has gone quiet. One still unfolding (a run of
    # killings, the cries of one ambush) waits, and never holds up the moments after it.
    done = state.setdefault('asked', [])
    for moment in moments([b for b in beats if b['n'] > state.get('told_through', 0)]):
        if moment['id'] in done:
            continue
        if now - moment['last'] < GROUP.get(moment['key'], GROUP_TICKS) and moment['key'] != 'bloodless':
            continue
        if scribe.request(moment['id'], 'tidings', tidings_facts(controller, snapshot, moment=moment),
                          {'year': moment['year'], 'tick': moment['tick'], 'date': moment['date'], 'grave': moment['key'],
                           'heading': moment['heading']}, about=moment['heading']):
            asked.append(moment['id'])
        done.append(moment['id'])
    state['asked'] = done[-300:]
    told = state.setdefault('told', {})
    for key, entry in ((read(controller.loop.directory / 'beasts.json') or {}).get('known') or {}).items():
        status, previous = entry.get('status'), told.get(key)
        seen = entry.get('last_seen') or {}
        gone_for = now - ((seen.get('year') or 0) * YEAR + (seen.get('tick') or 0)) if seen else 0
        if previous is None:  # Its coming is told by the moment of its arrival.
            told[key] = 'slain' if status == 'slain' else 'here'
            continue
        if status == 'slain' and previous != 'slain':
            fate = 'slain'
        elif status == 'unseen' and seen and previous == 'here' and gone_for >= YEAR // 4:
            fate = 'gone'  # Out of sight a whole season: the hold wonders where it went.
        elif status == 'in sight' and previous == 'gone':
            fate = 'returned'
        else:
            continue
        told[key] = 'here' if fate == 'returned' else fate
        heading = {'slain': 'The end of %s', 'gone': 'Where did %s go?', 'returned': '%s returns'}[fate] % (
            entry.get('name') or 'the beast')
        job_id = 'tidings-beast-%s-%s-%d-%06d' % (key, fate, snapshot['year'], snapshot['tick'])
        if scribe.request(job_id, 'tidings', tidings_facts(controller, snapshot, beast=entry),
                          {'year': snapshot['year'], 'tick': snapshot['tick'],
                           'date': game_date(snapshot['year'], snapshot['tick']),
                           'grave': 'titan' if entry.get('kind') == 'titan' else 'beast', 'heading': heading},
                          about=entry.get('name')):
            asked.append(job_id)
    # A mask falls: the fort has found out who someone really was (fortress_masks, revelations.json).
    try:
        import fortress_masks
        unmasked = state.setdefault('unmasked', None)
        found = fortress_masks.revealed(controller.loop.directory)
        if unmasked is None:  # First run: what was known before is not news.
            state['unmasked'] = sorted(found)
        else:
            for key, row in found.items():
                if key in unmasked:
                    continue
                unmasked.append(key)
                job_id = 'tidings-revelation-%s-%d-%06d' % (key, snapshot['year'], snapshot['tick'])
                facts = tidings_facts(controller, snapshot)
                deeds = [game_date(b.get('year', 0), b.get('tick', 0)) + ': ' + b['text'] for b in beats
                         if row.get('shown') and row['shown'] in str(b.get('text') or '')][-8:]
                facts.update({'what_kind_of_moment': 'A mask falls: the hold has found out who someone really was',
                              'who': row.get('own'), 'known_to_us_until_now_as': row.get('shown'),
                              'the_trade_they_claimed': row.get('cover'), 'what_they_really_are': row.get('role_words'),
                              'how_the_hold_found_out': row.get('how'), 'when': row.get('date'),
                              'name_them_like_this': fortress_masks.known_as(row),
                              'what_the_record_says_of_them_under_the_old_name': deeds})
                if scribe.request(job_id, 'tidings', facts, {'year': snapshot['year'], 'tick': snapshot['tick'],
                                                            'date': row.get('date') or game_date(snapshot['year'], snapshot['tick']),
                                                            'grave': 'revelation', 'heading': 'A mask falls'},
                                  about=row.get('own')):
                    asked.append(job_id)
    except Exception as exc:
        controller.loop.event('revelation_failed', error=str(exc)[:200])
    for job_id in asked:
        controller.loop.event('story_requested', story=job_id, story_kind='tidings')
    return ('Grave tidings asked for: %s.' % ', '.join(asked)) if asked else None


def commit(controller, record, text):
    """A written grave tiding goes into the diary (as kind 'tidings') and the dispatches."""
    job = record.get('job') or {}
    lines = text.strip().splitlines()
    title = lines[0].strip().strip('#').strip() if len(lines) > 1 else job.get('heading')
    body = '\n'.join(lines[1:]).strip() if len(lines) > 1 else text.strip()
    entry = {'year': job.get('year'), 'tick': job.get('tick'), 'date': job.get('date'), 'written_at': time.time(),
             'kind': 'tidings', 'author': ((record.get('facts') or {}).get('the_overseer') or {}).get('name') or 'The overseer',
             'grave': job.get('grave'), 'heading': job.get('heading'), 'title': title,
             'text': body, 'events': []}
    with controller.diary.path.open('a', encoding='utf-8') as handle:
        handle.write(json.dumps(entry) + '\n')
    for name in ('diary.md', 'dispatches.md'):
        with (controller.diary.directory / name).open('a', encoding='utf-8') as handle:
            handle.write('## %s, %s: %s\n\n%s\n\n' % (entry['date'], entry['heading'], title, body))
    return entry
