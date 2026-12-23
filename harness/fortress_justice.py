"""Justice (0.100.2, interrogation 0.100.6; the owner, 2026-12-08 22:35: "make sure the dungeon is always on its
own floor. build your plan to fix the justice system, probe dfhack to find out what it
can do, also appoint a hammerer when we hit a metric that makes sense, and that job
becomes available").

What the fort had: a sheriff and a captain of the guard, and a jail of six chains in a
wing of the civic floor beside the refuse pile. 196 cases waited for trial and none was
ever judged, and the one sentence passed waited for an officer, both officers lying
wounded. DFHack has no command to interrogate or convict (its `justice` script only lists
and pardons); the game's own records (crimes, the punishments waiting, the restraints)
can be read and kept.

What this does, once a game day:
  * The jail on a floor of its own: the first level above the old fort with no open
    ground within 22 tiles of the central stair (and the stair beneath it) is chosen
    once; the jail is dug there, a hall of 13 by 13 under one Dungeon zone with a chain
    for every ten dwarves (six to sixteen). Once it stands, the old jail on the civic
    floor is taken down (its chains back to the stores).
  * The record, kept for the overseer and the chronicle: open cases by kind, sentences
    waiting and served, restraints, the officers and whether they can serve.
  * The hammerer: appointed (through the nobles service) only once the office exists and
    stands empty, the fort has 100 dwarves, a murder stands on the record, and the jail
    on its own floor has its chains: the hammer is for the gravest crimes, and a hammering
    needs a free restraint (without one it falls back to a beating).
"""
import json
import math
import re

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'justice.lua').read_text(encoding='utf-8')
UI_SOURCE = (ROOT / 'lua' / 'justice_ui.lua').read_text(encoding='utf-8')
DAY = 1200
WATCH = 300                 # Ticks between looks at who eats, drinks and sleeps.
RADIUS = 22                 # Nothing else open this near the stair on the jail's floor.
HALL = 13                   # The jail hall, tiles a side.
CHAIN_SPOTS = [(u, v) for v in (4, 7, 10, 13) for u in (-5, -2, 1, 4)]   # Sixteen at most, three apart.
HAMMERER_POPULATION = 100
GUARD_SIZE = 4             # Guards under the captain of the guard.
GUARD_FROM = 50            # Citizens before the fort keeps a guard (the captain's office comes at 50).
# The undead among us (0.100.81; owner, 2026-12-11: "if the suspicion score rises above a value that makes
# sense, this character should be interrogated about the relevant crimes, the captain of the guard must have a
# high social skill for this to be successful"). A citizen never seen to eat, drink or sleep is questioned only
# once the fort's suspicion has built to VAMPIRE_QUESTION_AT: listing takes 25, and a suspect noticed by a
# few unskilled dwarves for a few days stays near 250-450, while one the hold keeps seeing for weeks climbs past
# a thousand. Only the captain of the guard questions them, and only with a social skill (reading intent
# twice, intimidation, flattery, consoling, pacifying, persuasion: the nobles service's count) of
# CAPTAIN_SOCIAL_MIN and above the suspect's own deceit. Asked again a season later while the suspicion holds.
VAMPIRE_TELL = 'never seen to eat, drink or sleep'
VAMPIRE_QUESTION_AT = 1000
CAPTAIN_SOCIAL_MIN = 40
# 0.100.432: a body drained of blood says that a vampire is in the hold: nobody waits for suspicion to climb for years. Goden
# Egomkonos was found so at Hallcages in 287 while the one dwarf never seen to eat, drink or sleep in 48 looks stood at 40 points
# of the 1000 wanted, and a captain skilled 23 of the 40 wanted. For a year after such a death whoever is on the list is asked, by
# the captain there is, and asked again each month.
QUESTION_AT_ONCE = 25
CAPTAIN_SOCIAL_LEAST = 15
MONTH = 33600
YEAR = 403200
SEASON = 100800


def undead_suspect(sus):
    return any(VAMPIRE_TELL in str(t) for t in sus.get('tells') or [])


def drained_lately(controller, now):
    """How many of the fort's own were found drained of blood within a year."""
    try:
        cast = controller.saga.data.get('cast') or {}
    except Exception:
        return 0
    deaths = [p.get('death') or {} for p in cast.values() if isinstance(p, dict)]
    return sum(1 for d in deaths if d.get('cause') == 'DRAIN_BLOOD' and 0 <= now - ((d.get('year') or 0) * YEAR + (d.get('tick') or 0)) <= YEAR)


