"""What holds the fort back (0.100.393; the owner, 2026-12-22 16:32: "This sounds more like you playing the game than
teaching the harness to be smart about playing the game").

The ways round (fortress_workaround) know what is stuck. Nothing asked what is merely slow: Hallcages dug with three picks
for a year, and it was the programmer who saw it. A good player keeps asking one question: what is the fort waiting for?

So the harness looks a few times a game day (bottleneck.lua) and keeps a week of looks. From them it reads
  * digging_slow   weeks of digging lie ahead at the pace the miners keep, though they dig all day: too few picks or hands;
  * miners_elsewhere  much is marked, and those who hold the picks do other work;
  * shop_full      every workshop of a kind is at work, its queue is long, and dwarves stand idle beside it;
  * material_short work is called off again and again for want of one thing, and where the things of that kind are;
  * no_newcomers   the fort is small and nobody has come for most of a year;
  * hall_missed    most dwarves want for something a hall not yet begun would give them, and the miners have time;
  * need_unmet     most dwarves long for something no hall gives: a good meal, a trinket of their own, arms to drill with;
  * idle_hands     many dwarves have nothing to do.
The heaviest one is handed to the ways round, with the figures: the local model chooses the remedy from those possible
here, it is given time, the pace is measured again, and what worked is remembered for every fort after this one.
"""
import json

from fortress_ai import ROOT

SOURCE = (ROOT / 'lua' / 'bottleneck.lua').read_text(encoding='utf-8')
DAY = 1200
WEEK = 7 * DAY
AT_ONCE = 3          # Limits worked on side by side.
KEPT = 10            # Looks kept however long ago they were.
LONG_WAIT = 28       # Days of digging ahead that are too many.
BETTER = 1.3         # A pace this many times the old one: the remedy worked.
FASTEST = 120        # Tiles one good miner digs in a day at the very most.
SEASON = 84 * DAY
REST = 28 * DAY      # A limit that was eased is looked at again after this long.


def look(steward, snapshot, report=None):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'report': report}
    out = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    got = json.JSONDecoder().raw_decode(out.split('BOTTLENECK_RESULT:', 1)[1].lstrip())[0]
    for k in ('shops', 'needs', 'why', 'miners_at'):
        if got.get(k) == []:
            got[k] = {}
    return got


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def digging_pace(looks):
    """Tiles dug a day: the marks that went between one look and the next (new marks hide some: a careful figure)."""
    # Marks taken back are no digging: only while somebody digs, and no more than miners can dig in the time.
    gone = sorted(min(max(0, a['marked'] - b['marked']), FASTEST * max(a['miners'], 1) * (b['at'] - a['at']) / DAY)
               for a, b in zip(looks, looks[1:]) if a['mining'] or b['mining'])
    gone = sum(gone[:-1])        # The largest step is left out: most often a room's marks were laid afresh.
    days = sum((b['at'] - a['at']) / DAY for a, b in zip(looks, looks[1:]) if a['marked'] > 0)
    return gone / days if days >= 2 else 0.0


# Which hall answers which need of the dwarves (fortress_moodcouncil reads the needs).
HALL_FOR = {'PrayOrMeditate': 'temple', 'MakeMerry': 'tavern', 'Excitement': 'tavern', 'BeWithFriends': 'tavern', 'Socialize': 'tavern',
            'LearnSomething': 'library', 'ThinkAbstractly': 'library'}


# Needs that no hall answers, with a remedy of their own.
NEED_WAYS = ('EatGoodMeal', 'AcquireObject', 'MartialTraining', 'CraftObject')


def need_share(skills, need):
    last = (skills.get('moods') or {}).get('last') or {}
    return dict(tuple(x) for x in last.get('needs') or []).get(need, 0) / max(1, last.get('citizens') or 1)


# What the dwarves complain of, and what answers it (0.100.415). A complaint most of the fort shares and nothing here answers is
# written up by name, as an unknown button is.
COMPLAINTS = {'CrowdedTables': 'more_seats', 'LackChairs': 'more_seats', 'LackTables': 'more_seats', 'DrinkWithoutCup': 'more_cups'}
KNOWN = {'NeedsUnfulfilled', 'Argument', 'Rain', 'Snow', 'SunIrritated', 'SunNausea', 'SleptGrass', 'SleptFloor', 'SleptRough', 'NoBedroom',
         'WitnessDeath', 'Conflict', 'Trauma', 'Miasma', 'RoomQuality', 'WatchPerform', 'IntellectualDiscussion', 'Death', 'Thirst', 'Hunger',
         'OldClothing', 'TatteredClothing', 'RottedClothing', 'GhostHaunt'}


def complaining(skills, thought):
    return dict(tuple(x) for x in ((skills.get('moods') or {}).get('last') or {}).get('bad_thoughts') or []).get(thought, 0)


def longing(skills, need):
    return dict(tuple(x) for x in ((skills.get('moods') or {}).get('last') or {}).get('needs') or []).get(need, 0)


