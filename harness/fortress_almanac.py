"""More about the fort on the charts page: what its dwarves need, feel and love, its larders, rooms, infirmary,
fighters, migrants, footsteps, days, families and weather (owner, 2026-12-20: "Build all of it except for crops by
plot, for that just show crop amounts by type"; 2026-12-21: the page tells the reader what they are seeing).

Three read-only observers feed it, run by the live-page syncer (`tick`, from fortress_live.watch):
  steps_observe.lua   every 2 minutes -> <fort>/steps.json   where each dwarf stands and what they are at (the
                                                             footsteps map, how the days are spent) and the air
                                                             over the hold (the weather calendar)
  battle_observe.lua  every 3 minutes -> <fort>/battles.json the game's combat reports, gathered into battles
  survey_observe.lua  every 30 minutes -> <fort>/survey.json needs, thoughts, fighters, famous weapons, wounds and
                                         <fort>/survey-series.jsonl  treatments, rooms, stores and crops, and
                                         <fort>/origins.json         where the migrants lived before
The family tree, the migrant waves and what the dwarves love come from the saga's cast (cast_observe.lua).

`inject(page, directory, name)` puts the sections on the charts page, `write_battles` writes the Battles page,
`person` adds a dwarf's treatments, lost parts, room and old home to their page, and `writer_facts` gives the
storytellers the hold's longings and its latest battle.

Fair play, as everywhere: only what the dwarves know. A dwarf going by another name gives no kills or old home of
their own (the observer skips them); a death by drained blood names no killer and lines about drained blood are
left out of the battle reports; every page goes through fortress_grave.public, which keeps masks on.
Floors are named by the Elevation the player sees (owner, 2026-12-20 13:13): z + region_z - 100.
"""
import json
import re
import time
from pathlib import Path

YEAR, SEASON, MONTH, DAY = 403200, 100800, 33600, 1200
SEASONS = ('spring', 'summer', 'autumn', 'winter')
MONTHS = ('Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena', 'Limestone', 'Sandstone', 'Timber',
          'Moonstone', 'Opal', 'Obsidian')
EVERY = (('steps', 120), ('battles', 180), ('survey', 1800))
BATTLE_GAP = 1200        # Ticks (a day) between two reports of one battle, at most.
HIDDEN_LINE = re.compile(r'\b(suck|sucks|sucking|drain|drains|drained)\b', re.I)  # Drained blood is never told.
DEATH_LINE = re.compile(r'struck down|has been killed|is killed|killed by|dies|has died|has bled to death|drowns|'
                        r'is no more|has been slain', re.I)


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


def atomic(path, data):
    path = Path(path)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, separators=(',', ':')),
                    encoding='utf-8')
    temp.replace(path)


def esc(v):
    import html
    return html.escape(str(v if v is not None else ''), quote=True)


def stamp(year, tick):
    return (year or 0) * YEAR + (tick or 0)