def captain_fit(state, least=CAPTAIN_SOCIAL_MIN):
    """The captain of the guard, if one can serve and has the social skill to question the undead."""
    for o in state.get('officers') or []:
        if o.get('role') == 'CAPTAIN_OF_THE_GUARD' and o.get('fit') and (o.get('social') or 0) >= least:
            return o
    return None


def drained_crimes(crimes):
    """The relevant crimes: deaths the fort's records hold as murders whose victims were found drained of
    blood (the drained victims come from the saga's cast, as the Moot hears them)."""
    return [c for c in crimes or [] if c.get('kind') == 'Murder' and c.get('drained')]


def drained_marked(controller, crimes):
    """The fort's crime records, each murder marked with its victim's name when the saga's cast holds that
    victim as found drained of blood (cause DRAIN_BLOOD)."""
    cast = {}
    try:
        cast = controller.saga.data.get('cast') or {}
    except Exception:
        pass
    drained = {}
    for key, person in cast.items():
        if (person.get('death') or {}).get('cause') == 'DRAIN_BLOOD':
            drained[str(person.get('id', key))] = str(person.get('name'))
    out = []
    for c in crimes or []:
        c = dict(c)
        if c.get('kind') == 'Murder' and str(c.get('victim')) in drained:
            c['drained'] = drained[str(c.get('victim'))]
        out.append(c)
    return out


def undead_queue(suspects, memory, now, captain, bar=VAMPIRE_QUESTION_AT, again=SEASON):
    """Suspects of being undead who are due a questioning: suspicion at the bar, the captain able, not asked
    by him within a season."""
    if not captain:
        return []
    asked = memory.get('undead_asked') or {}
    due_ = [x for x in suspects if undead_suspect(x) and (x.get('score') or 0) >= bar
            and now - asked.get(str(x.get('id')), -10 ** 9) >= again]
    return sorted(due_, key=lambda x: (-(x.get('score') or 0), x.get('id')))


def chains_wanted(citizens):
    """A restraint for every ten dwarves (the game's own guide asks a tenth), six to sixteen."""
    return max(6, min(len(CHAIN_SPOTS), math.ceil((citizens or 0) / 10)))


def centre(skills):
    start = __import__('fortress_rooms').deep_start(skills)  # 0.100.156: the stair in use.
    return (__import__('fortress_rooms').mine_x(skills, start), start['y']) if start else None


def candidates(skills):
    """Levels to try for the jail: above the drill hall up to three below the gate, then below the city."""
    from fortress_drill import floor_z as drill_z
    gate = ((skills.get('rooms') or {}).get('gate') or {}).get('z')
    site = (skills.get('city') or {}).get('site') or {}
    zs = []
    top = drill_z(skills)
    if top and gate:
        zs += list(range(top + 1, gate - 2))
    if site.get('bottom_z'):
        zs += list(range(site['bottom_z'] - 1, site['bottom_z'] - 4, -1))
    return zs


def room_name(memory):
    """The jail room's name: 'jail_floor' for the first plan, then one for each level tried (0.100.10)."""
    entry = memory.get('entry') or {}
    return 'jail_floor%d' % entry['z'] if entry.get('z') else 'jail_floor'


def gate_of(skills):
    return ((skills.get('rooms') or {}).get('gate') or {}).get('z')


def jail_levels(skills):
    """Levels to try for the jail (0.100.10): down from the old fort's floors to just above the
    cavern floor; the own-floor test leaves out any with something else near."""
    gate = ((skills.get('rooms') or {}).get('gate') or {}).get('z') or 142
    from fortress_city import cavern_top
    roof = cavern_top(skills)
    # 0.100.391: with no cavern met, 24 levels under the gate, never below the map (118 was Brassvessels' own; on Hallcages'
    # shallow ground, its gate at z47, that left not one level to try and the fort would never have had a jail).
    floor = (((skills.get('delve') or {}).get('cavern') or {}).get('floor_z')) or (roof if roof is not None else max(2, gate - 24))
    taken = quarter_levels(skills)
    return [z for z in range(gate - 6, floor + 2, -1) if z not in taken]


def quarter_levels(skills):
    """The levels the stone quarter and the mine's top take (0.100.245): a jail chosen there is left out of the
    rooms' plan (fortress_rooms.special_floors), so it was never dug. Brassvessels' jail was given level 145, the
    quarter's own top, and its hammerer waited for a jail that never came."""
    rooms = skills.get('rooms') or {}
    mine_z = (((skills.get('quarry') or {}).get('plan') or {}).get('mine_z'))
    if not (rooms.get('quarter') and mine_z):
        return set()
    from fortress_quarter import LEVELS
    top = rooms.get('quarter_top') or (mine_z + LEVELS)
    return set(range(mine_z, max(top, mine_z + LEVELS) + 1))