def missed_hall(skills):
    """(hall, need, how many want it): the hall most dwarves miss that is not begun, or None."""
    last = (skills.get('moods') or {}).get('last') or {}
    heads = last.get('citizens') or 0
    records = (skills.get('rooms') or {}).get('rooms') or {}
    if (records.get('deep_hall') or {}).get('status') != 'done':
        return None
    for need, n in sorted(last.get('needs') or [], key=lambda x: -x[1]):
        hall = HALL_FOR.get(need)
        if hall == 'temple' and (records.get('temple') or {}).get('status') == 'done':
            from fortress_quarter import next_temple
            hall = next_temple(records, (skills.get('petitions') or {}).get('open_temples')) or hall
        if hall and heads and n >= 0.6 * heads and (records.get(hall) or {}).get('status') is None:
            return hall, need, n
    return None


def note_people(memory, looks):
    """The last time the fort grew: [adults, when]."""
    last = looks[-1]
    grown = memory.get('grown')
    if not grown or last['adults'] > grown[0] or last['at'] < grown[1]:
        grown = [last['adults'], last['at']]
    elif last['adults'] < grown[0]:
        grown = [last['adults'], grown[1]]
    memory['grown'] = grown
    return grown


def limits(looks, skills):
    """[(weight, kind, subject, facts)], heaviest first. Nothing before a week has been seen."""
    if len(looks) < 6 or looks[-1]['at'] - looks[0]['at'] < 5 * DAY:
        return []
    last, found = looks[-1], []
    pace = digging_pace(looks)
    ahead = max(last['marked'], (skills.get('rooms') or {}).get('dig_backlog') or 0)
    at_it = mean(l['mining'] / l['miners'] for l in looks if l['miners'] and l['marked'] > 0)
    idle = mean(l['idle'] / l['adults'] for l in looks if l['adults'])
    metal = (skills.get('supply') or {}).get('metal') or {}
    if pace > 0 and ahead / pace > LONG_WAIT and at_it >= 0.4:
        found.append((ahead / pace / LONG_WAIT, 'digging_slow', 'fort', {
            'days_of_digging_ahead': round(ahead / pace), 'tiles_a_day': round(pace), 'miners': last['miners'],
            'picks': last['picks'], 'spare_picks': last['spare_picks'], 'dwarves_idle_percent': round(100 * idle),
            'iron_bars': metal.get('iron_bars') or 0, 'iron_ore': sum((metal.get('ores') or {}).get(o, 0) for o in
                                                                    ('HEMATITE', 'LIMONITE', 'MAGNETITE')),
            'smelters': (last['shops'].get('Smelter') or {}).get('built', 0),
            'forges': (last['shops'].get('MetalsmithsForge') or {}).get('built', 0)}))
    if last['marked'] >= 60 and at_it < 0.4 and last['miners']:
        doing = {}
        for l in looks:
            for job, n in (l.get('miners_at') or {}).items():
                doing[job] = doing.get(job, 0) + n
        found.append(((1 - at_it) * 2, 'miners_elsewhere', 'fort', {
            'tiles_marked': last['marked'], 'miners': last['miners'], 'miners_digging_percent': round(100 * at_it),
            'what_they_do_instead': [j for j, _ in sorted(doing.items(), key=lambda d: -d[1])[:4]]}))
    called_off = {}
    for l in looks:
        for thing, n in (l.get('needs') or {}).items():
            called_off.setdefault(thing, []).append(n)
    for thing, ns in called_off.items():
        if sum(ns) >= 10 and len(ns) >= 3:
            why = next(l['why'][thing] for l in reversed(looks) if thing in (l.get('why') or {}))
            found.append((min(3.0, sum(ns) / 15), 'material_short', thing, dict(jobs_called_off=sum(ns), in_store=why)))
    grown = (skills.get('bottleneck') or {}).get('grown')
    if grown and last['adults'] < 60 and last['at'] - grown[1] >= 250 * DAY:
        wealth = last.get('wealth') or {}
        found.append((1.6, 'no_newcomers', 'fort', {
            'dwarves': last['adults'], 'days_since_anyone_came': (last['at'] - grown[1]) // DAY, 'wealth_made': wealth.get('made'),
            'wealth_sent_out': wealth.get('exported'), 'wealth_brought_in': wealth.get('imported'), 'dead': last.get('dead')}))
    for need in NEED_WAYS:
        share = need_share(skills, need)
        if share >= 0.6 and last['adults'] >= 10:
            more = {'kitchens': (last['shops'].get('Kitchen') or {}).get('built', 0), 'meals_in_store': last.get('meals'),
                    'meals_good_enough': last.get('good_meals'), 'best_cook_skill_of_20': last.get('best_cook')} if need == 'EatGoodMeal' else \
                {'trinkets_in_store': ((skills.get('stocks') or {}).get('free') or {}).get('crafts')} if need == 'AcquireObject' else \
                {'dwarves_idle_percent': round(100 * idle), 'soldiers': ((skills.get('defence') or {}).get('squad') or {}).get('members') or 0}
            found.append((1.05 + share / 10, 'need_unmet', need, {'dwarves_who_miss_it_percent': round(100 * share), 'dwarves': last['adults'], **more}))
    if last['adults'] >= 10:
        for thought in COMPLAINTS:
            n = complaining(skills, thought)
            if n >= max(4, 0.12 * last['adults']):
                found.append((1.0 + n / last['adults'], 'complaint', thought, {'dwarves_who_complain': n, 'dwarves': last['adults'],
                                                                               'cups': ((skills.get('stocks') or {}).get('free') or {}).get('goblet')}))
    missed = missed_hall(skills)
    if missed and ((skills.get('rooms') or {}).get('dig_backlog') or 0) < 300:
        found.append((1.3, 'hall_missed', missed[0], {'need': missed[1], 'dwarves_who_miss_it': missed[2], 'dwarves': last['adults'],
                                                      'tiles_to_dig': last['marked'], 'dwarves_idle_percent': round(100 * idle)}))
    if last['adults'] >= 10:
        for name, s in last['shops'].items():
            of = [l['shops'].get(name) or {} for l in looks]
            busy = mean((x.get('busy') or 0) / x['built'] for x in of if x.get('built'))
            queue = mean((x.get('queued') or 0) / x['built'] for x in of if x.get('built'))
            # 0.100.447: the harness keeps its own smelting jobs few, so the queue never told that one smelter, at work day and
            # night, had 113 boulders of ore before it and three idle forges behind it. What lies waiting to be smelted counts too.
            lying = ore_waiting(skills) / s['built'] if name == 'Smelter' and s.get('built') else 0
            queue = max(queue, lying / 8)
            if s.get('built') and not s.get('building') and busy >= 0.75 and queue >= 5 and idle >= 0.15:
                found.append((busy * queue / 5, 'shop_full', name, {
                    **({'boulders_waiting_each': round(lying)} if lying else {}),
                    'workshops': s['built'], 'busy_percent': round(100 * busy), 'jobs_waiting_each': round(queue, 1),
                    'dwarves_idle_percent': round(100 * idle)}))
        if idle >= 0.25:     # 0.100.421: company, prayer, drill and rest are not counted as idle (bottleneck.lua)
            found.append((idle / 0.3, 'idle_hands', 'fort', {
                'dwarves_idle_percent': round(100 * idle), 'dwarves': last['adults'], 'tiles_marked': last['marked'],
                'miners': last['miners'], 'spare_picks': last['spare_picks']}))
    return sorted(found, key=lambda f: -f[0])


