"""Only what the dwarves know (owner, 2026-12-08 23:49): "make it so that we only know what the
dwarves know, and when they find out new important story beats like this person was a spy/agent,
vampire, bandit or outlaw, these can become big revelations. At that point we should be talking
about them like Name LastName who was previously known to us as Name Last Name the job title".

In Dwarf Fortress anyone may wear a false identity: a vampire among the citizens hides its curse
under another name, spies and agents of villains, bandits and necromancers visit under false
names and false trades. The fort knows only the name it is shown.

<fort>/revelations.json, kept by the live-page syncer from identity_observe.lua and
justice_observe.lua (both read-only), holds:
  masks:    {unit id: {own, shown, kind (HidingCurse/FalseIdentity), cover, citizen, seen}}
  revealed: {unit id: {own, shown, role, how, year, tick, date, cover}}
A mask stays on (fortress_grave.masked() writes the shown name everywhere) until the fort itself
learns the truth:
  - the game drops the false identity while the creature is still here (it was found out);
  - the fort's justice accuses them of blood drinking (a vampire), espionage, treason or bribery
    (an agent), theft or robbery under a false name (a bandit or outlaw), or of a murder whose
    victim was found drained of blood (a vampire);
  - a game report or announcement says so in plain words (a confession, "is a vampire", ...).
Then the revelation is a grave moment of its own (fortress_grave.step asks for the tidings) and
from then on the stories say "Own Name, who was known to us as Shown Name the cover".
Nothing here is ever told from the game's hidden truth alone: the `criminal` of a crime is the
game's secret; only the `accused` is what the fort believes.
"""
import json
import re
import time
from pathlib import Path

MONTHS = ('Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena', 'Limestone', 'Sandstone', 'Timber',
          'Moonstone', 'Opal', 'Obsidian')
ROLE_WORDS = {'vampire': 'a vampire', 'agent': 'a spy, an agent sent against the hold', 'outlaw': 'a bandit and outlaw',
              'necromancer': 'a necromancer', 'werebeast': 'a werebeast', 'impostor': 'not who they claimed to be'}
CRIME_ROLE = {'BloodDrinking': 'vampire', 'Espionage': 'agent', 'Treason': 'agent', 'Bribery': 'agent',
              'Theft': 'outlaw', 'Robbery': 'outlaw', 'AttemptedTheft': 'outlaw'}
CONFESS = re.compile(r'confess|is a vampire|was a vampire|true identity|unmasked|revealed to be|is really|'
                     r'a spy\b|an agent of|is a necromancer|is a werebeast|bloodsucker', re.I)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return default