def layout(skills):
    """The jail floor ('jail_floor'), once its level is chosen; else {}."""
    memory = skills.get('justice') or {}
    z = memory.get('jail_z')
    c = centre(skills)
    if not (z and c):
        return {}
    cx, cy = c
    world = lambda u, v, zz=z: {'x': cx + u, 'y': cy + v, 'z': zz}
    half = HALL // 2
    hall = [world(u, v) for v in range(3, 3 + HALL) for u in range(-half, half + 1)]
    entry = memory.get('entry')
    if entry:
        # The way in (0.100.9): a shaft dug down from a rock tile beside open floor on a level
        # above (the game would not dig up through the stair built at 0.100.4); the hall at its foot.
        ex, ey, top = entry['x'], entry['y'], entry['top']
        tiles = [{'x': ex, 'y': ey, 'z': top, 'dig': 'DownStair'}]
        tiles += [{'x': ex, 'y': ey, 'z': zz, 'dig': 'UpDownStair'} for zz in range(top - 1, z, -1)]
        tiles += [{'x': ex, 'y': ey, 'z': z, 'dig': 'UpStair'}, {'x': ex, 'y': ey + 1, 'z': z}, {'x': ex, 'y': ey + 2, 'z': z}]
        hall = [{'x': ex + u, 'y': ey + v, 'z': z} for v in range(3, 3 + HALL) for u in range(-half, half + 1)]
        tiles += hall
        cx, cy = ex, ey
        world = lambda u, v, zz=z: {'x': cx + u, 'y': cy + v, 'z': zz}
    else:
        # The way in (0.100.4): a stone up-stair built beside the central stair, the down-stair dug above it.
        tiles = [dict(world(0, 1), dig='DownStair'), world(0, 2)] + hall
    chains = chains_wanted(memory.get('citizens'))
    zone = {'x': cx - half, 'y': cy + 3, 'z': z, 'w': HALL, 'h': HALL, 'code': 'j', 'type': 'Dungeon'}
    name = room_name(memory)
    # 0.100.97 (the owner's rules): the way in ends at a door; the hall is walled all round.
    return {name: {'name': name, 'tiles': tiles, 'zones': [zone], 'finish': True,
                           'furniture': [dict(world(0, 2), type='Door')] +
                                        [dict(world(u, v), type='Chain') for u, v in CHAIN_SPOTS[:chains]],
                           'label': 'the jail, on a floor of its own (%d chains)' % chains}}


def run(steward, snapshot, payload):
    from fortress_autonomy import lua_string
    payload = dict(payload, save=snapshot['save'], site=snapshot['site'])
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'JUSTICE_RESULT:' not in output:
        raise RuntimeError('No justice receipt: ' + output[:600])
    return json.JSONDecoder().raw_decode(output.split('JUSTICE_RESULT:', 1)[1].lstrip())[0]


def hammerer_ok(memory, state, citizens, jail_done, peak=None):
    """The metric for a hammerer: the office exists and is empty, a hundred dwarves (ever: 0.100.64, a
    milestone reached stays reached after losses), a murder on the record, and the jail on its own floor
    with its chains (for the dwarves there are now)."""
    return bool(state.get('hammerer_office') and state.get('hammerer_free')
                and max(citizens or 0, peak or 0) >= HAMMERER_POPULATION
                and (state.get('murders') or 0) > 0 and jail_done
                and (state.get('chains') or 0) >= chains_wanted(citizens))


AGENT_PATTERNS = (re.compile(r"corrupted (\S+ \S+) in order"),
                  re.compile(r"\d+, (\S+ \S+) (?:plotted|began|attempted)"))
NOT_A_NAME = ('subject', 'unidentified', 'creature', 'the ', 'an ')


def agents_named(details):
    """Fort members an interrogation names as corrupted agents or plotters (0.100.13), from the
    report's own words: 'corrupted Ast Gorgedeeps in order to...', '..., Udib Gateflashes plotted to'."""
    names = []
    for d in details or []:
        for pat in AGENT_PATTERNS:
            for m in pat.finditer(d):
                n = m.group(1)
                if any(w in n.lower() for w in NOT_A_NAME) or not n.split()[1][:1].isupper():
                    continue
                if n not in names:
                    names.append(n)
    return names


# 0.100.18 convicted confessed cases by marking the game's crime record 'sentenced': no punishment ever followed
# (Brassvessels 2026-12-18: 14 sentenced, 0 punished). 0.100.234: convictions go through the game's own Justice
# screen instead (justice_ui.lua), where the game sets the sentence, and witness-named cases are tried too.
CONVICT = False
CONVICT_UI = True
MIN_MURDER, MIN_OTHER = 2, 3   # Different witnesses naming the same living suspect (or his own confession).