def ore_waiting(skills):
    """Boulders of ore and coal in reach that no smelter has taken yet."""
    metal = (skills.get('supply') or {}).get('metal')
    metal = metal if isinstance(metal, dict) else {}
    ores = metal.get('ores') if isinstance(metal.get('ores'), dict) else {}
    return sum(ores.values()) + (metal.get('coal_bituminous') or 0) + (metal.get('coal_lignite') or 0)


def measure(kind, looks, subject, skills=None):
    """The figure a remedy is judged by: higher is better."""
    if kind == 'digging_slow':
        return digging_pace(looks)
    if kind == 'miners_elsewhere':
        return mean(l['mining'] / l['miners'] for l in looks[-12:] if l['miners'] and l['marked'] > 0)
    if kind == 'material_short':
        return 1 / (0.2 + mean((l.get('needs') or {}).get(subject, 0) for l in looks))
    if kind == 'need_unmet':
        return 1.0 - min(1.0, need_share(skills or {}, subject))
    if kind == 'complaint':
        return 1.0 / (1 + complaining(skills or {}, subject))
    if kind == 'hall_missed':
        return 1.0 if (((skills or {}).get('rooms') or {}).get('rooms') or {}).get(subject, {}).get('status') == 'done' else 0.0
    if kind == 'no_newcomers':
        return float(looks[-1]['adults'])
    if kind == 'shop_full':
        return float((looks[-1]['shops'].get(subject) or {}).get('built', 0))
    return 1.0 - mean(l['idle'] / l['adults'] for l in looks if l['adults'])


def troubles(c, snapshot, now):
    """{(kind, subject): facts} for the one limit that weighs most now, until its remedy shows in the figures."""
    skills = c.a.setdefault('skills', {})
    memory = skills.setdefault('bottleneck', {})
    import fortress_trade
    fortress_trade.RAISED = dict((skills.get('trade') or {}).get('raised') or {})
    looks = memory.setdefault('looks', [])
    looks.append(dict(look(c.steward, snapshot, looks[-1].get('report') if looks else None), at=now))
    # A week of looks in a slow game; in a fast one four days pass between two, and the last dozen or so are kept.
    looks[:] = [l for i, l in enumerate(looks) if 0 <= now - l['at'] <= (WEEK if len(looks) - i > KEPT else 60 * DAY)]
    note_people(memory, looks)
    rest = memory.setdefault('eased', {})
    found = {(k, s): (w, f) for w, k, s, f in limits(looks, skills)}
    # Up to AT_ONCE limits are worked on side by side (0.100.404: food for the next caravan, a small matter that waits two months,
    # had kept the one cook from ever being chosen). `current` is the first of them, for the pages.
    working = memory.setdefault('working', [])
    if memory.get('current') and not working:
        working.append(memory['current'])
    out = {}
    for current in list(working):
        facts = follow(c, skills, memory, looks, found, current, now)
        if facts is None:
            working.remove(current)
        else:
            out[(current['kind'], current['subject'])] = facts
    for (kind, subject), (weight, facts) in sorted(found.items(), key=lambda f: -f[1][0]):
        if len(working) >= AT_ONCE:
            break
        name = '%s:%s' % (kind, subject)
        if (kind, subject) in out:
            continue
        if now - rest.get(name, -10 ** 9) < REST and not new_way(c, memory, kind, subject, facts):
            continue
        (memory.get('spent') or {}).pop(name, None)
        working.append({'kind': kind, 'subject': subject, 'since': now, 'was': measure(kind, looks, subject, skills), 'facts': facts,
                        **({'many': longing(skills, subject)} if kind == 'need_unmet' else {'many': complaining(skills, subject)} if kind == 'complaint' else {})})
        c.loop.event('bottleneck_found', limit=kind, subject=subject, facts=facts, weight=round(weight, 2))
        out[(kind, subject)] = facts
        break   # One new one a look: each choice is the model's own question.
    memory['current'] = working[0] if working else None
    return out