def game_date(year, tick):
    if year is None or tick is None or tick < 0:
        return None
    return '%d %s, year %d' % (int(tick) % 33600 // 1200 + 1, MONTHS[min(11, int(tick) // 33600)], int(year))


def cover_words(cover):
    return str(cover or '').replace('_', ' ').lower() if cover and cover != 'NONE' else None


def named_in(mask, text):
    """0.100.435: is this mask the one spoken of? The guard's report leaves out the nickname, so the second drinker of blood at
    Hallcages confessed to a false name as 'Mebzuth Enorubbul' and nobody saw that it was Mebzuth Enorubbul "Bluevaults"."""
    bare = lambda n: re.sub(r'\s*"[^"]*"', '', str(n or '')).strip()
    return any(n and n in text for n in (mask.get('shown'), mask.get('own'), bare(mask.get('shown')), bare(mask.get('own'))))


def role_of(mask, readable=''):
    """What the mask hid, as far as its kind and the shown title tell it."""
    text = str(readable or '').lower()
    if mask.get('kind') == 'HidingCurse':
        return 'vampire'
    if 'necromancer' in text:
        return 'necromancer'
    if re.search(r'\bwere\w+', text):
        return 'werebeast'
    return 'impostor'


def update(directory, identities=None, justice=None, beats=None, now=None):
    """Fold the latest readings into <fort>/revelations.json; returns the new revelations."""
    directory = Path(directory)
    path = directory / 'revelations.json'
    data = read_json(path, {}) or {}
    masks = data.setdefault('masks', {})
    revealed = data.setdefault('revealed', {})
    current = {}
    if identities and identities.get('status') == 'observed':
        for row in identities.get('masked') or []:
            key = str(row.get('id'))
            own, shown = (row.get('own') or '').strip(), (row.get('shown') or '').strip()
            if not own or not shown or own == shown:
                continue
            ident = row.get('identity') or {}
            current[key] = row
            entry = masks.setdefault(key, {'first_seen': [identities.get('year'), identities.get('tick')]})
            entry.update({'own': own, 'shown': shown, 'kind': ident.get('kind'), 'cover': cover_words(ident.get('profession')),
                          'citizen': row.get('citizen'), 'readable': row.get('readable'),
                          'last_seen': [identities.get('year'), identities.get('tick')]})
            entry['role'] = role_of(entry, row.get('readable'))
    fresh = []

    def reveal(key, role, how, year, tick):
        if key in revealed or key not in masks:
            return
        m = masks[key]
        revealed[key] = {'own': m['own'], 'shown': m['shown'], 'cover': m.get('cover'), 'citizen': m.get('citizen'),
                         'role': role, 'role_words': ROLE_WORDS.get(role, role), 'how': how, 'year': year, 'tick': tick,
                         'date': game_date(year, tick), 'at': now or time.time()}
        fresh.append(key)

    # 1. The fort's justice accuses one of them.
    drained = set()
    if justice and justice.get('status') == 'observed':
        for c in justice.get('crimes') or []:
            if c.get('kind') == 'Murder' and c.get('victim') is not None:
                drained.add(c.get('victim'))
        saga = read_json(directory / 'saga.json', {}) or {}
        bloodless = {int(k) for k, p in (saga.get('cast') or {}).items()
                     if str((p.get('death') or {}).get('cause') or '').upper() == 'DRAIN_BLOOD'}
        for c in justice.get('crimes') or []:
            key = str(c.get('accused'))
            if key not in masks or c.get('accused') in (None, -1):
                continue
            kind = c.get('kind')
            year = c.get('discovered_year') if (c.get('discovered_year') or -1) >= 0 else justice.get('year')
            tick = c.get('discovered_tick') if (c.get('discovered_tick') or -1) >= 0 else justice.get('tick')
            if kind in CRIME_ROLE:
                role = CRIME_ROLE[kind]
                if role == 'outlaw' and masks[key].get('kind') != 'FalseIdentity':
                    continue
                reveal(key, role if masks[key].get('kind') != 'HidingCurse' or role == 'vampire' else 'vampire',
                       'accused by the fort of %s' % re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', kind).lower(), year, tick)
            elif kind == 'Murder' and c.get('victim') in bloodless:
                reveal(key, 'vampire', 'accused by the fort of the killing of a dwarf found drained of blood', year, tick)
    # 2. The game dropped the false identity while they are still here.
    if identities and identities.get('status') == 'observed':
        present = {str(u) for u in identities.get('present') or []}
        for key, m in masks.items():
            if key not in current and key in present and key not in revealed:
                reveal(key, m.get('role') or 'impostor', 'the false name fell away', identities.get('year'), identities.get('tick'))
    # 3. The game said so in plain words.
    for b in beats or []:
        text = str(b.get('text') or '')
        if b.get('kind') not in ('report', 'announcement', 'threat') or not CONFESS.search(text):
            continue
        for key, m in masks.items():
            if key not in revealed and named_in(m, text):
                role = 'vampire' if re.search(r'vampire|blood', text, re.I) else (
                    'agent' if re.search(r'spy|agent|treason', text, re.I) else m.get('role') or 'impostor')
                reveal(key, role, 'the record says so: ' + text[:200], b.get('year'), b.get('tick'))
    # 4. The guard questioned them and they gave themselves away (the harness's interrogation reports).
    try:
        path_h = directory / 'history.jsonl'
        with open(path_h, 'rb') as f:
            f.seek(max(0, path_h.stat().st_size - 3_000_000))
            tail = f.read().decode('utf-8', 'replace').splitlines()[1:]
        for line in tail:
            if '"interrogation_report"' not in line:
                continue
            r = json.loads(line)
            confessed = ' '.join(str(c) for c in r.get('confessed_crimes') or []).lower()
            if not (r.get('identities') or confessed):
                continue
            subject = str(r.get('subject') or '')
            for key, m in masks.items():
                if key in revealed or not subject or not named_in(m, subject):
                    continue
                role = ('vampire' if 'blood' in confessed else 'agent' if re.search(r'espionage|treason|brib', confessed)
                        else 'outlaw' if re.search(r'theft|robbery', confessed) else m.get('role') or 'impostor')
                reveal(key, role, 'questioned by %s and confessed' % (r.get('officer') or 'the guard'),
                       r.get('year') or (identities or {}).get('year'), r.get('tick') or (identities or {}).get('tick'))
    except (OSError, ValueError):
        pass
    data['updated'] = now or time.time()
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    temp.replace(path)
    return fresh


def known_as(row):
    """'Own Name, who was known to us as Shown Name the cover'."""
    cover = (' the ' + row['cover']) if row.get('cover') else ''
    return '%s, who was known to us as %s%s' % (row['own'], row['shown'], cover)


def revealed(directory):
    return (read_json(Path(directory) / 'revelations.json', {}) or {}).get('revealed') or {}


def all_masks(root):
    """{own: shown} for every mask not yet revealed, and {shown: row} for the revealed, in every fort."""
    hidden, unmasked = {}, {}
    for f in sorted(__import__('fortress_paths').glob2(Path(root), '*-progress/revelations.json')):
        data = read_json(f, {}) or {}
        gone = data.get('revealed') or {}
        for key, m in (data.get('masks') or {}).items():
            if key in gone:
                unmasked[m['shown']] = gone[key]
            elif m.get('own') and m.get('shown'):
                hidden[m['own']] = m['shown']
    return hidden, unmasked