def convict_ui(steward, snapshot, unfit=()):
    """One conviction on the Justice screen; returns the receipt, with the previous run's outcome in 'previous'.
    0.100.247: a dwarf already found out (a vampire, necromancer or werebeast: `unfit`) is convicted on MIN_MURDER
    witnesses for any crime; Brassvessels' chained vampire had 23 cases named by two witnesses left untried."""
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'min_murder': MIN_MURDER, 'min_other': MIN_OTHER,
               'unfit': sorted(int(u) for u in unfit or ())}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + UI_SOURCE)
    if 'JUSTICE_UI:' not in output:
        raise RuntimeError('No justice screen receipt: ' + output[:300])
    return json.JSONDecoder().raw_decode(output.split('JUSTICE_UI:', 1)[1].lstrip())[0]


def conviction_line(previous):
    """The chronicle's line for a conviction made on the Justice screen, or ''."""
    if (previous or {}).get('result') != 'convicted':
        return ''
    sentence = ', '.join(x for x in (
        'death' if previous.get('death') else '',
        '%d hammerstrikes' % previous['hammer'] if previous.get('hammer') else '',
        'a beating' if previous.get('beating') else '',
        'prison (%s)' % previous['prison'] if previous.get('prison') else '') if x)
    return 'Justice: %s is convicted of %s on the word of %d witness%s%s.' % (
        previous.get('name') or 'a dwarf', (previous.get('title') or 'a crime').lower(), previous.get('witnesses') or 0,
        '' if previous.get('witnesses') == 1 else 'es',
        '; the sentence: %s' % sentence if sentence else '; the sentence is the law\'s to set and the guard\'s to carry out')


def conviction_next(memory, now):
    """The next confessed case to convict (0.100.18): a living accused on the map who confessed it
    himself; one a game day; never the same case twice. Returns (crime_id, unit_id, name) or None."""
    if now - memory.get('convicted_at', -10 ** 9) < DAY:
        return None
    done = set(memory.get('convicted_cases') or [])
    for case in memory.get('cases') or []:
        if case['crime_id'] in done:
            continue
        for n in case.get('named') or []:
            if n.get('by') == 'confession' and n.get('here') and n.get('id') is not None:
                return case['crime_id'], n['id'], n['name']
    return None