def new_way(c, memory, kind, subject, facts):
    """Whether a limit given up on has a remedy now that it had not then: newly learned, or possible only now (0.100.411)."""
    tried = (memory.get('spent') or {}).get('%s:%s' % (kind, subject))
    if tried is None:
        return False
    from fortress_workaround import PLAYBOOK
    return any(w[0] not in tried and w[0] != 'tell_owner' and FITS.get((kind, w[0]), lambda *a: True)(c, subject, facts)
               for w in PLAYBOOK.get(kind) or ())


def follow(c, skills, memory, looks, found, current, now):
    """The facts of a limit being worked on, or None once it is eased or gone."""
    key = (current['kind'], current['subject'])
    spent = (((skills.get('workaround') or {}).get('open') or {}).get('%s:%s' % key) or {}).get('exhausted_at')
    if spent is not None:
        # 0.100.407: every way was tried. It gives its place to the next limit and is taken up again a season later.
        c.loop.event('bottleneck_parked', limit=key[0], subject=key[1], tried=skills['workaround']['open']['%s:%s' % key].get('tried'))
        memory.setdefault('eased', {})['%s:%s' % key] = spent + SEASON - REST
        memory.setdefault('spent', {})['%s:%s' % key] = list(skills['workaround']['open']['%s:%s' % key].get('tried') or [])
        return None
    # Judged by the looks since the remedy was taken: the old ones still show the trouble (0.100.395: the miners went back
    # to their rock, and the average called it a failure).
    acted = (((skills.get('workaround') or {}).get('open') or {}).get('%s:%s' % key) or {}).get('at') or current['since']
    since = [l for l in looks if l['at'] > acted]
    value = measure(key[0], since, key[1], skills) if since else 0.0
    better = len(since) >= 3 and (value >= BETTER * current['was'] if current['was'] > 0 else value > 0)
    if key[0] == 'need_unmet':
        # Three dwarves in ten fewer long for it, and not only because newcomers, who long for nothing yet, came in at the gate
        # (0.100.411: twenty-one arrived, and three remedies were praised for it on the same day).
        better = len(since) >= 3 and value >= current['was'] + 0.3 and longing(skills, key[1]) <= 0.75 * (current.get('many') or 10 ** 9)
    if key[0] == 'complaint':     # 0.100.417: halved, and not before the hall that was asked for stands
        from fortress_quarter import MESS
        asked = [n for n in MESS if n in ((skills.get('rooms') or {}).get('asked_rooms') or [])]
        records = (skills.get('rooms') or {}).get('rooms') or {}
        waits = COMPLAINTS.get(key[1]) == 'more_seats' and any((records.get(n) or {}).get('status') in (None, 'digging', 'furnishing') for n in asked)
        better = len(since) >= 3 and not waits and complaining(skills, key[1]) <= 0.5 * (current.get('many') or 10 ** 9)
    if key[0] in ('digging_slow', 'miners_elsewhere') and not any(l['mining'] for l in looks[-4:]):
        better = False                  # Judged only while somebody digs.
    if better:
        c.loop.event('bottleneck_eased', limit=key[0], subject=key[1], was=round(current['was'], 2), now=round(value, 2),
                     days=(now - current['since']) // DAY)
        memory.setdefault('eased', {})['%s:%s' % key] = now
        return None
    if key in found:
        current.pop('unseen', None)
        return found[key][1]
    # Out of sight for a while (nothing marked, a holiday): no remedy is credited with that.
    current.setdefault('unseen', now)
    if now - current['unseen'] < WEEK:
        return current['facts']
    ((skills.get('workaround') or {}).get('open') or {}).pop('%s:%s' % key, None)
    c.loop.event('bottleneck_gone', limit=key[0], subject=key[1])
    return None


# --- the remedies (levers for fortress_workaround's playbook) ---------------------------------------------------------------
def _skill(c, name):
    return c.a.setdefault('skills', {}).setdefault(name, {})


def _room_next(c, names):
    """The first of these rooms that is not begun yet."""
    records = _skill(c, 'rooms').get('rooms') or {}
    return next((n for n in names if (records.get(n) or {}).get('status') not in ('digging', 'furnishing', 'done', 'flooded', 'breached')), None)


def forge_picks(c, subject):
    m = _skill(c, 'metal')
    m['picks_extra'] = min(12, m.get('picks_extra', 0) + 3)
    return '%d more picks than usual are forged, before any armour, for as many new miners' % m['picks_extra']


def buy_picks(c, subject):
    _skill(c, 'trade').setdefault('raised', {})['pick'] = {'want': 12, 'score': 99}
    return 'picks stand first on the list for the next caravan'


def metal_first(c, subject):
    name = _room_next(c, ('hall3', 'foundry', 'smithy'))
    if not name:
        raise RuntimeError('the smelters and forges are begun already')
    m = _skill(c, 'rooms')
    m['urgent_rooms'] = sorted(set(m.get('urgent_rooms') or []) | {'hall3', 'foundry', 'smithy'})
    return 'the way to the smelters and forges is dug before all else (%s next)' % name


def _shop_rooms(kind):
    from fortress_quarter import SHOPS
    return [n for n, shops in SHOPS.items() if any(kind in (s[0], s[1]) for s in shops)]


NO_EXTRA = ('Custom', 'Quern', 'Millstone', 'Tool')


def _extra_free(c, kind):
    """The next free name for a room with two more workshops of a kind (0.100.417), or None."""
    from fortress_quarter import EXTRA
    m = _skill(c, 'rooms')
    if not m.get('quarter_mode') or kind in NO_EXTRA:
        return None
    return next((n for n in EXTRA if n not in (m.get('extra_shops') or {})), None)


def shop_sooner(c, subject):
    name = _room_next(c, _shop_rooms(subject))
    m = _skill(c, 'rooms')
    if not name:
        if not _extra_free(c, subject):
            raise RuntimeError('no room is left for another %s' % subject)
        name = _extra_free(c, subject)
        m.setdefault('extra_shops', {})[name] = subject
    m['urgent_rooms'] = sorted(set(m.get('urgent_rooms') or []) | {name})
    m['asked_rooms'] = sorted(set(m.get('asked_rooms') or []) | {name})
    return 'the room with another %s (%s) is dug next' % (subject, name)


TRADED = {'stone': 'stone', 'iron': 'iron', 'steel': 'steel', 'leather': 'leather', 'cooking goods': 'food'}
VECTOR = {'stone': 'BOULDER', 'iron': 'BAR', 'steel': 'BAR', 'leather': 'SKIN_TANNED', 'cloth': 'CLOTH', 'thread': 'THREAD', 'wood': 'WOOD'}


def _store(f, key):
    return ((f or {}).get('in_store') or {}).get(key) or 0


def hall_sooner(c, subject):
    m = _skill(c, 'rooms')
    m['asked_rooms'] = sorted(set(m.get('asked_rooms') or []) | {subject})
    return 'the %s is dug next, before its turn' % subject


# What a fort with nothing left to do may begin of its own will, though its numbers do not ask for it yet (0.100.407).
AMBITIONS = (
    ('library', 'a library, with shelves and desks, for those who long to learn and think'),
    ('garden', 'a statue garden: a hall of statues to walk among, which lifts every heart that passes'),
    ('homes3', 'thirteen more private bedrooms, ready for newcomers and children'),
    ('homes4', 'thirteen more private bedrooms still'),
    ('catacomb', 'a catacomb of eighteen tombs, so nobody who dies lies unburied'),
    ('jail_hall', 'a jail, before the first crime'),
    ('brewery', 'two more stills in a brewery'),
    ('array1', 'three carpenter\'s workshops in a row'),
    ('array2', 'three mason\'s workshops in a row'),
    ('array3', 'three jeweller\'s workshops in a row'),
    ('array4', 'two more forges and a wood furnace'),
    ('mess7', 'a seventh dining hall, so nobody eats standing'),
    ('mess8', 'an eighth dining hall'),
    *(('garden%d' % n, 'another garden of statues, for the masons to carve and everybody to admire') for n in range(2, 7)))


def undug(c, most=0):
    """Whether a room asked for is not begun yet. (The backlog of the last pass still counted a room dug since, and the council
    chose twelve more miners for a fort with nothing to dig, 0.100.409.)"""
    m = _skill(c, 'rooms')
    records = m.get('rooms') or {}
    return sum((records.get(n) or {}).get('status') in (None, 'digging') for n in m.get('wanted') or []) > most


def ambitions(c, most_undug=0):
    """The halls nobody has asked for that this fort could begin now."""
    m = _skill(c, 'rooms')
    if not m.get('quarter_mode') or undug(c, most_undug):
        return []
    records = m.get('rooms') or {}
    if (records.get('deep_hall') or {}).get('status') != 'done':
        return []
    asked = set(m.get('asked_rooms') or []) | set(m.get('unplaced') or [])
    # 0.100.410: the first choice was thirteen more bedrooms, with 31 beds for fourteen dwarves: offered only when beds run low.
    from fortress_rooms import SPARE_BEDROOMS, bedrooms_coming
    heads = ((_skill(c, 'moods').get('last') or {}).get('citizens')) or 0
    roomy = heads and bedrooms_coming(c.a.get('skills') or {}) >= heads + SPARE_BEDROOMS
    return [(n, what) for n, what in AMBITIONS if (records.get(n) or {}).get('status') is None and n not in asked
            and not (roomy and n.startswith('homes'))]


def next_room(c, subject):
    """The council chooses what to build when nothing needs building: the best use of idle picks."""
    from fortress_workaround import choose
    may = ambitions(c, 2 if subject == 'hands' else 0)
    if not may:
        raise RuntimeError('every hall this fort could begin is begun')
    skills = c.a.get('skills') or {}
    last = (skills.get('moods') or {}).get('last') or {}
    from fortress_rooms import beds_coming
    facts = {'dwarves': last.get('citizens'), 'beds': beds_coming(skills), 'longed_for': (last.get('needs') or [])[:8],
             'note': 'nothing is stuck: the miners are idle and every planned room is done; which hall serves the dwarves best next?'}
    name, why = choose(c, 'next_room', 'fort', [(n, None, 0, what) for n, what in may], facts)
    c.loop.event('ambition_chosen', room=name, why=why, offered=[n for n, _ in may])
    m = _skill(c, 'rooms')
    m['asked_rooms'] = sorted(set(m.get('asked_rooms') or []) | {name})
    _skill(c, 'resilience')['extra_miners'] = (_skill(c, 'resilience').get('extra_miners') or 0) // 2   # Idle picks: fewer are wanted.
    return 'nothing needs digging, so the council begins %s' % dict(may)[name]


COOKS = (ROOT / 'lua' / 'cooks.lua').read_text(encoding='utf-8')


def hall_for_stone(c):
    """0.100.467: the workshops want stone and no quarry may be dug: a hall the fort can use is begun, and its rock is the stone."""
    if undug(c, 0):
        return 'the rooms already marked will give it'
    return next_room(c, 'hands')


def another_hall(c, subject):
    return next_room(c, 'hands')


def set_cooks(c, snapshot):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': True, 'want': max(1, (snapshot.get('citizens') or 0) // 40)}
    out = c.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + COOKS)
    got = json.JSONDecoder().raw_decode(out.split('COOKS_RESULT:', 1)[1].lstrip())[0]
    if got.get('set'):
        c.loop.event('cooks_chosen', cooks=got.get('cooks'), kitchens=got.get('kitchens'), meals=got.get('meals'), good_meals=got.get('good'))
    return got