def date(year, tick):
    if year is None:
        return ''
    tick = tick or 0
    return '%d %s, year %d' % (tick % MONTH // DAY + 1, MONTHS[min(11, tick // MONTH)], year)


def season_key(year, tick):
    return '%d-%d' % (year, min(3, (tick or 0) // SEASON))


def month_key(year, tick):
    return '%d-%02d' % (year, min(11, (tick or 0) // MONTH))


def month_label(key):
    year, m = key.split('-')
    return '%s %s' % (MONTHS[int(m)], year)


def season_label(key):
    year, s = key.split('-')
    return '%s %s' % (SEASONS[int(s)], year)


# ---------------------------------------------------------------- gathering (the syncer, on the owner's PC)

def tick(fort, stamps, now=None):
    """Run whichever readings are due for the fort being played (fortress_live.Fort)."""
    now = now or time.time()
    for name, every in EVERY:
        if now - stamps.get('survey_' + name, 0) < every:
            continue
        stamps['survey_' + name] = now
        try:
            globals()['gather_' + name](fort)
            stamps[name + '_error'] = None
        except Exception as exc:  # The game may be busy; the next turn tries again.
            stamps[name + '_error'] = ('%s: %s' % (type(exc).__name__, exc))[-300:]


CATEGORIES = [  # How the days are spent: (name, colour).
    ('working the stone', '#7a6d5c'), ('building and making', '#b08a1e'), ('food and farming', '#5d8a3a'),
    ('hauling', '#a2611c'), ('healing and resting', '#c0612b'), ('soldiering', '#a33d5c'),
    ('prayer, study and play', '#6b3fa0'), ('socialising', '#2f7fb8'), ('eating and drinking', '#3a8f8f'),
    ('sleeping', '#4b5a73'), ('idle', '#bbb2a3'), ('other work', '#8c8c8c')]


def category(job):
    """A job type's name (df.job_type), or Idle / Socialize / Soldiering, in one of CATEGORIES."""
    j = job or 'Idle'
    if j == 'Idle':
        return 'idle'
    if j in ('Socialize', 'Talk') or j.startswith('Socialize'):
        return 'socialising'
    if j == 'Sleep':
        return 'sleeping'
    if j.startswith('Eat') or j.startswith('Drink') or j in ('GetProvisions',):
        return 'eating and drinking'
    if re.match(r'(Dig|Carve|Smooth|Detail|Engrave|FellTree)', j):
        return 'working the stone'
    if re.match(r'(Store|Haul|Bring|Pull|Push|Dump|PutItem|Load|Unload|Fill|Empty|PickUp|Release|Move)', j):
        return 'hauling'
    if re.match(r'(Recover|Diagnose|Surgery|Suture|SetBone|DressWound|ApplyCast|Rest|CleanPatient|BringCrutch|'
                r'PlaceInTraction|GiveWater|GiveFood|Seek|Bury|Rescue)', j):
        return 'healing and resting'
    if re.match(r'(Train|Spar|March|Kill|Attack|Hunt|Patrol|Station|Equip|Military|Shoot|Squad)', j) or j == 'Soldiering':
        return 'soldiering'
    if re.match(r'(Pray|Worship|Read|Write|Copy|Research|Ponder|Perform|Play|Music|Dance|Meditat|Teach|Study|Recite)', j):
        return 'prayer, study and play'
    if re.match(r'(Plant|Harvest|Gather|Fish|Milk|Shear|Butcher|Slaughter|Brew|Prepare|Cook|Process|Mill|MakeCheese|'
                r'Extract|Collect|Tame|Train?Animal|Herd|Catch)', j):
        return 'food and farming'
    if re.match(r'(Construct|Build|Make|Forge|Smelt|Weave|Encrust|Cut|Spin|Tan|Dye|Sew|Decorate|Mint|Link|Melt|'
                r'Custom|Assemble|Install|Paint|Glaze|Stud|Bind|Bone|Shell|Ivory|Fire|Repair)', j):
        return 'building and making'
    return 'other work'


def gather_steps(fort):
    found = fort.observe_script(fort.info, 'steps_observe.lua', 'STEPS_RESULT:', timeout=60)
    if found.get('status') != 'observed':
        return
    path = fort.dir / 'steps.json'
    data = read_json(path, {}) or {}
    data.setdefault('heat', {})
    data.setdefault('days', {})
    data.setdefault('weather', [])
    year, tick_ = found.get('year'), found.get('tick') or 0
    data.setdefault('first', [year, tick_])
    ox, oy = (found.get('origin') or [0, 0])[:2]
    data['origin'] = [ox, oy]
    if isinstance(found.get('region_z'), int):
        data['offset'] = found['region_z'] - 100
    heat = data['heat'].setdefault(str(year), {})
    if 'heat_m' not in data:  # Month by month for the playback (owner, 2026-12-20); what came before, in its first month.
        first = data.get('first') or [year, tick_]
        data['heat_m'] = {month_key(*first): json.loads(json.dumps(data['heat'].get(str(first[0])) or {}))}
    month = data['heat_m'].setdefault(month_key(year, tick_), {})
    days = data['days'].setdefault(season_key(year, tick_), {})
    for u in found.get('units') or []:
        x, y, z, what = (list(u) + [None] * 4)[:4]
        if x is None:
            continue
        key = '%d,%d' % (x - ox, y - oy)
        floor = heat.setdefault(str(z), {})
        floor[key] = floor.get(key, 0) + 1
        floor = month.setdefault(str(z), {})
        floor[key] = floor.get(key, 0) + 1
        cat = category(what)
        days[cat] = days.get(cat, 0) + 1
    data['samples'] = data.get('samples', 0) + 1
    last = data['weather'][-1] if data['weather'] else None
    if found.get('temperature') is not None and (not last or stamp(year, tick_) - stamp(last['year'], last['tick']) >= DAY):
        data['weather'].append({'year': year, 'tick': tick_, 'temp': found['temperature'], 'sky': found.get('sky') or {}})
    data['taken'] = time.time()
    atomic(path, data)


def gather_battles(fort):
    path = fort.dir / 'battles.json'
    data = read_json(path, {}) or {}
    battles = data.setdefault('battles', [])
    after = data.get('after')
    found = fort.observe_script(fort.info, 'battle_observe.lua', 'BATTLE_RESULT:',
                                {'after': after if after is not None else -1}, timeout=90)
    if found.get('status') != 'observed':
        return
    add_reports(battles, found.get('reports') or [])
    del battles[:-400]
    data['after'] = max(found.get('newest') or -1, after if after is not None else -1)
    data['taken'] = time.time()
    atomic(path, data)


def add_reports(battles, reports):
    """Gather combat reports (sorted by id) into battles: a report a day or less after the last joins its battle."""
    for r in sorted(reports, key=lambda r: r.get('id') or 0):
        text = (r.get('text') or '').strip()
        if not text or HIDDEN_LINE.search(text):
            continue
        t = stamp(r.get('year'), r.get('tick'))
        last = battles[-1] if battles else None
        if not last or t - stamp(*last['end']) > BATTLE_GAP or t < stamp(*last['start']) - BATTLE_GAP:
            last = {'start': [r.get('year'), r.get('tick')], 'end': [r.get('year'), r.get('tick')], 'z': r.get('z'),
                    'who': [], 'lines': [], 'n': 0, 'deaths': 0}
            battles.append(last)
        last['end'] = [r.get('year'), r.get('tick')]
        last['n'] += 1
        for w in r.get('who') or []:
            if w not in last['who']:
                last['who'].append(w)
        if DEATH_LINE.search(text):
            last['deaths'] += 1
        if len(last['lines']) < 400:
            last['lines'].append(text)
    return battles


def gather_survey(fort):
    origins = read_json(fort.dir / 'origins.json', {}) or {}
    found = fort.observe_script(fort.info, 'survey_observe.lua', 'SURVEY_RESULT:',
                                {'known': [int(h) for h in origins]}, timeout=150)
    if found.get('status') != 'observed':
        return
    for key in ('needs', 'hf', 'origins', 'stores'):
        if found.get(key) == []:
            found[key] = {}
    found['taken'] = time.time()
    if isinstance(found.get('region_z'), int):
        found['offset'] = found['region_z'] - 100
    origins.update(found.pop('origins', {}) or {})
    atomic(fort.dir / 'origins.json', origins)
    atomic(fort.dir / 'survey.json', found)
    row = {'year': found.get('year'), 'tick': found.get('tick'), 'dwarves': found.get('dwarves'),
           'needs': {k: v.get('unmet', 0) for k, v in (found.get('needs') or {}).items()},
           'stores': {g: sum(v.values()) for g, v in (found.get('stores') or {}).items()},
           'crops': (found.get('stores') or {}).get('crops') or {}}
    with open(fort.dir / 'survey-series.jsonl', 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')


# ---------------------------------------------------------------- reading

def cast(directory):
    return ((read_json(Path(directory) / 'saga.json', {}) or {}).get('cast') or {})


def offset(directory):
    """z + offset = the Elevation the player sees, from the newest reading that has it."""
    for name in ('steps.json', 'survey.json', 'stack.json'):
        v = (read_json(Path(directory) / name, {}) or {}).get('offset')
        if isinstance(v, int):
            return v
    try:
        import fortress_rules
        return fortress_rules.ELEVATION_OFFSET
    except Exception:
        return None


def floor_name(z, off):
    return ('Elevation %d' % (z + off)) if off is not None and z is not None else 'level %s' % z


def who(people, unit_id):
    c = people.get(str(unit_id)) or {}
    return c.get('name') or 'a dwarf'


def dwarf_link(directory, people, unit_id):
    name = who(people, unit_id)
    try:
        import fortress_legends
        return fortress_legends.dwarf_link(Path(directory).name, unit_id, name)
    except Exception:
        return esc(name)


def plain(caption):
    """The game's thought caption, with its placeholders put plainly."""
    text = re.sub(r'\[quality\]\s*', '', caption or '')
    text = re.sub(r'\[([a-z ]+)\]', lambda m: {'building': 'building', 'item': 'thing', 'creature': 'creature',
                                                 'person': 'someone', 'place': 'place'}.get(m.group(1), m.group(1)), text)
    return re.sub(r'\s+', ' ', text).strip()


NEED_WORDS = {
    'Socialize': 'company', 'DrinkAlcohol': 'a drink', 'PrayOrMeditate': 'prayer', 'StayOccupied': 'something to do',
    'BeCreative': 'making something', 'Excitement': 'excitement', 'LearnSomething': 'learning', 'BeWithFamily': 'family',
    'BeWithFriends': 'friends', 'HearEloquence': 'eloquence', 'UpholdTradition': 'tradition',
    'SelfExamination': 'reflection', 'MakeMerry': 'merriment', 'CraftObject': 'crafting', 'MartialTraining': 'martial training',
    'PracticeSkill': 'practising a skill', 'TakeItEasy': 'rest', 'MakeRomance': 'romance', 'SeeAnimal': 'animals',
    'SeeGreatBeast': 'a great beast', 'AcquireObject': 'something new of their own', 'EatGoodMeal': 'a good meal',
    'Fight': 'a fight', 'CauseTrouble': 'mischief', 'Argue': 'an argument', 'BeExtravagant': 'extravagance',
    'Wander': 'wandering', 'HelpSomebody': 'helping someone', 'ThinkAbstractly': 'deep thought', 'AdmireArt': 'art'}

TREATMENTS = {'RecoverWounded': 'carried to bed', 'DiagnosePatient': 'diagnosed', 'Surgery': 'surgery',
              'SetBone': 'bones set', 'Suture': 'stitched', 'DressWound': 'wounds dressed', 'ApplyCast': 'put in a cast',
              'CleanPatient': 'washed', 'BringCrutch': 'given a crutch', 'PlaceInTraction': 'put in traction',
              'GiveWater': 'given water', 'GiveFood': 'fed'}

ROOM_WORDS = {'Bedroom': 'bedrooms', 'DiningHall': 'dining halls', 'Office': 'offices', 'Tomb': 'tombs',
              'Dormitory': 'dormitories', 'Barracks': 'barracks', 'MeetingHall': 'meeting halls', 'TEMPLE': 'temples',
              'INN_TAVERN': 'taverns', 'LIBRARY': 'libraries', 'HOSPITAL': 'hospitals', 'GUILDHALL': 'guildhalls'}


def human(name):
    return re.sub(r'([a-z])([A-Z])', r'\1 \2', name or '').replace('_', ' ').lower()


def section(sid, title, note, body):
    return '<section id="%s" class="survey"><h2>%s</h2>%s%s</section>' % (
        sid, esc(title), '<p class="note">%s</p>' % note if note else '', body)


def svg_bars(groups, series, height=240, stacked=True, pct=False):
    """Vertical bars, stacked when asked: groups [label], series [(name, colour, [value per group])]."""
    if not groups:
        return ''
    import fortress_numbers as N
    W, H, L, R, T, B = 900, height, 44, 12, 12, 34
    totals = [sum(v[i] for _, _, v in series) for i in range(len(groups))] if stacked else \
        [max(v[i] for _, _, v in series) for i in range(len(groups))]
    top = 100 if pct else N.nice(max(totals + [1]))
    gw = (W - L - R) / len(groups)
    bw = max(1.5, min(26, gw - 2))
    y = lambda v: H - B - v / top * (H - T - B)
    svg = ''
    for k in range(5):
        v = top * k / 4
        svg += '<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--line)"/><text x="%d" y="%.1f" text-anchor="end" font-size="11" fill="var(--muted)">%g%s</text>' % (
            L, W - R, y(v), y(v), L - 6, y(v) + 4, v, '%' if pct else '')
    every = max(1, len(groups) // 12)
    for gi, label in enumerate(groups):
        x0 = L + gi * gw + (gw - bw) / 2
        base = 0
        whole = totals[gi] or 1
        for name, colour, values in series:
            v = values[gi]
            if not v:
                continue
            h = v * 100.0 / whole if pct else v
            svg += '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"><title>%s, %s: %s%s</title></rect>' % (
                x0, y(base + h), bw, max(0.5, y(base) - y(base + h)), colour, esc(label), esc(name),
                ('%.0f%%' % h) if pct else v, '' if pct else '')
            base += h if stacked else 0
        if gi % every == 0:
            svg += '<text x="%.1f" y="%d" text-anchor="middle" font-size="10" fill="var(--muted)">%s</text>' % (
                L + gi * gw + gw / 2, H - 12, esc(label))
    key = ''.join('<span><i style="background:%s"></i>%s</span>' % (c, esc(n)) for n, c, _ in series)
    return '<svg viewBox="0 0 %d %d">%s</svg><div class="ckey">%s</div>' % (W, H, svg, key)


def hbars(rows, colour, unit=''):
    """[(label, value, title)] as a simple horizontal bar list."""
    if not rows:
        return ''
    top = max(v for _, v, _ in rows) or 1
    return '<div class="hbars">%s</div>' % ''.join(
        '<div class="hb"><span class="hl" title="%s">%s</span><span class="hv"><span class="tr"><i style="width:%.1f%%;background:%s"></i></span>'
        '<b>%s%s</b></span></div>' % (esc(t or l), esc(l), v * 100.0 / top, colour, format(v, ','), unit) for l, v, t in rows)


# ---------------------------------------------------------------- the sections

def needs_section(directory):
    s = read_json(Path(directory) / 'survey.json', {}) or {}
    needs = s.get('needs') or {}
    if not needs:
        return ''
    rows = sorted(needs.items(), key=lambda kv: (-kv[1].get('unmet', 0), kv[0]))
    rows = [r for r in rows if r[1].get('unmet')][:14]
    import fortress_numbers as N
    chart = N.stacked([NEED_WORDS.get(k, human(k)) for k, _ in rows],
                      [('Badly missed', '#a33d5c', [v.get('badly', 0) for _, v in rows]),
                       ('Missed', '#d9a441', [v.get('unmet', 0) - v.get('badly', 0) for _, v in rows])],
                      'What they go without', 'Dwarves who have gone without each thing long enough to be distracted '
                      'by it, of %d. "Badly" is long enough that their mind wanders far.' % (s.get('dwarves') or 0))
    series = read_jsonl(Path(directory) / 'survey-series.jsonl')
    top = [k for k, _ in rows[:5]]
    colours = ['#a33d5c', '#2f7fb8', '#5d8a3a', '#b08a1e', '#6b3fa0']
    over = N.lines([(NEED_WORDS.get(k, human(k)), colours[i], [(r['year'] + r['tick'] / YEAR, r['needs'].get(k, 0))
                                                               for r in series if r.get('needs')])
                    for i, k in enumerate(top)], 'The five most missed, over time', 'Dwarves going without each.')
    return section('longings', 'What the hold longs for', 'How many of the hold\'s dwarves go without each thing they '
                   'need, read on %s. The longer the bar, the more of them are distracted by missing it: more of it '
                   'would make the hold happier.' %
                   esc(date(s.get('year'), s.get('tick'))), '<div class="cgrid">%s%s</div>' % (chart, over))


def thoughts_section(directory):
    s = read_json(Path(directory) / 'survey.json', {}) or {}
    thoughts = s.get('thoughts') or []
    if not thoughts:
        return ''
    def rows(bad):
        picked = sorted([t for t in thoughts if bool(t.get('bad')) == bad], key=lambda t: (-t.get('dwarves', 0), t.get('caption')))[:12]
        return [((human(t.get('feeling') or '').capitalize() + ' ' + plain(t.get('caption'))).strip(), t.get('dwarves', 0),
                 '%d dwarves, %d times' % (t.get('dwarves', 0), t.get('times', 0))) for t in picked]
    body = ('<div class="cgrid"><div class="cchart"><h4>What eased them</h4>%s</div>'
            '<div class="cchart"><h4>What weighed on them</h4>%s</div></div>') % (hbars(rows(False), '#5d8a3a', ' dwarves'),
                                                                              hbars(rows(True), '#a33d5c', ' dwarves'))
    return section('thoughts', 'What eased them, what weighed on them', 'The feelings of the last season, by how many '
                   'dwarves had them. Stress rises and falls with these alone, so this is why the hold feels as it does.',
                   body)


LOVE_KINDS = [('LikeMaterial', 'Materials'), ('LikeFood', 'Food and drink'), ('LikeCreature', 'Creatures'),
              ('LikeItem', 'Things'), ('LikePlant', 'Plants'), ('LikeTree', 'Trees'), ('LikeColor', 'Colours'),
              ('LikeShape', 'Shapes'), ('LikePoeticForm', 'Poetry'), ('LikeMusicalForm', 'Music'),
              ('LikeDanceForm', 'Dances'), ('HateCreature', 'Hated creatures')]


def loves_section(directory):
    living = [c for c in cast(directory).values() if c.get('alive', True)]
    counts = {}
    for c in living:
        for like in c.get('likes') or []:
            kind, what = like.get('kind'), like.get('what')
            if kind and what:
                counts.setdefault(kind, {})
                counts[kind][what] = counts[kind].get(what, 0) + 1
    if not counts:
        return ''
    out = ''
    for kind, label in LOVE_KINDS:
        rows = sorted((counts.get(kind) or {}).items(), key=lambda kv: (-kv[1], kv[0]))[:10]
        if rows:
            out += '<div class="loves"><h4>%s</h4><p>%s</p></div>' % (esc(label), ' '.join(
                '<span class="chip">%s <b>&times;%d</b></span>' % (esc(w), n) for w, n in rows))
    return section('loves', 'What the hold loves', 'What the living dwarves like, by how many of them like it. '
                   'Rooms, goods and food made of these please the most dwarves.', out)


STORE_COLOURS = {'drink': '#6b3fa0', 'crops': '#5d8a3a', 'fruit and leaves': '#8db36a', 'meals': '#b08a1e',
                 'meat': '#a33d5c', 'fish': '#2f7fb8', 'eggs': '#d9a441', 'cheese': '#e0c36a',
                 'flour and sugar': '#c9b48a', 'seeds': '#7a6d5c'}


def stores_section(directory):
    s = read_json(Path(directory) / 'survey.json', {}) or {}
    stores = s.get('stores') or {}
    if not stores:
        return ''
    groups = sorted(stores, key=lambda g: -sum(stores[g].values()))
    totals = hbars([(g, sum(stores[g].values()), None) for g in groups], '#b08a1e')
    crops = sorted((stores.get('crops') or {}).items(), key=lambda kv: -kv[1])
    crop_bars = hbars([(k, v, None) for k, v in crops[:16]], '#5d8a3a')
    drinks = sorted((stores.get('drink') or {}).items(), key=lambda kv: -kv[1])
    drink_bars = hbars([(k, v, None) for k, v in drinks[:12]], '#6b3fa0')
    import fortress_numbers as N
    series = [r for r in read_jsonl(Path(directory) / 'survey-series.jsonl') if r.get('stores')]
    over = N.lines([(g, STORE_COLOURS.get(g, '#888'), [(r['year'] + r['tick'] / YEAR, r['stores'].get(g, 0)) for r in series])
                    for g in groups[:6]], 'Stores over time', 'Units of each kind in the hold.')
    return section('stores', 'The larders', 'What the hold has in store on %s: its food and drink by kind, its crops '
                   'by kind, and how the stores have risen and fallen.' %
                   esc(date(s.get('year'), s.get('tick'))),
                   '<div class="cgrid"><div class="cchart"><h4>Food and drink by kind</h4>%s</div>'
                   '<div class="cchart"><h4>Crops by kind</h4>%s</div><div class="cchart"><h4>Drinks</h4>%s</div>%s</div>' % (
                       totals, crop_bars or '<p class="meta">No crops in store.</p>', drink_bars, over))


def rooms_section(directory):
    s = read_json(Path(directory) / 'survey.json', {}) or {}
    rooms = s.get('rooms') or []
    if not rooms:
        return ''
    people, off = cast(directory), offset(directory)
    kinds = {}
    for r in rooms:
        kinds.setdefault(r.get('kind'), []).append(r)
    table = ''
    for kind, rs in sorted(kinds.items(), key=lambda kv: -len(kv[1])):
        values = sorted(r.get('value', 0) for r in rs)
        table += '<tr><td>%s</td><td>%d</td><td>%s</td><td>%s</td><td>%d</td></tr>' % (
            esc(ROOM_WORDS.get(kind, human(kind))), len(rs), format(values[len(values) // 2], ','), format(values[-1], ','),
            sum(1 for r in rs if r.get('engraved')))
    finest = sorted(rooms, key=lambda r: -r.get('value', 0))[:12]
    best = ''.join('<li><b>%s</b>%s%s, %s: worth about %s&#9788;, %d tiles, %d engravings</li>' % (
        esc(r.get('name') or ROOM_WORDS.get(r.get('kind'), human(r.get('kind'))).rstrip('s')),
        ' of ' if r.get('owner') else '', dwarf_link(directory, people, r['owner']) if r.get('owner') else '',
        esc(floor_name(r.get('z'), off)), format(r.get('value', 0), ','), r.get('tiles', 0), r.get('engraved', 0)) for r in finest)
    bands = [(0, 1, 'nothing'), (1, 100, 'under 100'), (100, 500, '100-500'), (500, 1500, '500-1,500'),
             (1500, 5000, '1,500-5,000'), (5000, 20000, '5,000-20,000'), (20000, 10 ** 12, '20,000 and up')]
    beds = [r.get('value', 0) for r in kinds.get('Bedroom') or []]
    hist = svg_bars([b[2] for b in bands], [('Bedrooms', '#6b4fa3', [sum(1 for v in beds if b[0] <= v < b[1]) for b in bands])],
                    height=200) if beds else ''
    return section('rooms', 'Rooms and what they are worth', 'Every bedroom, hall, office and tomb of the hold, how '
                   'many there are and what they are worth, and the finest of them. Worth here is rough: the furniture in the room and the engravings on its tiles, in the game\'s coin.',
                   '<table class="cmp"><tr><th>Rooms</th><th>How many</th><th>Middle worth</th><th>Finest</th>'
                   '<th>Engraved</th></tr>%s</table><div class="cgrid"><div class="cchart"><h4>The finest rooms</h4><ol>%s'
                   '</ol></div>%s</div>' % (table, best, '<div class="cchart"><h4>Bedrooms by worth</h4>%s</div>' % hist if hist else ''))


def infirmary_section(directory):
    s = read_json(Path(directory) / 'survey.json', {}) or {}
    health = s.get('health') or []
    if not health:
        return ''
    people = cast(directory)
    kinds, doctors = {}, {}
    for h in health:
        for op in h.get('ops') or []:
            k = TREATMENTS.get(op.get('job'), human(op.get('job')))
            kinds[k] = kinds.get(k, 0) + 1
            d = op.get('doctor_name') or 'someone'
            doctors[d] = doctors.get(d, 0) + 1
    lost = [h for h in health if h.get('lost')]
    lost_list = ''.join('<li>%s: %s</li>' % (dwarf_link(directory, people, h['id']), esc('; '.join(sorted(set(h['lost'])))))
                        for h in sorted(lost, key=lambda h: -len(h['lost']))[:30])
    wounded = sum(1 for h in health if h.get('wounds'))
    return section('infirmary', 'The infirmary', 'Every treatment the living have had, as the game keeps it on their '
                   'health pages, who gave the most care, and what was lost for good. %d dwarves carry wounds now.' % wounded,
                   '<div class="cgrid"><div class="cchart"><h4>Treatments given</h4>%s</div>'
                   '<div class="cchart"><h4>Who gave the most care</h4>%s</div>'
                   '<div class="cchart"><h4>Lost for good</h4>%s</div></div>' % (
                       hbars(sorted(((k, v, None) for k, v in kinds.items()), key=lambda r: -r[1]), '#c0612b'),
                       hbars(sorted(((k, v, None) for k, v in doctors.items()), key=lambda r: -r[1])[:8], '#2f7fb8', ' times'),
                       '<ul>%s</ul>' % lost_list if lost_list else '<p class="meta">Nobody has lost a part.</p>'))


QUALITY = {'-': 'well-crafted', '+': 'finely-crafted', '*': 'superior', '\u2261': 'exceptional', '\u263c': 'masterful'}


def item_name(text):
    """The game's item text without its quality marks: "*iron battle axe*" -> "superior iron battle axe"."""
    t = (text or '').strip().strip('()').strip()
    decorated = t.startswith('XX') or t.startswith('x-') or t.startswith('x')  and t.endswith('x')
    t = re.sub(r'^(XX|x)(.*?)(XX|x)$', r'\2', t).strip() if decorated else t
    words = ''
    if t and t[0] in QUALITY and t[-1] == t[0]:
        words = QUALITY[t[0]] + ' '
        t = t[1:-1].strip()
    return (words + t + (', decorated' if decorated else '')).strip()


def unmask(directory):
    """Own name -> the name the hold knows, for everyone going by another name (identities.json)."""
    masks = (read_json(Path(directory) / 'identities.json', {}) or {}).get('masked') or []
    return {m.get('own'): m.get('shown') for m in masks if m.get('own') and m.get('shown')}


def fighters_section(directory):
    s = read_json(Path(directory) / 'survey.json', {}) or {}
    fighters, weapons = s.get('fighters') or [], s.get('weapons') or []
    if not fighters and not weapons:
        return ''
    people = cast(directory)
    rows = []
    for f in fighters:
        other = sum(o.get('count', 0) for o in f.get('other') or [])
        foes = {}
        for o in f.get('other') or []:
            foes[o['race']] = foes.get(o['race'], 0) + o.get('count', 0)
        for n in f.get('notable') or []:
            foes[n.get('race')] = foes.get(n.get('race'), 0) + 1
        top = ', '.join('%s %d' % (k, v) for k, v in sorted(foes.items(), key=lambda kv: -kv[1])[:4])
        named = '; '.join('%s the %s (%s)' % (n.get('english') or n.get('name'), n.get('race'), n.get('year'))
                          for n in (f.get('notable') or [])[:4])
        rows.append((len(f.get('notable') or []) + other, f, top, named))
    rows.sort(key=lambda r: -r[0])
    table = ''.join('<tr><td>%s</td><td>%d</td><td>%s</td><td>%s</td></tr>' % (
        dwarf_link(directory, people, f['id']), n, esc(top), esc(named)) for n, f, top, named in rows[:20])
    masks = unmask(directory)
    armoury = ''.join('<tr><td>%s</td><td>%d</td><td>%s</td><td>%s</td></tr>' % (
        ('<b>%s</b> <span class="note">%s</span>' % (esc(w.get('english') or w.get('name')), esc(item_name(w.get('what'))))) if w.get('name') else esc(item_name(w.get('what'))),
        w.get('kills', 0), dwarf_link(directory, people, w['holder']) if w.get('holder') else '<span class="note">put away</span>',
        esc(', '.join('%s (%s)' % (masks.get(x.get('name'), x.get('name')), x.get('kills')) for x in (w.get('slayers') or [])[:3])))
        for w in sorted(weapons, key=lambda w: -w.get('kills', 0))[:15])
    return section('fighters', 'The hall of fighters', 'Kills as the game keeps them on each dwarf (named foes and the '
                   'rest), the fort\'s own folk left out, and the weapons and shields with kills of their own. Every fight '
                   'the fort has seen is on the <a href="Dwarf Civilization Battles.html">Battles</a> page.',
                   ('<table class="cmp"><tr><th>Dwarf</th><th>Kills</th><th>Foes</th><th>Named foes</th></tr>%s</table>' % table
                    if table else '') +
                   ('<h3>Famous weapons</h3><table class="cmp"><tr><th>Weapon</th><th>Kills</th><th>Carried by</th>'
                    '<th>Who killed with it</th></tr>%s</table>' % armoury if armoury else ''))


def migrants_section(directory):
    people = cast(directory)
    if not people:
        return ''
    origins = read_json(Path(directory) / 'origins.json', {}) or {}
    hf = (read_json(Path(directory) / 'survey.json', {}) or {}).get('hf') or {}
    firsts = [c.get('first_seen') for c in people.values() if c.get('first_seen')]
    if not firsts:
        return ''
    found_y, found_t = min(firsts)
    founding = season_key(found_y, found_t)
    keys = []
    y, s = found_y, min(3, found_t // SEASON)
    last = max(firsts)
    while (y, s) <= (last[0], min(3, last[1] // SEASON)):
        keys.append('%d-%d' % (y, s))
        s += 1
        if s == 4:
            y, s = y + 1, 0
    where = {}
    for c in people.values():
        if not c.get('first_seen'):
            continue
        o = origins.get(str(hf.get(str(c.get('id'))))) if hf.get(str(c.get('id'))) else None
        age = c.get('age')
        born_here = age is not None and c['first_seen'][0] - (age or 0) >= found_y - 1 and season_key(*c['first_seen']) != founding
        place = (o or {}).get('site') or ('born in the hold' if born_here else 'no hold on record')
        where[str(c.get('id'))] = place
    counts = {}
    for p in where.values():
        counts[p] = counts.get(p, 0) + 1
    named = [p for p, _ in sorted(counts.items(), key=lambda kv: -kv[1]) if p not in ('no hold on record', 'born in the hold')][:6]
    colours = ['#2f7fb8', '#b08a1e', '#5d8a3a', '#a33d5c', '#6b3fa0', '#3a8f8f']
    series = [(p, colours[i], []) for i, p in enumerate(named)] + [('elsewhere', '#8c8c8c', []), ('born in the hold', '#c0612b', []),
                                                                  ('no hold on record', '#cfc6b8', [])]
    index = {name: i for i, (name, _, _) in enumerate(series)}
    for _, _, values in series:
        values.extend([0] * len(keys))
    for c in people.values():
        if not c.get('first_seen'):
            continue
        k = season_key(*c['first_seen'])
        if k not in keys:
            continue
        p = where[str(c.get('id'))]
        series[index.get(p, index['elsewhere'])][2][keys.index(k)] += 1
    series = [s for s in series if any(s[2])]
    chart = svg_bars([season_label(k) for k in keys], series, height=260)
    table = ''.join('<tr><td>%s</td><td>%d</td></tr>' % (esc(p), n) for p, n in sorted(counts.items(), key=lambda kv: -kv[1])[:15])
    return section('migrants', 'Who came, and from where', 'Each season\'s arrivals, by where they lived before the hold '
                   '(the founders came in %s). Most '
                   'migrants come from the realm at large: the world keeps no hold for them.' %
                   esc(season_label(founding)), '<div class="cchart">%s</div><table class="cmp"><tr><th>Came from</th>'
                   '<th>Dwarves</th></tr>%s</table>' % (chart, table))


def footsteps_section(directory):
    """Where the dwarves go (owner, 2026-12-20 17:29: "Default this to 3d view, make it more like a heat map if
    possible. Allow playback through time, similar speed and stuff as others"): every floor walked on, stacked as in
    the 3D fort, a glowing heat map on each, month by month with Play; or one floor seen from above."""
    steps = read_json(Path(directory) / 'steps.json', {}) or {}
    months = steps.get('heat_m') or {}
    if not months and steps.get('heat'):  # Before the months were kept: each year as one step.
        months = {'%s-00' % y: v for y, v in steps['heat'].items()}
    if not months:
        return ''
    stack = read_json(Path(directory) / 'stack.json', {}) or {}
    rows_by_z = {str(l['z']): l['rows'] for l in stack.get('levels') or []}
    off = offset(directory)
    keys = sorted(months)
    floors = {}
    for k in keys:
        for z, tiles in months[k].items():
            floors[z] = floors.get(z, 0) + sum(tiles.values())
    total = sum(floors.values()) or 1
    keep = sorted([z for z, n in sorted(floors.items(), key=lambda kv: -kv[1]) if n >= total * 0.005][:30], key=int)
    data = {'months': keys, 'labels': [month_label(k) if steps.get('heat_m') else 'year ' + k.split('-')[0] for k in keys],
            'floors': [{'z': int(z), 'name': floor_name(int(z), off), 'steps': floors[z]} for z in keep],
            'heat': {k: {z: [[int(t.split(',')[0]), int(t.split(',')[1]), n] for t, n in months[k].get(z, {}).items()]
                         for z in keep if months[k].get(z)} for k in keys},
            'rows': {z: rows_by_z.get(z) for z in keep if rows_by_z.get(z)}}
    return section('footsteps', 'Heatmap: Where the Dwarves spend their time', 'Where every dwarf stood, read every two minutes since %s: '
                   'every floor they walk, stacked as in the 3D fort, glowing where the feet are many, dark where they '
                   'are few: the halls, stairs and workshops that carry the hold\'s life. Play goes through it month by '
                   'month; untick 3D to look down on one floor.' %
                   esc(date(*(steps.get('first') or [None, None])) or 'counting began'),
                   '<div class="steprow"><div class="stepwrap"><canvas id="steps-map" width="900" height="720" '
                   'aria-label="Where the dwarves walk, floor above floor"></canvas><div class="zoomctl">'
                   '<button type="button" id="sp-zin" title="Zoom in" aria-label="Zoom in">+</button>'
                   '<button type="button" id="sp-zout" title="Zoom out" aria-label="Zoom out">&minus;</button>'
                   '<button type="button" id="sp-zfit" title="Fit" aria-label="Fit">&#10530;</button></div></div>'
                   '<div class="stepctl"><label class="chk"><input type="checkbox" id="sp-3d" checked> 3D</label>'
                   '<label id="sp-floorrow">Floor <select id="sp-floor"></select></label>'
                   '<label id="sp-rotrow">Turn <input type="range" id="sp-rot" min="0" max="359" value="35"></label>'
                   '<label id="sp-gaprow">Floor height <input type="range" id="sp-gap" min="2" max="30" value="12"></label>'
                   '<label class="chk" id="sp-spinrow"><input type="checkbox" id="sp-spin"> Spin</label>'
                   '<label class="chk"><input type="checkbox" id="sp-sum" checked> Add up the months before</label>'
                   '<div class="lapse"><label>Through time <input type="range" id="sp-time" min="0" max="0" value="0"> '
                   '<span id="sp-when"></span></label><button type="button" id="sp-play">Play</button>'
                   '<label>Play speed <input type="range" id="sp-pace" min="1" max="10" value="4"></label></div>'
                   '<p class="note" id="sp-info"></p></div></div>'
                   '<p class="heatkey"><span>Seldom</span><em class="heatbar"></em><span>Busy</span></p>'
                   '<script>var STEPS=%s;</script><script>%s</script>' % (json.dumps(data, separators=(',', ':')), STEPS_SCRIPT))


STEPS_SCRIPT = r"""
(function(){
var cv=document.getElementById('steps-map'); if(!cv||!window.STEPS||!STEPS.floors.length) return;
var ctx=cv.getContext('2d'), F=STEPS.floors, M=STEPS.months;
function unrle(r){ return r.replace(/(\D)(\d*)/g,function(m,c,n){ return c.repeat(n?+n:1); }); }
var ROWS={}; Object.keys(STEPS.rows).forEach(function(z){ ROWS[z]=STEPS.rows[z].map(unrle); });
var W=0,H=0; Object.keys(ROWS).forEach(function(z){ H=Math.max(H,ROWS[z].length); W=Math.max(W,(ROWS[z][0]||'').length); });
Object.keys(STEPS.heat).forEach(function(k){ Object.keys(STEPS.heat[k]).forEach(function(z){ STEPS.heat[k][z].forEach(function(p){ W=Math.max(W,p[0]+1); H=Math.max(H,p[1]+1); }); }); });
var WALL={'#':1,'%':1,'=':1,'|':1}, CLEAR={'?':1,' ':1,',':1,'"':1,'T':1,'~':1};  // Grass, shrubs, trees and water: not the fort's plan.
var $=function(id){ return document.getElementById(id); };
var d3=$('sp-3d'), fl=$('sp-floor'), rot=$('sp-rot'), gap=$('sp-gap'), spin=$('sp-spin'), sum=$('sp-sum'), time=$('sp-time'),
    when=$('sp-when'), play=$('sp-play'), pace=$('sp-pace'), info=$('sp-info');
F.slice().reverse().forEach(function(f){ var o=document.createElement('option'); o.value=F.indexOf(f); o.textContent=f.name+' ('+f.steps.toLocaleString()+')'; fl.appendChild(o); });
var busiest=F.reduce(function(a,f,i){ return f.steps>F[a].steps?i:a; },0); fl.value=busiest;
time.max=M.length-1; time.value=M.length-1;
// The heat colours: dark violet, red, orange, yellow, white.
var STOPS=[[0,[40,10,90]],[0.3,[150,20,120]],[0.55,[230,60,40]],[0.75,[255,150,30]],[0.9,[255,230,90]],[1,[255,255,230]]];
function heatCol(v){ for(var i=1;i<STOPS.length;i++){ if(v<=STOPS[i][0]){ var a=STOPS[i-1],b=STOPS[i],f=(v-a[0])/(b[0]-a[0]);
  return [a[1][0]+(b[1][0]-a[1][0])*f,a[1][1]+(b[1][1]-a[1][1])*f,a[1][2]+(b[1][2]-a[1][2])*f]; } } return STOPS[STOPS.length-1][1]; }
function blur(g){ var t=new Float32Array(W*H), i, j;
  for(var pass=0;pass<2;pass++){
    for(j=0;j<H;j++) for(i=0;i<W;i++){ var s=0,n=0; for(var k=-1;k<=1;k++){ var x=i+k; if(x>=0&&x<W){ s+=g[j*W+x]; n++; } } t[j*W+i]=s/n; }
    for(j=0;j<H;j++) for(i=0;i<W;i++){ var s2=0,n2=0; for(var k2=-1;k2<=1;k2++){ var y=j+k2; if(y>=0&&y<H){ s2+=t[y*W+i]; n2++; } } g[j*W+i]=s2/n2; } }
  return g; }
var grids=[], top=1, sprites=[];
function gather(){ var t=+time.value, from=sum.checked?0:t, total=0;
  grids=F.map(function(f){ var g=new Float32Array(W*H), z=String(f.z);
    for(var m=from;m<=t;m++){ ((STEPS.heat[M[m]]||{})[z]||[]).forEach(function(p){ g[p[1]*W+p[0]]+=p[2]; total+=p[2]; }); }
    return blur(g); });
  top=0; grids.forEach(function(g){ for(var i=0;i<g.length;i++) if(g[i]>top) top=g[i]; }); top=top||1;
  when.textContent=STEPS.labels[t]+(sum.checked&&t>0?' (and before)':'');
  info.textContent=total.toLocaleString()+' footsteps counted'+(sum.checked?' up to then.':' that month.');
  sprites=F.map(function(f,i){ return sprite(f,grids[i]); }); }
function sprite(f,g){ var c=document.createElement('canvas'); c.width=W; c.height=H; var x=c.getContext('2d'), im=x.createImageData(W,H), d=im.data;
  var rows=ROWS[String(f.z)]||[], lt=Math.log(1+top);
  for(var j=0;j<H;j++){ var r=rows[j]||''; for(var i=0;i<W;i++){ var o=(j*W+i)*4, ch=r[i], v=g[j*W+i];
    if(v>top*0.002){ var q=Math.log(1+v)/lt, k=heatCol(q); d[o]=k[0];d[o+1]=k[1];d[o+2]=k[2];d[o+3]=Math.round(110+145*Math.min(1,q*1.3)); }
    else if(ch&&!CLEAR[ch]){ if(WALL[ch]){ d[o]=40;d[o+1]=70;d[o+2]=120;d[o+3]=50; } else { d[o]=70;d[o+1]=110;d[o+2]=170;d[o+3]=90; } } } }
  x.putImageData(im,0,0); return c; }
// The centre and fit: where the feet are, the middle 80% (stray walks do not pull it).
function core(){ var pts=[], tot=0; grids.forEach(function(g,fi){ for(var i=0;i<g.length;i++) if(g[i]>0){ pts.push([i%W,(i/W)|0,fi,g[i]]); tot+=g[i]; } });
  if(!pts.length) return {x:W/2,y:H/2,span:Math.max(W,H),f0:0,f1:F.length-1};
  function q(k,f){ var s=pts.slice().sort(function(a,b){ return a[k]-b[k]; }), acc=0; for(var i=0;i<s.length;i++){ acc+=s[i][3]; if(acc>=f*tot) return s[i][k]; } return s[s.length-1][k]; }
  var x0=q(0,.1),x1=q(0,.9),y0=q(1,.1),y1=q(1,.9); return {x:(x0+x1)/2,y:(y0+y1)/2,span:Math.max(16,(x1-x0)*1.6,(y1-y0)*1.6),f0:q(2,.1),f1:q(2,.9)}; }
var CORE=null, ZOOM=1, angle=+rot.value*Math.PI/180;
function draw(){ if(!sprites.length) return; if(!CORE) CORE=core();
  ctx.setTransform(1,0,0,1,0,0); ctx.fillStyle='#07080f'; ctx.fillRect(0,0,cv.width,cv.height); ctx.imageSmoothingEnabled=false;
  if(!d3.checked){ var fi=+fl.value, sp=sprites[fi], s=Math.min(cv.width/(CORE.span*1.1),cv.height/(CORE.span*1.1))*ZOOM;
    ctx.setTransform(s,0,0,s,cv.width/2-CORE.x*s,cv.height/2-CORE.y*s); ctx.drawImage(sp,0,0); return; }
  var g=+gap.value, G=g*ZOOM, depth=CORE.f1-CORE.f0, mid=(CORE.f0+CORE.f1)/2;
  var scale=Math.max(1,Math.min(cv.width*0.92/(CORE.span*1.45),Math.max(cv.height*0.3,cv.height*0.9-depth*g)/(CORE.span*0.75)))*ZOOM;
  var base=cv.height/2+mid*G;
  for(var i=0;i<sprites.length;i++){ ctx.setTransform(1,0,0,1,cv.width/2,base-i*G); ctx.scale(scale,scale*0.5); ctx.rotate(angle); ctx.drawImage(sprites[i],-CORE.x,-CORE.y); } }
function mode(){ var on=d3.checked; ['sp-rotrow','sp-gaprow','sp-spinrow'].forEach(function(id){ $(id).style.display=on?'':'none'; }); $('sp-floorrow').style.display=on?'none':''; draw(); }
var dragging=false, lastX=0;
cv.addEventListener('pointerdown',function(e){ if(!d3.checked) return; dragging=true; lastX=e.clientX; cv.setPointerCapture(e.pointerId); });
cv.addEventListener('pointermove',function(e){ if(!dragging) return; angle+=(e.clientX-lastX)*0.01; lastX=e.clientX; rot.value=Math.round(((angle*180/Math.PI)%360+360)%360); draw(); });
cv.addEventListener('pointerup',function(){ dragging=false; });
rot.addEventListener('input',function(){ angle=+rot.value*Math.PI/180; draw(); }); gap.addEventListener('input',draw);
fl.addEventListener('change',draw); d3.addEventListener('change',mode);
[time,sum].forEach(function(el){ el.addEventListener(el===time?'input':'change',function(){ gather(); draw(); }); });
function zoom(f){ ZOOM=f?Math.max(0.3,Math.min(8,ZOOM*f)):1; draw(); }
$('sp-zin').addEventListener('click',function(){ zoom(1.25); }); $('sp-zout').addEventListener('click',function(){ zoom(0.8); }); $('sp-zfit').addEventListener('click',function(){ zoom(0); });
var playing=false, next=0;
play.addEventListener('click',function(){ playing=!playing; play.textContent=playing?'Pause':'Play'; if(playing&&+time.value>=M.length-1){ time.value=0; gather(); draw(); } next=0; });
(function tick(ts){ if(spin.checked&&d3.checked){ angle+=0.002; rot.value=Math.round(((angle*180/Math.PI)%360+360)%360); draw(); }
  if(playing&&ts>=next){ next=ts+2200/(+pace.value); if(+time.value<M.length-1){ time.value=+time.value+1; gather(); draw(); } else { playing=false; play.textContent='Play'; } }
  requestAnimationFrame(tick); })(0);
gather(); mode();
})();
"""


def days_section(directory):
    days = (read_json(Path(directory) / 'steps.json', {}) or {}).get('days') or {}
    if not days:
        return ''
    keys = sorted(days, key=lambda k: tuple(int(x) for x in k.split('-')))
    series = [(name, colour, [days[k].get(name, 0) for k in keys]) for name, colour in CATEGORIES]
    series = [s for s in series if any(s[2])]
    return section('days', 'How the days are spent', 'What the dwarves were doing each time they were looked at, every '
                   'two minutes, as a share of each season: how the hold\'s working life shifts with its needs and its troubles.',
                   '<div class="cchart">%s</div>' % svg_bars([season_label(k) for k in keys], series, height=260, pct=True))


def family_section(directory):
    people = cast(directory)
    parents, spouses = {}, {}
    for c in people.values():
        cid = str(c.get('id'))
        for k in c.get('kin') or []:
            other = str(k.get('unit_id')) if k.get('unit_id') is not None else None
            if not other or other not in people:
                continue
            rel = k.get('relation')
            if rel in ('MOTHER', 'FATHER'):
                parents.setdefault(cid, set()).add(other)
            elif rel == 'CHILD':
                parents.setdefault(other, set()).add(cid)
            elif rel in ('SPOUSE', 'DECEASED_SPOUSE'):
                spouses.setdefault(cid, set()).add(other)
                spouses.setdefault(other, set()).add(cid)
    if not parents:
        return ''
    # Families: joined by parents, children and marriages.
    links = {}
    for child, ps in parents.items():
        for p in ps:
            links.setdefault(child, set()).add(p)
            links.setdefault(p, set()).add(child)
    for a, bs in spouses.items():
        for b in bs:
            links.setdefault(a, set()).add(b)
    seen, families = set(), []
    for start in links:
        if start in seen:
            continue
        group, todo = set(), [start]
        while todo:
            n = todo.pop()
            if n in group:
                continue
            group.add(n)
            todo.extend(links.get(n, ()))
        seen |= group
        if any(n in parents for n in group):
            families.append(group)
    families.sort(key=lambda g: -len(g))
    out = ''
    for i, group in enumerate(families[:10]):
        out += family_svg(directory, people, group, parents, spouses, i == 0)
    return section('family', 'The families of the hold', 'Everyone who lived in the hold, joined by parents, children '
                   'and marriages, the largest families first. A faded name has died; each name opens that dwarf\'s page.', out)


def family_svg(directory, people, group, parents, spouses, open_):
    gen = {}
    def depth(n, trail=()):
        if n in gen:
            return gen[n]
        ps = [p for p in parents.get(n, ()) if p in group and p not in trail]
        gen[n] = 0 if not ps else 1 + max(depth(p, trail + (n,)) for p in ps)
        return gen[n]
    for n in group:
        depth(n)
    for _ in range(3):  # A spouse sits in the generation of the one they married into.
        for n in group:
            for s in spouses.get(n, ()):
                if s in group and not parents.get(s) and gen[s] < gen[n]:
                    gen[s] = gen[n]
    rows = {}
    for n in group:
        rows.setdefault(gen[n], []).append(n)
    pos = {}
    order = lambda n: (people[n].get('first_seen') or [0, 0], people[n].get('name') or '')
    for g in sorted(rows):
        placed = []
        for n in sorted(rows[g], key=lambda n: (sum(pos.get(p, (0, 0))[0] for p in parents.get(n, ())) /
                                                 max(1, len([p for p in parents.get(n, ()) if p in pos])), order(n))):
            if n in placed:
                continue
            placed.append(n)
            for s in sorted(spouses.get(n, ()), key=order):
                if s in rows[g] and s not in placed:
                    placed.append(s)
        rows[g] = placed
        for i, n in enumerate(placed):
            pos[n] = (i, g)
    BW, BH, GX, GY = 112, 30, 14, 56
    width = max(len(r) for r in rows.values()) * (BW + GX) + GX
    height = len(rows) * (BH + GY) + 10
    shift = {g: (width - len(rows[g]) * (BW + GX) - GX) / 2 for g in rows}
    xy = {n: (GX + shift[g] + i * (BW + GX), 8 + g * (BH + GY)) for n, (i, g) in pos.items()}
    svg = ''
    for n in group:
        x, y = xy[n]
        for s in spouses.get(n, ()):
            if s in xy and pos[s][1] == pos[n][1] and pos[s][0] == pos[n][0] + 1:
                svg += '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="var(--accent)" stroke-width="2"/>' % (
                    x + BW, y + BH / 2, xy[s][0], y + BH / 2)
        ps = [p for p in parents.get(n, ()) if p in xy]
        if ps:
            px = sum(xy[p][0] + BW / 2 for p in ps) / len(ps)
            py = max(xy[p][1] for p in ps) + BH
            svg += '<path d="M%.1f %.1f V%.1f H%.1f V%.1f" fill="none" stroke="var(--muted)"/>' % (
                px, py, py + GY / 2, x + BW / 2, y)
    for n in group:
        x, y = xy[n]
        c = people[n]
        first = (c.get('name') or '?').split(' ')[0]
        dead = not c.get('alive', True)
        svg += ('<a href="%s"><g opacity="%s"><rect x="%.1f" y="%.1f" width="%d" height="%d" rx="6" fill="var(--card)" '
                'stroke="var(--line)"/><text x="%.1f" y="%.1f" text-anchor="middle" font-size="12" fill="var(--ink,#333)">%s%s'
                '</text><title>%s%s</title></g></a>') % (
            esc(link_href(directory, n)), '0.5' if dead else '1', x, y, BW, BH, x + BW / 2, y + 19, esc(first), ' &#8224;' if dead else '',
            esc(c.get('name')), ', ' + esc(c.get('profession')) if c.get('profession') else '')
    eldest = min(group, key=lambda n: (gen[n], order(n)))
    return '<details%s><summary>The family of %s (%d)</summary><div class="famwrap"><svg viewBox="0 0 %d %d" width="%d">%s</svg></div></details>' % (
        ' open' if open_ else '', esc(people[eldest].get('name')), len(group), width, height, width, svg)


def link_href(directory, unit_id):
    try:
        import fortress_legends
        m = re.search(r'href="([^"]+)"', fortress_legends.dwarf_link(Path(directory).name, unit_id, 'x'))
        return m.group(1) if m else '#'
    except Exception:
        return '#'


SKY_COLOURS = {'None': '#f1e6c8', 'Rain': '#5b8fc7', 'Snow': '#ffffff', 'Fog': '#b8b8b8', 'Mist': '#cfcfcf',
               'ThickFog': '#9a9a9a'}


def weather_section(directory):
    saga = read_json(Path(directory) / 'saga.json', {}) or {}
    log = saga.get('weather_log') or []
    temps = (read_json(Path(directory) / 'steps.json', {}) or {}).get('weather') or []
    if not log and not temps:
        return ''
    days = {}
    for w in log:
        sky = w.get('sky') or {}
        main = max(sky, key=sky.get) if sky else 'None'
        days[(w.get('year'), (w.get('tick') or 0) // DAY)] = main
    for w in temps:
        sky = w.get('sky') or {}
        if sky:
            days.setdefault((w.get('year'), (w.get('tick') or 0) // DAY), max(sky, key=sky.get))
    grid = ''
    for year in sorted({y for y, _ in days} | {w['year'] for w in temps}):
        cells = ''
        for m in range(12):
            for d in range(28):
                sky = days.get((year, m * 28 + d))
                cells += '<i style="background:%s" title="%d %s: %s"></i>' % (
                    SKY_COLOURS.get(sky, 'var(--line)') if sky else 'transparent', d + 1, MONTHS[m],
                    {'None': 'clear', None: 'not seen'}.get(sky, human(sky or '')))
        grid += '<div class="wyear"><b>Year %d</b><div class="wcells">%s</div></div>' % (year, cells)
    import fortress_numbers as N
    pts = [(w['year'] + w['tick'] / YEAR, round((w['temp'] - 10000) * 5 / 9.0, 1)) for w in temps if w.get('temp')]
    chart = ''
    if len(pts) >= 2:
        low = min(v for _, v in pts)
        base = (low // 5) * 5 if low < 0 else 0  # The chart counts from zero; lift it when it freezes.
        chart = N.lines([('Air over the hold (degrees C, %s at the bottom)' % base, '#2f7fb8', [(a, v - base) for a, v in pts]),
                         ('Freezing', '#9ecae1', [(pts[0][0], -base), (pts[-1][0], -base)])],
                        'How warm it was', 'The air over the middle of the hold, once a day, in degrees Celsius. Below the '
                        'freezing line the hold\'s outdoor water turns to ice.',
                        fmt=lambda v: '%g' % (v + base))
    key = ''.join('<span><i style="background:%s"></i>%s</span>' % (c, n) for n, c in
                  (('clear', SKY_COLOURS['None']), ('rain', SKY_COLOURS['Rain']), ('snow', SKY_COLOURS['Snow']),
                   ('fog', SKY_COLOURS['Fog'])))
    return section('weather', 'The weather calendar', 'Every day the sky was looked at, month by month (each row is a '
                   'year of twelve months of 28 days).', '<div class="wcal">%s</div><div class="ckey">%s</div>%s' % (grid, key, chart))


STYLE = ('.survey{margin:2rem 0}.survey h3{margin-top:1.2rem}'
         '.survey .cchart{display:block;width:auto;margin-right:0}'
         '.survey .cgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:1rem}'
         '.survey .hbars{display:flex;flex-direction:column;gap:.25rem;font-size:.86rem}'
         '.survey .hb{display:grid;grid-template-columns:minmax(140px,48%) 1fr;gap:.5rem;align-items:center}'
         '.survey .hl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}'
         '.survey .hv{display:flex;align-items:center;gap:.4rem}.survey .hv .tr{flex:1;min-width:40px}'
         '.survey .hv i{display:block;height:.8rem;border-radius:2px;min-width:2px}'
         '.survey .hv b{font-weight:normal;color:var(--muted);white-space:nowrap}'
         '.survey .chip{display:inline-block;padding:.1rem .5rem;margin:.15rem;border:1px solid var(--line);border-radius:999px;font-size:.85rem}'
         '.survey .loves h4{margin:.8rem 0 .2rem}'
         '.survey .famwrap{overflow-x:auto;padding:.5rem 0}.survey .famwrap svg{max-width:none}'
         '.survey .steprow{display:flex;flex-wrap:wrap;gap:1rem;align-items:flex-start}'
         '.survey .stepwrap{flex:1;min-width:280px;max-width:900px;border:1px solid var(--line);border-radius:10px;overflow:hidden}'
         '.survey .stepwrap canvas{width:100%;height:auto;display:block;image-rendering:pixelated}'
         '.survey .stepctl{display:flex;flex-direction:column;gap:.8rem;min-width:200px}'
         '.survey .stepctl label{display:flex;flex-direction:column;gap:.3rem}'
         '.survey select{accent-color:var(--accent)}.survey input{accent-color:var(--accent)}'
         '.survey .stepwrap{position:relative;background:#07080f}'
         '.survey .stepctl label.chk{flex-direction:row;align-items:center;gap:.4rem}'
         '.survey .lapse{display:flex;flex-direction:column;gap:.5rem;border-top:1px solid var(--line);padding-top:.6rem}'
         '.survey .lapse button{align-self:flex-start;padding:.3rem 1rem;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--accent);cursor:pointer}'
         '.survey .zoomctl{position:absolute;top:8px;right:8px;display:flex;gap:4px}'
         '.survey .zoomctl button{width:30px;height:30px;padding:0;font-size:17px;line-height:28px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--accent);cursor:pointer;opacity:.9}'
         '.survey .heatkey{display:flex;align-items:center;gap:.5rem;font-size:.85rem;color:var(--muted)}.survey .heatbar{display:inline-block;width:180px;height:.8rem;border-radius:3px;'
         'background:linear-gradient(90deg,#280a5a,#961478,#e63c28,#ff961e,#ffe65a,#ffffe6)}'
         '.survey .wcal{display:flex;flex-direction:column;gap:.4rem;overflow-x:auto}'
         '.survey .wyear{display:flex;gap:.6rem;align-items:center;font-size:.8rem}.survey .wyear b{min-width:4.5rem;font-weight:normal;color:var(--muted)}'
         '.survey .wcells{display:grid;grid-template-columns:repeat(336,4px);gap:0;min-width:1344px}'
         '.survey .wcells i{display:block;height:14px}'
         '.survey .ckey span{display:inline-block;margin:0 .8rem .3rem 0;font-size:.85rem}'
         '.survey .ckey i{display:inline-block;width:.9rem;height:.9rem;border-radius:2px;vertical-align:-2px;margin-right:.3rem;border:1px solid var(--line)}')

SECTIONS = [('longings', 'Longings', needs_section), ('thoughts', 'Feelings', thoughts_section),
            ('loves', 'Loves', loves_section), ('stores', 'Larders', stores_section), ('rooms', 'Rooms', rooms_section),
            ('infirmary', 'Infirmary', infirmary_section), ('fighters', 'Fighters', fighters_section),
            ('migrants', 'Migrants', migrants_section), ('footsteps', 'Footsteps', footsteps_section),
            ('days', 'Days', days_section), ('family', 'Families', family_section), ('weather', 'Weather', weather_section)]


def inject(page, directory, fort_name=None):
    """The sections on the charts page, after "Friends through the years" (or the 3D fort, or the header)."""
    page = re.sub(r'<div id="survey-all">.*?<!--/survey-all-->', '', page, flags=re.S)
    parts, links, first = [], [], ''
    for sid, label, make in SECTIONS:
        try:
            html = make(directory)
        except Exception as exc:
            print('survey %s skipped: %s' % (sid, exc))
            html = ''
        if html:
            links.append('<a href="#%s">%s</a>' % (sid, label))
            if sid == 'footsteps':  # The 3D views together near the top (owner, 2026-12-21).
                first = html
            else:
                parts.append(html)
    try:  # Four views after the heatmap: the hold in motion, where life moved, the lifeline, what the hold is doing
        import fortress_vistas  # (owner, 2026-12-22).
        first += fortress_vistas.sections(directory, fort_name)
    except Exception as exc:
        print('vistas skipped: %s' % exc)
    if not parts and not first:
        return page
    block = '<div id="survey-all">%s<p class="note survey-menu">More about the hold: %s</p>%s</div><!--/survey-all-->' % (
        first, ' · '.join(links), ''.join(parts))
    try:
        from fortress_grave import public
        block = public(block)
    except Exception:
        pass
    if STYLE not in page:
        page = page.replace('</style>', STYLE + '</style>', 1)
    for anchor in ('id="bonds"', 'id="fort3d"'):
        if anchor in page:
            end = page.find('</section>', page.find(anchor))
            return page[:end + len('</section>')] + block + page[end + len('</section>'):]
    return page.replace('</header>', '</header>' + block, 1)


# ---------------------------------------------------------------- the Battles page

BATTLES_PAGE = 'Dwarf Civilization Battles.html'


NOT_FOES = {'force', 'flying', 'vomit', 'blow', 'attack', 'shot', 'bolt', 'arrow', 'spray', 'dust', 'fluid', 'sound',
            'impact', 'wound', 'severed', 'injured', 'projectile', 'spatter', 'blood', 'stray', 'child', 'baby',
            'recruit', 'wrestler', 'champion', 'hunter', 'militia commander', 'militia captain', 'captain of the guard'}


def foes_of(lines, professions):
    """The creatures a battle was fought against: who the reports name as "The ..." and is not one of ours. The
    name runs until its owner's "'s" or the verb (DF's verbs here end in s: strikes, bites, misses)."""
    found = {}
    for line in lines:
        for m in re.finditer(r"(?:^|[.!] )The ([^.!]+)", line):
            words = []
            for w in m.group(1).split()[:5]:
                if w.endswith("'s"):
                    words.append(w[:-2])
                    break
                if w.endswith('s') or not re.fullmatch(r"[a-z\-]+", w):
                    break
                words.append(w)
            name = ' '.join(words)
            if not name or name in professions or name in NOT_FOES or name.startswith('dwarven') \
                    or name.endswith('dwarf') or name.endswith('master') or name.endswith('lord'):
                continue
            found[name] = found.get(name, 0) + 1
    return [k for k, _ in sorted(found.items(), key=lambda kv: -kv[1])[:3]]


def battles_body(directory):
    data = read_json(Path(directory) / 'battles.json', {}) or {}
    battles = [b for b in data.get('battles') or [] if b.get('n', 0) >= 3]
    if not battles:
        return '<p>No fights have been read yet. They are gathered from the game\'s combat reports every few minutes.</p>'
    people, off = cast(directory), offset(directory)
    professions = {(c.get('profession') or '').lower() for c in people.values()} | {'dwarf'}
    out = ''
    for b in reversed(battles[-150:]):
        foes = foes_of(b.get('lines') or [], professions)
        ours = ', '.join(dwarf_link(directory, people, w) for w in (b.get('who') or [])[:10])
        more = len(b.get('who') or []) - 10
        lines = ''.join('<li%s>%s</li>' % (' class="death"' if DEATH_LINE.search(l) else '', esc(l))
                        for l in (b.get('lines') or [])[:150])
        out += ('<article class="battle"><h3>%s%s</h3><p class="meta">%s, %s. %d lines of report%s.</p><p>Our side: %s%s</p>'
                '<details><summary>Read the report</summary><ol class="report">%s</ol>%s</details></article>') % (
            esc(date(*b['start'])), (' &mdash; against the %s' % esc(' and the '.join(foes))) if foes else '',
            esc(floor_name(b.get('z'), off)), 'over %s' % duration(b) if stamp(*b['end']) - stamp(*b['start']) > 50 else 'over in moments',
            b.get('n', 0), (', %d fell' % b['deaths']) if b.get('deaths') else '', ours or 'none named',
            (' and %d more' % more) if more > 0 else '', lines,
            '<p class="note">And %d lines more.</p>' % (b['n'] - 150) if b.get('n', 0) > 150 else '')
    return out


def duration(b):
    t = stamp(*b['end']) - stamp(*b['start'])
    if t >= DAY:
        return '%d day%s' % (t // DAY, '' if t // DAY == 1 else 's')
    hours = max(1, t * 24 // DAY)
    return '%d hour%s' % (hours, '' if hours == 1 else 's')


BATTLE_STYLE = ('.battle{border-top:1px solid var(--line);padding:.6rem 0}.battle h3{margin:.2rem 0}'
                '.battle .report{font-size:.86rem;max-height:28rem;overflow:auto}.battle .report li.death{font-weight:bold;color:var(--accent)}')


def write_battles(root, directories, style):
    """The Battles page, for the fort being played: every fight read from the game's combat reports, newest first."""
    current = [Path(d) for d in directories if (Path(d) / 'battles.json').exists()]
    if not current:
        return None
    directory = max(current, key=lambda d: (d / 'battles.json').stat().st_mtime)
    import fortress_legends
    from fortress_grave import public
    text = fortress_legends.page('Battles', 'Every fight the hold has seen since the reports began to be kept, from '
                                 'the game\'s own combat reports, newest first: who fought, against what, and the whole report to read.',
                                 public(battles_body(directory)), BATTLES_PAGE,
                                 style + BATTLE_STYLE)
    path = Path(root) / BATTLES_PAGE
    atomic(path, text)
    return path


# ---------------------------------------------------------------- a dwarf's page and the storytellers

def person(directory, unit_id, people=None):
    """What a dwarf's page adds: treatments (by whom, when), parts lost, wounds now, their room, their old home."""
    s = read_json(Path(directory) / 'survey.json', {}) or {}
    out = {}
    h = next((h for h in s.get('health') or [] if str(h.get('id')) == str(unit_id)), None)
    if h:
        out['health'] = {'ops': [{'what': TREATMENTS.get(o.get('job'), human(o.get('job'))), 'by': o.get('doctor_name'),
                                  'date': date(o.get('year'), o.get('tick'))} for o in (h.get('ops') or [])[-12:]],
                         'lost': sorted(set(h.get('lost') or [])), 'wounds': h.get('wounds') or 0}
    rooms = [r for r in s.get('rooms') or [] if str(r.get('owner')) == str(unit_id)]
    if rooms:
        r = max(rooms, key=lambda r: r.get('value', 0))
        out['room'] = {'kind': ROOM_WORDS.get(r.get('kind'), human(r.get('kind'))).rstrip('s'), 'value': r.get('value', 0),
                       'tiles': r.get('tiles', 0), 'floor': floor_name(r.get('z'), offset(directory))}
    hf = (s.get('hf') or {}).get(str(unit_id))
    if hf is not None:
        o = (read_json(Path(directory) / 'origins.json', {}) or {}).get(str(hf))
        if o and o.get('site'):
            out['came_from'] = {'site': o['site'], 'kind': human(o.get('kind') or ''), 'year': o.get('year')}
    return out


def writer_facts(directory):
    """For the storytellers: what the hold longs for most, and its latest battle (fair play as on the pages)."""
    facts = {}
    s = read_json(Path(directory) / 'survey.json', {}) or {}
    needs = sorted((s.get('needs') or {}).items(), key=lambda kv: -kv[1].get('unmet', 0))[:3]
    if needs and s.get('dwarves'):
        facts['what_the_hold_longs_for'] = ['%d of %d dwarves go without %s' % (v.get('unmet', 0), s['dwarves'],
                                                                              NEED_WORDS.get(k, human(k))) for k, v in needs if v.get('unmet')]
    data = read_json(Path(directory) / 'battles.json', {}) or {}
    battles = [b for b in data.get('battles') or [] if b.get('n', 0) >= 3]
    if battles:
        b = battles[-1]
        people = cast(directory)
        professions = {(c.get('profession') or '').lower() for c in people.values()} | {'dwarf'}
        facts['the_latest_fight'] = {'date': date(*b['start']), 'against': foes_of(b.get('lines') or [], professions),
                                     'our_side': [who(people, w) for w in (b.get('who') or [])[:8]],
                                     'fell': b.get('deaths', 0)}
    return facts