def cases_ready(state, memory):
    """Crimes awaiting trial that the witness reports or a confession name someone for (0.100.12).
    Keeps memory['cases'] (the living accused, for the overseer) and returns the cases not told
    before, with one line telling them. Conviction stays the overseer's own act."""
    told = memory.setdefault('cases_told', [])
    ready = []
    for case in state.get('trial_cases') or []:
        named = [n for n in case.get('named') or [] if n.get('name') and not n.get('dead')]
        if named:
            ready.append({'crime_id': case.get('id'), 'crime': case.get('crime') or 'crime', 'year': case.get('year'),
                          'named': [{'id': n.get('id'), 'name': n['name'], 'citizen': n.get('citizen'),
                                     'here': n.get('here'), 'by': n.get('by') or 'a witness'} for n in named]})
    if 'trial_cases' in state:
        memory['cases'] = ready[:40]
    fresh = [c for c in ready if c['crime_id'] not in told]
    if not fresh:
        return [], ''
    memory['cases_told'] = (told + [c['crime_id'] for c in fresh])[-400:]
    line = 'Justice: cases ready for trial: %s.' % '; '.join(
        '%s (%s) against %s' % (c['crime'].lower(), c['year'], ', '.join(
            '%s (%s)' % (n['name'].split(',')[0], 'by own confession' if n['by'] == 'confession'
                         else 'named by ' + n['by'].split(',')[0]) for n in c['named'])) for c in fresh[:6])
    return fresh, line


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('justice', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    # The watch for who eats, drinks and sleeps (0.100.5): a look every quarter of a day.
    watch = memory.setdefault('watch', {})
    if due(watch, now, WATCH):
        try:
            run(controller.steward, snapshot, {'mode': 'watch'})
        except Exception as exc:
            controller.loop.event('justice_failed', error=str(exc)[:300])
    if not due(memory, now, DAY):
        return None
    citizens = snapshot.get('citizens') or 0
    memory['citizens'] = citizens
    messages = []
    try:
        records = ((skills.get('rooms') or {}).get('rooms') or {})
        # A jail level that flooded is given up (0.100.10: level 138 was wet soil), and another chosen.
        if memory.get('jail_z') and (records.get(room_name(memory)) or {}).get('status') == 'flooded':
            memory.setdefault('bad_levels', []).append(memory['jail_z'])
            controller.loop.event('jail_floor_flooded', z=memory['jail_z'])
            messages.append('Justice: the jail\'s %s is wet; another level is sought.' % __import__('fortress_rules').level_name(memory['jail_z'], None))
            for k in ('jail_z', 'entry', 'below_z'):
                memory.pop(k, None)
        # A jail level the quarter has taken is given up before it is begun (0.100.245).
        if memory.get('jail_z') in quarter_levels(skills) and not (records.get(room_name(memory)) or {}).get('status'):
            memory.setdefault('bad_levels', []).append(memory['jail_z'])
            controller.loop.event('jail_level_taken', z=memory['jail_z'])
            messages.append('Justice: the jail\'s %s belongs to the quarter; another level is sought.' % __import__('fortress_rules').level_name(memory['jail_z'], None))
            for k in ('jail_z', 'entry', 'below_z'):
                memory.pop(k, None)
        # Or one at or under the cavern that was met since (0.100.400: Hallcages' was chosen five levels below its roof).
        from fortress_city import cavern_top
        roof = cavern_top(skills)
        if roof is not None and memory.get('jail_z') is not None and memory['jail_z'] < roof + 2 and \
                (gate_of(skills) or 0) > roof and not (records.get(room_name(memory)) or {}).get('status'):
            memory.setdefault('bad_levels', []).append(memory['jail_z'])
            controller.loop.event('jail_level_in_cavern', z=memory['jail_z'], cavern=roof)
            for k in ('jail_z', 'entry', 'below_z'):
                memory.pop(k, None)
        if not memory.get('entry'):
            c = centre(skills)
            zs = [z for z in jail_levels(skills) if z not in (memory.get('bad_levels') or [])]
            if c and not zs:
                memory['no_jail_level'] = True   # The main fortress keeps the jail among its halls (jail_hall).
            if c and zs:
                found = run(controller.steward, snapshot, {'mode': 'entry', 'cx': c[0], 'cy': c[1], 'r': 80, 'zs': zs,
                                                           'levels_of': {str(z): [z + 1, z + 2, z + 3] for z in zs}})
                if found.get('entry'):
                    memory['entry'] = found['entry']
                    memory['jail_z'] = found['entry']['z']
                    memory.pop('no_jail_level', None)
                    controller.loop.event('jail_floor_chosen', z=memory['jail_z'], entry=found['entry'])
                    messages.append('Justice: the jail is to have %s to itself, dry stone, reached by a shaft from %s.' % (
                        __import__('fortress_rules').level_name(memory['jail_z'], None), __import__('fortress_rules').level_name(found['entry']['top'], None)))
                else:
                    memory['no_jail_level'] = True
        jail_done = 'done' in ((records.get(room_name(memory)) or {}).get('status'), (records.get('jail_hall') or {}).get('status'))
        payload = {'mode': 'state', 'act': True, 'reports_from': memory.get('reports_from', 0)}
        # Once (0.100.14): read every report again for the agents it names; the confessions kept
        # only twelve findings each, and the long ones named their agents further down.
        told_upto = memory.get('reports_from', 0)
        if not memory.get('agents_rescanned'):
            payload['reports_from'] = 0
        if 'agents' not in memory:  # Backfill from the confessions already kept (0.100.13).
            memory['agents'] = []
            for c in memory.get('confessions') or []:
                for n in agents_named(c.get('details')):
                    if n not in memory['agents']:
                        memory['agents'].append(n)
        if memory.get('agents'):
            payload['agents'] = memory['agents'][-40:]  # Named in confessions (0.100.13).
        if citizens >= GUARD_FROM:
            payload['guard'] = GUARD_SIZE  # The fortress guard (0.100.7).
        if jail_done and memory.get('jail_z') is not None:
            payload['retire_z'] = memory['jail_z']
            # 0.100.279: a jail room the plans still hold (the civic district's jail wing) keeps its zone; only the
            # old civic floor's jail is retired (year 277: the district jail's zone was laid and taken down every few
            # minutes, chains and all, 28 times in an hour).
            rooms = ((controller.a.get('skills') or {}).get('rooms') or {}).get('rooms') or {}
            payload['keep_zones'] = sorted({r['zone'] for n, r in rooms.items()
                                            if isinstance(r, dict) and isinstance(r.get('zone'), int)
                                            and n != 'civic_jail'})
        state = run(controller.steward, snapshot, payload)
    except Exception as exc:
        controller.loop.event('justice_failed', error=str(exc)[:300])
        return None
    if state.get('stair') == 'planned':
        controller.loop.event('jail_stair_planned', at=payload.get('stair'))
        messages.append('Justice: a stone stair is to be built up to the jail\'s floor.')
    if state.get('guard_captain'):
        controller.loop.event('guard_captain_placed', captain=state['guard_captain'])
        messages.append('Justice: %s takes the lead of the fortress guard, so the sentences can be carried out.' % (
            state['guard_captain'].split(',')[0]))
    if state.get('guard_added'):
        controller.loop.event('fortress_guard', made=bool(state.get('guard_made')), added=state['guard_added'])
        messages.append('Justice: %s %s the fortress guard under the captain of the guard (off duty at their trades; for the jail\'s work).' % (
            ', '.join(n.split(',')[0].split(' "')[0] for n in state['guard_added']), 'formed' if state.get('guard_made') else 'joined'))
    if state.get('retired'):
        controller.loop.event('old_jail_retired', zones=state['retired'])
        messages.append('Justice: the old jail on the civic floor is taken down; the jail stands on its own floor.')
    from fortress_rules import milestone_citizens
    memory['hammerer_ok'] = hammerer_ok(memory, state, citizens, jail_done, milestone_citizens(controller, snapshot))
    memory['hammerer_why'] = {'office': bool(state.get('hammerer_office')), 'free': bool(state.get('hammerer_free')),
                              'peak': milestone_citizens(controller, snapshot), 'murders': state.get('murders'),
                              'jail_done': bool(jail_done), 'chains': state.get('chains'),
                              'chains_wanted': chains_wanted(citizens)}
    before = memory.get('last') or {}
    memory['last'] = {k: state.get(k) for k in ('cases', 'open', 'sentenced', 'murders', 'punishments', 'waiting',
                                                 'in_prison', 'chains', 'cages', 'dungeons', 'officers',
                                                 'hammerer_office', 'hammerer_free')}
    # The suspicious (0.100.5): told once each, as the sheriff's ledger would note them.
    noted = memory.setdefault('noted', {})
    suspects = state.get('suspects') if isinstance(state.get('suspects'), list) else []
    memory['suspects'] = suspects[:40]
    fresh = []
    for sus in suspects:
        key = str(sus.get('id'))
        tells = sorted(sus.get('tells') or [])
        if noted.get(key) != tells:
            noted[key] = tells
            fresh.append(sus)
    if fresh:
        controller.loop.event('suspects_noted', suspects=fresh[:12])
        lines = ['%s (%s): %s%s' % (f['name'].split(',')[0], (f.get('profession') or '').lower(), '; '.join(f['tells']),
                                    (', noticed by ' + ', '.join(f['noticed_by'])) if f.get('noticed_by') else '') for f in fresh[:6]]
        messages.append('Justice: the sheriff\'s ledger notes %s.' % ' | '.join(lines))
    # The interrogation reports (0.100.6): each new one told once, for the overseer and the chronicle.
    count = state.get('report_count')
    if isinstance(count, int):
        if count < memory.get('reports_from', 0):
            memory['reports_from'] = 0  # The game was reloaded: its list starts again.
        else:
            for r in state.get('reports') or []:
                if (r.get('index') or 0) < told_upto:  # Already told: harvest the agents only.
                    for n in agents_named(r.get('details')):
                        if n not in memory.setdefault('agents', []):
                            memory['agents'].append(n)
                    continue
                subject = (r.get('title') or '').replace('Interrogation Report: ', '').split(',')[0].strip().strip('"')
                found = [d for d in r.get('details') or [] if 'no new pertinent' not in d.lower()]
                controller.loop.event('interrogation_report', subject=subject, officer=r.get('officer'),
                                      details=r.get('details'), confessed_crimes=r.get('confessed_crimes'),
                                      identities=r.get('identities'), agreements=r.get('agreements'))
                messages.append('Justice: %s questioned %s. %s' % (
                    (r.get('officer') or 'an officer').split(',')[0], subject or 'a suspect',
                    ' '.join(found[:6]) + (' (and %d more findings)' % (len(found) - 6) if len(found) > 6 else '')
                    if found else 'Nothing new came of it.'))
                for n in agents_named(r.get('details')):
                    if n not in memory.setdefault('agents', []):
                        memory['agents'].append(n)
                if r.get('confessed_crimes') or r.get('identities') or r.get('agreements'):
                    memory.setdefault('confessions', []).append({'subject': subject, 'crimes': r.get('confessed_crimes'),
                                                                 'identities': r.get('identities'), 'agreements': r.get('agreements'),
                                                                 'year': r.get('year'), 'details': found[:30]})
            memory['reports_from'] = count
            memory['agents_rescanned'] = True
        if state.get('reports') and any(r.get('identities') or r.get('confessed_crimes') for r in state['reports']) or not memory.get('masks_435'):
            # What was confessed is known at once: the live page's own look comes every half hour, and a drinker of blood does not wait.
            memory['masks_435'] = True
            try:
                from fortress_masks import update
                fell = update(controller.loop.directory)
                if fell:
                    controller.loop.event('masks_fell', units=fell)
            except Exception as exc:
                controller.loop.event('masks_failed', error=str(exc)[:200])
    # Cases ready for trial (0.100.12): told once each, kept for the overseer.
    fresh_cases, line = cases_ready(state, memory)
    if fresh_cases:
        controller.loop.event('cases_ready', cases=fresh_cases[:12])
        messages.append(line)
    # Trial on the Justice screen (0.100.234): a case a game day, the game sets the sentence.
    if CONVICT_UI and now - memory.get('ui_convicted_at', -10 ** 9) >= DAY:
        memory['ui_convicted_at'] = now
        try:
            from fortress_resilience import unfit as unfit_ids
            receipt = convict_ui(controller.steward, snapshot, unfit_ids(skills, controller.loop.directory))
        except Exception as exc:
            receipt = {'error': str(exc)[:200]}
        previous = receipt.get('previous') or {}
        controller.loop.event('justice_screen', receipt=receipt)
        line = conviction_line(previous)
        if line:
            memory['ui_convictions'] = (memory.get('ui_convictions') or []) + [previous]
            controller.loop.event('convicted', crime_id=previous.get('crime'), unit=previous.get('unit'), verdict=previous)
            messages.append(line)
    # Trial (0.100.18): a confessed case a game day, convicted as the justice screen does it.
    pick = conviction_next(memory, now) if CONVICT else None
    if pick:
        crime_id, unit_id, name = pick
        try:
            verdict = run(controller.steward, snapshot, {'mode': 'convict', 'act': True, 'crime': crime_id, 'unit': unit_id})
        except Exception as exc:
            verdict = {'status': 'error: ' + str(exc)[:200]}
        memory['convicted_cases'] = (memory.get('convicted_cases') or []) + [crime_id]
        memory['last_conviction'] = verdict.get('status')
        if verdict.get('status') == 'convicted':
            memory['convicted_at'] = now
            controller.loop.event('convicted', crime_id=crime_id, unit=unit_id, verdict=verdict)
            sentence = ', '.join(x for x in (
                'death' if verdict.get('death') else '',
                '%d hammerstrikes' % verdict['hammer'] if verdict.get('hammer') else '',
                'prison (%s)' % verdict['prison'] if verdict.get('prison') else '') if x) or 'no punishment set'
            messages.append('Justice: %s is convicted of %s (%s) on their own confession; the sentence: %s.' % (
                (verdict.get('name') or name).split(',')[0], (verdict.get('crime') or 'a crime').lower(), verdict.get('year'), sentence))
    # Interrogation (0.100.6): the ledger's suspects, most suspected first, one at a time.
    # Questioned only once a report names them (0.100.9): an interrogation cut short (the
    # subject out of reach, the officer replaced) is tried again, three times at most, a day apart.
    questioned = set(memory.setdefault('questioned', []))
    for r in state.get('reports') or []:
        who = (r.get('title') or '').replace('Interrogation Report: ', '').split(',')[0].strip().strip('"')
        if who and who not in questioned:
            questioned.add(who)
    memory['questioned'] = sorted(questioned)[-200:]
    tries = memory.setdefault('tries', {})
    key = lambda x: x['name'].split(',')[0].split(' "')[0].strip()
    # Agents named in a confession (0.100.13) are questioned before any ledger suspect: their
    # own confession is what puts a case before the court.
    ledger_ids = {x.get('id') for x in suspects}
    for a in state.get('agents') or []:
        if a.get('id') not in ledger_ids:
            suspects.append({'id': a['id'], 'name': a['name'], 'score': 10 ** 6,
                             'tells': ['named in a confession as %s' % a.get('as', 'an agent')]})
    # The undead suspects are asked by the captain on their own terms (0.100.81, see VAMPIRE_QUESTION_AT);
    # the ledger's other suspects as before.
    drained = drained_lately(controller, now)
    bar, least = (QUESTION_AT_ONCE, CAPTAIN_SOCIAL_LEAST) if drained else (VAMPIRE_QUESTION_AT, CAPTAIN_SOCIAL_MIN)
    captain = captain_fit(state, least)
    undead = undead_queue(suspects, memory, now, captain, bar, MONTH if drained else SEASON)
    if drained != memory.get('drained'):
        memory['drained'] = drained
        if drained:
            controller.loop.event('drinker_of_blood', bodies=drained, suspected=[x.get('name') for x in suspects if undead_suspect(x)][:5])
            messages.append('Justice: %d of ours found drained of blood within a year. Whoever has never been seen to eat, drink or sleep '
                            'is questioned at once.' % drained)
    if not captain and any(undead_suspect(x) and (x.get('score') or 0) >= bar for x in suspects) \
            and not memory.get('told_captain_unfit'):
        memory['told_captain_unfit'] = True
        messages.append('Justice: a dwarf the hold suspects of being undead waits to be questioned, but the captain of '
                        'the guard cannot serve or lacks the social skill (%d wanted) to get the truth from them.'
                        % least)
    elif captain:
        memory.pop('told_captain_unfit', None)
    queue = sorted((x for x in suspects if not undead_suspect(x) and key(x) not in questioned
                    and (tries.get(str(x.get('id'))) or {}).get('n', 0) < 3
                    and now - (tries.get(str(x.get('id'))) or {}).get('at', -10 ** 9) >= 2 * DAY),
                   key=lambda x: (-(x.get('score') or 0), -len(x.get('tells') or []), x.get('id')))
    interviewed = memory.setdefault('interviewed', {})
    if undead:
        sus = undead[0]
        try:
            records = json.loads((controller.loop.directory / 'justice.json').read_text(encoding='utf-8')).get('crimes')
        except (OSError, ValueError, AttributeError):
            records = []
        crimes = drained_crimes(drained_marked(controller, records))
        try:
            done = run(controller.steward, snapshot, {'mode': 'interrogate', 'act': True, 'unit': sus['id'],
                                                      'roles': ['CAPTAIN_OF_THE_GUARD'], 'min_social': least})
        except Exception as exc:
            done = {'status': 'error: ' + str(exc)[:200]}
        memory['last_interrogation'] = done.get('status')
        if done.get('status') in ('begun', 'officer not skilled enough'):
            memory.setdefault('undead_asked', {})[str(sus['id'])] = now
        if done.get('status') == 'begun':
            interviewed[str(sus['id'])] = now
            controller.loop.event('interrogation_begun', subject=done.get('subject'), officer=done.get('officer'),
                                  tells=sus.get('tells'), score=sus.get('score'), undead=True,
                                  about=['the death of %s, found drained of blood' % c['drained'] for c in crimes][-8:])
            messages.append('Justice: %s, captain of the guard, is to question %s, whom the hold suspects of being '
                            'undead (suspicion %d), about the %d dwarves found drained of blood.' % (
                                (done.get('officer') or '').split(',')[0], (done.get('subject') or '').split(',')[0],
                                sus.get('score') or 0, len(crimes)))
        elif done.get('status') == 'officer not skilled enough':
            controller.loop.event('interrogation_refused', subject=sus.get('name'), officer=done.get('officer'),
                                  social=done.get('social'), deceit=done.get('deceit'))
        queue = []  # One questioning a day.
    if queue:
        try:
            done = run(controller.steward, snapshot, {'mode': 'interrogate', 'act': True, 'unit': queue[0]['id']})
        except Exception as exc:
            done = {'status': 'error: ' + str(exc)[:200]}
        memory['last_interrogation'] = done.get('status')
        if done.get('status') in ('begun', 'unreachable'):
            t = tries.setdefault(str(queue[0]['id']), {'n': 0})
            t.update(n=t['n'] + 1, at=now)
        if done.get('status') == 'begun':
            interviewed[str(queue[0]['id'])] = now
            controller.loop.event('interrogation_begun', subject=done.get('subject'), officer=done.get('officer'),
                                  tells=queue[0].get('tells'))
            messages.append('Justice: %s is to question %s (%s).' % (
                (done.get('officer') or '').split(',')[0], (done.get('subject') or '').split(',')[0], '; '.join(queue[0].get('tells') or [])))
    controller.loop.save()
    unfit = [o for o in state.get('officers') or [] if not o.get('fit')]
    if unfit and not before.get('told_unfit'):
        memory['last']['told_unfit'] = True
        messages.append('Justice: %s cannot serve for now (wounded); %d sentence%s wait%s for an officer.' % (
            ' and '.join('the %s' % o['role'].replace('_', ' ').lower() for o in unfit), state.get('waiting') or 0,
            '' if state.get('waiting') == 1 else 's', 's' if state.get('waiting') == 1 else ''))
    elif before.get('told_unfit') and unfit:
        memory['last']['told_unfit'] = True
    return ' '.join(messages) or None