def one_cook(c, subject):
    _skill(c, 'food')['chosen_cooks'] = True
    if getattr(c, 'steward', None) and getattr(c, 'snapshot', None):
        set_cooks(c, c.snapshot)
    return 'only the best cook works the kitchens from now on, to learn the trade: a good meal is one worth more than twenty'


def _next_mess(c):
    from fortress_quarter import MESS
    records = _skill(c, 'rooms').get('rooms') or {}
    asked = _skill(c, 'rooms').get('asked_rooms') or []
    unplaced = _skill(c, 'rooms').get('unplaced') or []
    return next((n for n in MESS if (records.get(n) or {}).get('status') is None and n not in asked), None) if not any(n in unplaced for n in MESS) else None


def more_seats(c, subject):
    name = _next_mess(c)
    if not name:
        raise RuntimeError('every dining hall there is a place for is begun')
    m = _skill(c, 'rooms')
    m['asked_rooms'] = sorted(set(m.get('asked_rooms') or []) | {name})
    return 'another dining hall with a chair at every table is dug next'


def more_cups(c, subject):
    from fortress_rules import game_now
    from fortress_stocks import ask
    people = ((_skill(c, 'moods').get('last') or {}).get('citizens')) or 10
    ask(c, 'goblet', people, (game_now(c.snapshot) if getattr(c, 'snapshot', None) else 0) + SEASON)
    return 'a second cup for every dwarf is made, for the chests of the halls'


def gather_fresh(c, subject):
    _skill(c, 'food')['fresh'] = True
    _skill(c, 'forage').pop('checked_at', None)
    return 'bushes that can go into a pot are gathered for the kitchen while it has little to cook, however full the larder'


def drill_squad(c, subject):
    # 0.100.449: one squad more than there are, not 'one': with two there already it had changed nothing. One for every 25 at most.
    d = _skill(c, 'defence')
    have = ((d.get('last') or {}).get('volunteers') or {}).get('squads') or 0
    people = (_skill(c, 'moods').get('last') or {}).get('citizens') or 0
    d['volunteers_extra'] = max(1, min(have + 1, people // 25))
    return 'those who long to drill get a squad of their own; they train by turns and keep to their trades between'


def barracks_ready(c):
    records = _skill(c, 'rooms').get('rooms') or {}
    return any((r or {}).get('status') == 'done' for n, r in records.items() if n.startswith(('barracks', 'drill')))


def fine_food(c, subject):
    _skill(c, 'trade').setdefault('raised', {})['food'] = {'want': 40 * 14, 'score': 97, 'urgent': 60}
    return 'fine food stands high on the list for the next caravans'


def unanswered(c):
    """A complaint two dwarves in five share, that no rule here answers, is told once."""
    last = (_skill(c, 'moods').get('last') or {})
    told = _skill(c, 'bottleneck').setdefault('complaints_told', [])
    for thought, n in last.get('bad_thoughts') or []:
        if thought not in COMPLAINTS and thought not in KNOWN and thought not in told and n >= max(5, 0.4 * (last.get('citizens') or 0)):
            told.append(thought)
            c.loop.event('complaint_unanswered', thought=thought, dwarves=n, of=last.get('citizens'))


HANDS = (ROOT / 'lua' / 'hands.lua').read_text(encoding='utf-8')


def idle_work(c, snapshot, now):
    """Those who do nothing are put to the smoothing, engraving and gathering that waits (lua/hands.lua, 0.100.421)."""
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': not getattr(c, 'dry_run', False)}
    out = c.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + HANDS)
    got = json.JSONDecoder().raw_decode(out.split('HANDS_RESULT:', 1)[1].lstrip())[0]
    if got.get('added') or got.get('taken_off'):
        c.loop.event('hands_shared', added=got.get('added'), taken_off=got.get('taken_off'), idle=got.get('idle'), of=got.get('adults'),
                     in_company=got.get('company'), waiting=got.get('waiting'))
    return got


CRAFTERS = (ROOT / 'lua' / 'crafters.lua').read_text(encoding='utf-8')


def craft_turns(c, subject):
    _skill(c, 'bottleneck')['craft_turns'] = {'on': True}
    return 'the craftsdwarfs\' workshop is kept for those who long most to make something, twelve at a time, with work laid out for them'


def craft_wants(skills, logs, boulders):
    """What is laid out for those whose turn it is (0.100.440): wood while plenty lies about, else stone; nothing when the turns are off."""
    turns = (skills.get('bottleneck') or {}).get('craft_turns') or {}
    if not turns.get('on') or not (turns.get('last') or {}).get('chosen'):
        return {}
    return {'crafts': 5} if (logs or 0) >= 150 else {'stone_crafts': 5} if (boulders or 0) >= 100 else {}


def set_crafters(c, snapshot):
    from fortress_autonomy import lua_string
    turns = _skill(c, 'bottleneck')['craft_turns']
    if need_share(c.a.get('skills') or {}, 'CraftObject') < 0.25:      # Most have had their turn.
        turns['on'] = False
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': not getattr(c, 'dry_run', False), 'on': turns['on']}
    out = c.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + CRAFTERS)
    turns['last'] = json.JSONDecoder().raw_decode(out.split('CRAFTERS_RESULT:', 1)[1].lstrip())[0]
    if not turns['on']:
        _skill(c, 'bottleneck').pop('craft_turns')
        c.loop.event('craft_turns_over', last=turns['last'])


def upkeep(c, snapshot, now):
    """Remedies that must be kept up as dwarves come and go, once a day."""
    memory = _skill(c, 'bottleneck')
    unanswered(c)
    if 'save' in snapshot and now - memory.get('hands_at', -10 ** 9) >= DAY:
        memory['hands_at'] = now
        memory['hands'] = idle_work(c, snapshot, now)
    if 'save' in snapshot and memory.get('craft_turns') and now - memory.get('crafters_at', -10 ** 9) >= DAY:
        memory['crafters_at'] = now
        set_crafters(c, snapshot)
    if _skill(c, 'food').get('chosen_cooks') and now - memory.get('cooks_at', -10 ** 9) >= DAY:
        memory['cooks_at'] = now
        memory['cooks'] = set_cooks(c, snapshot)


def export_more(c, subject):
    m = _skill(c, 'trade')
    m['export_mark'] = min(120, m.get('export_mark', 20) + 40)
    m['generous'] = True
    return 'up to %d trinkets go to the depot for every caravan, and the merchants are given far more than they ask, so the home country hears of the fort' % m['export_mark']


def more_wares(c, subject):
    m = _skill(c, 'trade')
    m['wares'] = min(3.0, m.get('wares', 1.0) + 1.0)
    return '%d times as many trinkets are made to be sent out' % m['wares']


def undump(c, subject):
    levers = _skill(c, 'stonestore').setdefault('levers', {})
    levers['keep_loose'] = min(400, levers.get('keep_loose', 80) + 80)
    _skill(c, 'stonestore').pop('checked_at', None)
    return '%d boulders are kept out of the dump for the workshops' % levers['keep_loose']


def unreserve(c, subject):
    _skill(c, 'stonestore').setdefault('levers', {})['flux_free'] = True
    _skill(c, 'stonestore').pop('checked_at', None)
    return 'the stone kept back for steel is given to the masons'


def buy(c, subject):
    _skill(c, 'trade').setdefault('raised', {})[TRADED[subject]] = {'want': 100, 'score': 99}
    return '%s stands first on the list for the next caravan' % subject


def ask_less(c, subject):
    now = (getattr(c, 'snapshot', None) or {})
    from fortress_rules import game_now
    _skill(c, 'bottleneck').setdefault('resting', {})[VECTOR[subject]] = (game_now(now) if now else 0) + 14 * DAY
    return 'no new work that needs %s is asked for in the next fortnight, so what comes in can gather' % subject


def resting(c, snapshot):
    from fortress_rules import game_now
    now = game_now(snapshot) if 'tick' in snapshot else 0
    return {k: True for k, until in (_skill(c, 'bottleneck').get('resting') or {}).items() if until > now}


def smooth_later(c, subject):
    _skill(c, 'rooms')['smooth_later'] = True
    return 'halls are smoothed only when little is left to dig'


def miners_only_dig(c, subject):
    _skill(c, 'metal')['miners_only_dig'] = True
    if getattr(c, 'steward', None) and getattr(c, 'snapshot', None):
        from fortress_skills import miners
        miners(c.steward, c.snapshot, 0, True, only_dig=True)     # At once; the watchdog keeps it up day by day.
    return 'smoothing and plant gathering are left to those without a pick'


def dig_ahead(c, subject):
    m = _skill(c, 'rooms')
    m['dig_ahead'] = min(240, m.get('dig_ahead', 60) + 60)
    return 'rooms are marked further ahead: %d tiles for each miner' % m['dig_ahead']


# Whether a way can do anything here: the model is offered only what a player could do now.
KINDS = ('complaint', 'need_unmet', 'hall_missed', 'no_newcomers', 'digging_slow', 'miners_elsewhere', 'material_short', 'shop_full', 'idle_hands')
FITS = {
    ('digging_slow', 'more_miners'): lambda c, s, f: (f.get('spare_picks') or 0) > 0,
    ('idle_hands', 'another_hall'): lambda c, s, f: bool(ambitions(c, 2)),
    ('idle_hands', 'more_wares'): lambda c, s, f: _skill(c, 'trade').get('wares', 1.0) < 3.0,
    ('idle_hands', 'more_miners'): lambda c, s, f: (f.get('spare_picks') or 0) > 0,
    ('digging_slow', 'forge_picks'): lambda c, s, f: (f.get('forges') or 0) > 0 and ((f.get('iron_bars') or 0) > 0 or
                                                                                    (f.get('smelters') and f.get('iron_ore'))),
    ('digging_slow', 'metal_first'): lambda c, s, f: not (f.get('forges') and f.get('smelters')) and bool(
        _room_next(c, ('hall3', 'foundry', 'smithy'))),
    ('digging_slow', 'buy_picks'): lambda c, s, f: 'pick' not in (_skill(c, 'trade').get('raised') or {}),
    ('miners_elsewhere', 'smooth_later'): lambda c, s, f: any(j.startswith(('Smooth', 'Detail')) for j in f.get('what_they_do_instead') or [])
        and not _skill(c, 'rooms').get('smooth_later'),
    ('miners_elsewhere', 'miners_only_dig'): lambda c, s, f: not _skill(c, 'metal').get('miners_only_dig'),
    ('material_short', 'undump'): lambda c, s, f: s == 'stone' and _store(f, 'marked_for_dump') >= 5,
    ('material_short', 'unreserve'): lambda c, s, f: s == 'stone' and _store(f, 'reserved') >= 10,
    ('material_short', 'buy'): lambda c, s, f: s in TRADED and TRADED[s] not in (_skill(c, 'trade').get('raised') or {}),
    ('material_short', 'gather_fresh'): lambda c, s, f: s == 'cooking goods' and bool((_skill(c, 'forage').get('edible_shrubs') or 0) >= 10),
    ('material_short', 'ask_less'): lambda c, s, f: s in VECTOR and _store(f, 'free') < 10,
    ('complaint', 'more_seats'): lambda c, s, f: COMPLAINTS.get(s) == 'more_seats' and bool(_next_mess(c)),
    ('complaint', 'more_cups'): lambda c, s, f: COMPLAINTS.get(s) == 'more_cups',
    ('need_unmet', 'one_cook'): lambda c, s, f: s == 'EatGoodMeal' and (f.get('kitchens') or 0) > 0,
    ('need_unmet', 'fine_food'): lambda c, s, f: s == 'EatGoodMeal',
    # Only with hands to spare: a drilling dwarf does no other work meanwhile.
    ('need_unmet', 'drill_squad'): lambda c, s, f: s == 'MartialTraining' and barracks_ready(c) and (f.get('dwarves_idle_percent') or 0) >= 15,
    ('need_unmet', 'craft_turns'): lambda c, s, f: s == 'CraftObject' and bool((((_skill(c, 'bottleneck').get('looks') or [{}])[-1].get('shops') or {}).get('Craftsdwarfs') or {}).get('built')),
    ('need_unmet', 'export_more'): lambda c, s, f: s == 'AcquireObject',
    ('need_unmet', 'more_wares'): lambda c, s, f: s == 'AcquireObject',
    ('build_idle', 'next_room'): lambda c, s, f: bool(ambitions(c)),
    # With nothing planned, neither more diggers nor more crews make work (0.100.404).
    ('build_idle', 'more_miners'): lambda c, s, f: undug(c),
    ('build_idle', 'more_crews'): lambda c, s, f: undug(c),
    ('build_idle', 'hurry_mine'): lambda c, s, f: not any((r or {}).get('status') == 'breached' for n, r in
                                                        (_skill(c, 'rooms').get('rooms') or {}).items() if n.startswith('mine')),
    ('shop_full', 'shop_sooner'): lambda c, s, f: bool(_room_next(c, _shop_rooms(s)) or _extra_free(c, s)),
}
