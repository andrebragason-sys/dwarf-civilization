"""Ways round (0.100.121; owner 2026-12-15: "Don't just fix what is stuck, ensure ollama has a quick way around the
problems it encounters").

Every kind of trouble the harness meets has a short playbook: the ways a player gets round it, best first. When a
trouble is met, the local model is asked once, briefly (a list of the ways not yet tried, what each did in earlier
forts, twenty seconds at most), which to try; if it does not answer in time, the best-ranked way is taken at once, so
nothing waits on the model. A way is given its patience (in game ticks); if the trouble is still there after it, the
next way is taken, and when every way has been tried the owner is told once and the round begins again a season later.
What worked and what did not is kept in autonomy-runtime/workarounds-learned.json, for every fort after this one.

Troubles and their ways (each way is a lever the harness already has):
  room_stalled     a room that has not moved for two days: dig it first (urgent), more miners, mark it afresh,
                   set it aside for a day
  room_unreachable ground nobody can reach: try again soon, dig it first, set it aside
  mine_blocked     the mine has gone no deeper for three days (water, an aquifer, an underground lake, a level given up):
                   wait for the stair to dry and be walled, leave a wet gallery and take the stair on, a new stair away
                   from all water seen (a drowned stair or a lake), an exploration drift away from the water, hurry the mine
  build_idle       nothing new to dig: a hall the council chooses though nobody asked for it, hurry the mine (the grand city waits for its site), one more crew, more miners
  food_short       under six meals a dwarf: gather more, cull the kennel, a fishing zone
  drink_short      under three drinks a dwarf: a water zone, survey the well again, brew from every plant
  kit_short        soldiers without armour while the forges lack fuel: burn more charcoal, two more wood furnaces, more charcoal again, tell the owner
  beds_short       beds have not grown for three days while dwarves outnumber them: an overflow dormitory on a dug
                   mine level (twice), hurry the mine, tell the owner
  digging_slow, shop_full, idle_hands   what holds the fort back though nothing is stuck (fortress_bottleneck)
  stall            any stall the watchdog sees again: more miners, tell the owner
"""
import json
import time

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

import fortress_bottleneck as bottleneck

LEARNED = ROOT / 'autonomy-runtime' / 'workarounds-learned.json'
_REAL = LEARNED
DAY = 1200
ASK_SECONDS = 20
SETTLE = 2 * 1200   # A trouble gone this long counts as solved.
LOOKS = 3
WAITS = ('buy', 'buy_picks', 'fine_food', 'export_more')   # Ways that bear fruit only when a caravan comes.
AGAIN_AND_AGAIN = ('next_room',)   # Ways to be taken afresh each time: a hall dug and the fort idle again is no failure.
ASKS_PER_HOUR = 30
AGAIN = 403200 // 4   # A trouble every way failed for is tried round again a season later.


def _rooms(c):
    return c.a.setdefault('skills', {}).setdefault('rooms', {})


def _res(c):
    return c.a.setdefault('skills', {}).setdefault('resilience', {})


# --- the levers -----------------------------------------------------------------------------------------------------
def urgent(c, subject):
    m = _rooms(c)
    m['urgent_rooms'] = sorted(set(m.get('urgent_rooms') or []) | {subject})
    return '%s is dug first, at the highest priority' % subject


def more_miners(c, subject):
    m = _res(c)
    m['extra_miners'] = min(12, m.get('extra_miners', 0) + 2)
    return '%d more miners are wanted' % m['extra_miners']


def remark(c, subject):
    m = _rooms(c)
    (m.get('rooms') or {}).pop(subject, None)
    (m.get('progress') or {}).pop(subject, None)
    return '%s is planned and marked afresh' % subject


def set_aside(c, subject):
    m = _rooms(c)
    now = game_now(c.snapshot) if getattr(c, 'snapshot', None) else 0
    m.setdefault('rooms', {})[subject] = {'status': 'skipped', 'why': 'set_aside', 'skipped_at': now}
    return '%s is set aside for a day; the crews go on with the next room' % subject


def retry_soon(c, subject):
    m = _rooms(c)
    rec = (m.get('rooms') or {}).get(subject) or {}
    if rec.get('status') == 'skipped':
        m['rooms'].pop(subject)
    return '%s is tried again now' % subject


def wait_dry(c, subject):
    return 'the stair is left to dry and be walled before it goes deeper'


def pass_level(c, subject):
    m = _rooms(c)
    if ((m.get('rooms') or {}).get(subject) or {}).get('status') == 'breached':
        raise RuntimeError('%s met open water or a cavern: the stair goes no deeper here' % subject)
    m.setdefault('rooms', {})[subject] = {'status': 'skipped', 'why': 'wet gallery'}
    return 'the gallery of %s is left where it met water; the stair goes on down' % subject


def new_shaft(c, subject):
    m = _rooms(c)
    rec = (m.get('rooms') or {}).get(subject) or {}
    # 0.100.126: only for a stair that has drowned (dug to its foot, still flooded); a wet gallery keeps its shaft.
    # Brassvessels gave up a dry shaft of seven sound levels for two wet gallery tiles on mine8.
    # 0.100.152: or one whose level below met an underground lake.
    lake = rec.get('status') == 'breached' and rec.get('breach') == 'an underground lake'
    if not lake and not (rec.get('aquifer_level') and not rec.get('left')) and rec.get('why') != 'bypass drowned':
        raise RuntimeError('the stair at %s is dry: only its gallery is wet' % subject)
    bp = m.pop('mine_bypass', None)
    if bp:
        m.setdefault('bypass_abandoned', []).append(dict(bp, given_up='workaround'))
    from fortress_rooms import MINES
    records = m.get('rooms') or {}
    level = (bp or {}).get('level')
    if level is None:   # The first sound level above the trouble.
        level = max([i for i, n in enumerate(MINES, 1) if (records.get(n) or {}).get('status') in ('furnishing', 'done')
                     and not (records.get(n) or {}).get('aquifer_level')] or [0])
    if not level:
        raise RuntimeError('no dry mine level to start a new shaft from')
    for n in MINES[level:]:
        records.pop(n, None)
    records[MINES[level]] = {'status': 'flooded', 'why': 'new shaft wanted'}   # The bypass rule chooses the new stair.
    return 'a new shaft is begun from %s, away from the water' % MINES[level - 1]


def drift(c, subject):
    """0.100.152: an exploration drift from the last dry mine level, away from the water (fortress_rooms.plan_drift)."""
    m = _rooms(c)
    from fortress_rooms import MAX_DRIFTS, MINES
    records = m.get('rooms') or {}
    bp = m.get('mine_bypass') or {}
    level = bp.get('level') or max([i for i, n in enumerate(MINES, 1) if (records.get(n) or {}).get('status') in
                                    ('furnishing', 'done') and not (records.get(n) or {}).get('aquifer_level')] or [0])
    if not level:
        raise RuntimeError('no dry mine level to drive a drift from')
    if len(m.get('drifts') or []) >= MAX_DRIFTS:
        raise RuntimeError('%d drifts already driven' % MAX_DRIFTS)
    if any(d.get('level') == level for d in m.get('drifts') or []):
        raise RuntimeError('a drift already runs out from %s' % MINES[level - 1])
    m['drift_wanted'] = level
    return 'an exploration drift is driven out from %s, away from the water' % MINES[level - 1]


def hurry_mine(c, subject):
    _rooms(c)['mine_hurry'] = True
    return 'the mine goes down as fast as it can (a level a week)'


def more_crews(c, subject):
    m = _rooms(c)
    m['crew_bonus'] = min(3, m.get('crew_bonus', 0) + 1)
    return '%d more rooms may be dug at once' % m['crew_bonus']


def gather_more(c, subject):
    m = c.a.setdefault('skills', {}).setdefault('forage', {})
    m['boost'] = min(4, m.get('boost', 1) + 1)
    m.pop('checked_at', None)
    return 'the gatherers keep %d times as many bushes marked' % m['boost']


def cull(c, subject):
    c.a.setdefault('skills', {}).setdefault('herd', {})['famine_forced'] = True
    return 'the kennel and surplus herds go to the butcher'


def fishing(c, subject):
    _res(c)['force'] = sorted(set(_res(c).get('force') or []) | {'fishing'})
    return 'a fishing zone is laid on open water'


def water_zone(c, subject):
    _res(c)['force'] = sorted(set(_res(c).get('force') or []) | {'water_zone'})
    return 'a water source zone is laid on open water'


def well_resurvey(c, subject):
    well = c.a.setdefault('skills', {}).setdefault('well', {})
    if well.get('status') != 'working':
        well.pop('plan', None)
        well['status'] = 'unplanned'
    return 'the well is surveyed again'


def brew_all(c, subject):
    c.a.setdefault('skills', {}).setdefault('food', {})['brew_anyway'] = True
    return 'every brewable plant goes to the still'


def more_charcoal(c, subject):
    m = c.a.setdefault('skills', {}).setdefault('metal', {})
    m['charcoal_boost'] = min(20, m.get('charcoal_boost', 0) + 5)
    return '%d more charcoal is burned each round, for the forges' % m['charcoal_boost']


def wood_furnaces(c, subject):
    m = c.a.setdefault('skills', {}).setdefault('metal', {})
    m['wood_furnaces'] = min(4, max(m.get('wood_furnaces', 1), 1) + 2)
    return 'wood furnaces are built until there are %d, to burn charcoal side by side' % m['wood_furnaces']


def overflow_dorm(c, subject):
    m = _rooms(c)
    have = m.get('overflow_dorms') or []
    records = m.get('rooms') or {}
    from fortress_rooms import MINES
    for k in range(1, 5):   # The first dug mine level without one.
        if k not in have and (records.get(MINES[k - 1]) or {}).get('status') in ('furnishing', 'done'):
            m['overflow_dorms'] = sorted(have + [k])
            return 'an overflow dormitory of 20 beds is dug beside the gallery of %s' % MINES[k - 1]
    raise RuntimeError('every dug mine level already has an overflow dormitory')


def tell_owner(c, subject):
    return 'the owner is told: this needs another way'


PLAYBOOK = {
    'room_stalled': (('urgent', urgent, 2 * DAY, 'dig it first, at the highest priority'),
                     ('more_miners', more_miners, 2 * DAY, 'two more miners'),
                     ('remark', remark, DAY, 'plan and mark it afresh'),
                     ('set_aside', set_aside, DAY, 'set it aside a day and dig the next room')),
    'room_unreachable': (('retry_soon', retry_soon, DAY, 'try again now'),
                         ('urgent', urgent, 2 * DAY, 'dig it first, its way in too'),
                         ('set_aside', set_aside, 3 * DAY, 'set it aside and dig the next room')),
    'mine_blocked': (('wait_dry', wait_dry, 3 * DAY, 'let the stair dry and be walled'),
                     ('pass_level', pass_level, 3 * DAY, 'leave this level\'s wet gallery and take the stair on down'),
                     ('new_shaft', new_shaft, 7 * DAY, 'a new stair from the last dry level, away from all water seen '
                                                       '(when this stair drowned or met a lake)'),
                     ('drift', drift, 7 * DAY, 'drive an exploration tunnel out from the last dry level, away from the '
                                               'water, so the next stair starts far from it'),
                     ('hurry_mine', hurry_mine, 7 * DAY, 'hurry the mine')),
    'build_idle': (('next_room', bottleneck.next_room, 7 * DAY, 'begin a hall nobody has asked for yet, one the council chooses'),
                   ('hurry_mine', hurry_mine, 7 * DAY, 'hurry the mine: the grand city waits for its site'),
                   ('more_crews', more_crews, 3 * DAY, 'one more room dug at once'),
                   ('more_miners', more_miners, 3 * DAY, 'two more miners')),
    'food_short': (('gather_more', gather_more, 2 * DAY, 'mark more bushes for gathering'),
                   ('cull', cull, 3 * DAY, 'send the kennel and surplus herds to the butcher'),
                   ('fishing', fishing, 3 * DAY, 'a fishing zone on open water')),
    'drink_short': (('water_zone', water_zone, DAY, 'a water source zone on open water'),
                    ('well_resurvey', well_resurvey, 2 * DAY, 'survey the well again'),
                    ('brew_all', brew_all, 2 * DAY, 'brew from every plant, food or not')),
    'kit_short': (('more_charcoal', more_charcoal, 7 * DAY, 'burn more charcoal: every forging needs fuel'),
                  ('wood_furnaces', wood_furnaces, 7 * DAY, 'build two more wood furnaces: charcoal is burned one at a time'),
                  ('more_charcoal2', more_charcoal, 7 * DAY, 'burn more charcoal again'),
                  ('tell_owner', tell_owner, 28 * DAY, 'tell the owner')),
    'beds_short': (('overflow_dorm', overflow_dorm, 3 * DAY, 'an overflow dormitory of 20 beds on a dug mine level'),
                   ('overflow_dorm2', overflow_dorm, 3 * DAY, 'another overflow dormitory'),
                   ('hurry_mine', hurry_mine, 7 * DAY, 'hurry the mine: the grand city brings homes'),
                   ('tell_owner', tell_owner, 28 * DAY, 'tell the owner')),
    # What is merely slow (fortress_bottleneck, 0.100.393): the harness finds these itself from a week of looks.
    'digging_slow': (('more_miners', more_miners, 7 * DAY, 'give the spare picks to two more miners'),
                     ('forge_picks', bottleneck.forge_picks, 28 * DAY, 'forge three picks before any armour and train new miners'),
                     ('metal_first', bottleneck.metal_first, 42 * DAY, 'dig the way to smelters and forges first, so picks can be forged'),
                     ('buy_picks', bottleneck.buy_picks, 84 * DAY, 'put picks first on the list for the next caravan')),
    'miners_elsewhere': (('miners_only_dig', bottleneck.miners_only_dig, 5 * DAY, 'leave smoothing and plant gathering to dwarves without a pick'),
                         ('smooth_later', bottleneck.smooth_later, 5 * DAY, 'smooth the halls later, when little is left to dig')),
    'material_short': (('undump', bottleneck.undump, 7 * DAY, 'take the stones marked for the dump back into use'),
                       ('unreserve', bottleneck.unreserve, 7 * DAY, 'let the masons use the stone kept back for steel'),
                       ('gather_fresh', bottleneck.gather_fresh, 28 * DAY, 'send the gatherers for fruit and roots that can go into a pot'),
                       ('ask_less', bottleneck.ask_less, 14 * DAY, 'ask for no more work that needs it for a fortnight'),
                       ('buy', bottleneck.buy, 84 * DAY, 'buy it from the next caravan')),
    'need_unmet': (('one_cook', bottleneck.one_cook, 150 * DAY, 'let only the best cook work the kitchens, so the meals grow fine enough'),
                   ('drill_squad', bottleneck.drill_squad, 100 * DAY, 'let those who long for it drill in a squad of volunteers, by turns'),
                   ('craft_turns', bottleneck.craft_turns, 100 * DAY, 'keep the craftsdwarfs\' workshop for those who long most to make something, by turns'),
                   ('fine_food', bottleneck.fine_food, 200 * DAY, 'buy fine food from the caravans'),
                   ('more_wares', bottleneck.more_wares, 100 * DAY, 'make more trinkets: a dwarf takes one as his own when he carries it to the stores'),
                   ('export_more', bottleneck.export_more, 200 * DAY, 'send more trinkets out, so new ones are carried and there is room for them')),
    'complaint': (('more_seats', bottleneck.more_seats, 60 * DAY, 'dig another dining hall with a chair at every table'),
                  ('more_cups', bottleneck.more_cups, 60 * DAY, 'make more cups for the chests of the halls')),
    'hall_missed': (('hall_sooner', bottleneck.hall_sooner, 60 * DAY, 'dig the hall the dwarves miss next, before its turn'),),
    'no_newcomers': (('export_more', bottleneck.export_more, 200 * DAY, 'send far more goods out with each caravan: migrants follow the wealth a fort is known to send'),
                     ('more_wares', bottleneck.more_wares, 200 * DAY, 'make many more trinkets for the caravans'),
                     ('tell_owner', tell_owner, 28 * DAY, 'tell the owner')),
    'shop_full': (('shop_sooner', bottleneck.shop_sooner, 28 * DAY, 'dig the room with another workshop of this kind next'),),
    'idle_hands': (('another_hall', bottleneck.another_hall, 14 * DAY, 'begin one more hall the council chooses: digging, hauling, masonry and furniture for everybody'),
                   ('more_wares', bottleneck.more_wares, 14 * DAY, 'make more trinkets: work for any pair of hands, and something to sell'),
                   ('dig_ahead', bottleneck.dig_ahead, 7 * DAY, 'mark rooms further ahead, so there is more to build and haul'),
                   ('more_miners', more_miners, 7 * DAY, 'give the spare picks to two more miners'),
                   ('more_crews', more_crews, 7 * DAY, 'one more room dug at once')),
    'stall': (('more_miners', more_miners, 2 * DAY, 'two more miners'),
              ('tell_owner', tell_owner, 7 * DAY, 'tell the owner')),
}


# --- what was learned -------------------------------------------------------------------------------------------------
def learned():
    try:
        return json.loads(LEARNED.read_text(encoding='utf-8'))
    except Exception:
        return {}


def note(kind, way, worked):
    import sys
    if way == 'tell_owner':
        return   # Telling is no remedy: it had 'worked' whenever a trouble passed, and the model chose it as the surest way.
    if LEARNED == _REAL and 'unittest' in sys.modules:
        return   # Test runs never write what the forts learned.
    data = learned()
    rec = data.setdefault(kind, {}).setdefault(way, {'worked': 0, 'failed': 0})
    rec['worked' if worked else 'failed'] += 1
    try:
        LEARNED.write_text(json.dumps(data, indent=1), encoding='utf-8')
    except Exception:
        pass


def ranked(kind, tried=()):
    """The ways not yet tried, best first: what worked before, then the playbook's order."""
    data = learned().get(kind) or {}
    ways = [w for w in PLAYBOOK[kind] if w[0] not in tried]
    score = lambda w: (data.get(w[0]) or {}).get('worked', 0) - 0.5 * (data.get(w[0]) or {}).get('failed', 0)
    return sorted(ways, key=lambda w: -score(w))   # sorted() is stable: ties keep the playbook's order.


# --- choosing ---------------------------------------------------------------------------------------------------------
PROMPT = ('You keep a Dwarf Fortress fortress going. Something is stuck. Choose the way round it most likely to work '
          'quickly, like an experienced player. Answer with the id of one way.')


def choose(c, kind, subject, ways, facts):
    """The model's choice among `ways`, in twenty seconds at most; the first (best-ranked) when it cannot answer."""
    memory = c.a.setdefault('skills', {}).setdefault('workaround', {})
    asks = [t for t in memory.get('asks') or [] if time.time() - t < 3600]
    memory['asks'] = asks
    if len(ways) == 1 or len(asks) >= ASKS_PER_HOUR or getattr(c, 'dry_run', False):
        return ways[0][0], 'first in the playbook'
    data = learned().get(kind) or {}
    offer = [{'id': w[0], 'way': w[3], 'worked_before': (data.get(w[0]) or {}).get('worked', 0),
              'failed_before': (data.get(w[0]) or {}).get('failed', 0)} for w in ways]
    schema = {'type': 'object', 'additionalProperties': False, 'required': ['way', 'reason'],
              'properties': {'way': {'type': 'string', 'enum': [w[0] for w in ways]}, 'reason': {'type': 'string'}}}
    try:
        asks.append(time.time())
        response = c.steward.client(timeout=ASK_SECONDS).chat(
            model=c.steward.model, think=False, format=schema,
            options={'temperature': 0, 'num_predict': 80, 'num_ctx': 2048},
            messages=[{'role': 'system', 'content': PROMPT},
                      {'role': 'user', 'content': json.dumps({'trouble': kind, 'where': subject, 'facts': facts,
                                                              'ways': offer})}])
        got = json.loads(response.message.content)
        if got.get('way') in [w[0] for w in ways]:
            return got['way'], str(got.get('reason') or '')[:200]
    except Exception as exc:
        c.loop.event('workaround_model_slow', trouble=kind, error=str(exc)[:160])
    return ways[0][0], 'the model did not answer in time: the best-ranked way'


# --- the troubles -----------------------------------------------------------------------------------------------------
def encounter(c, kind, subject, facts=None, now=None):
    """A trouble is met (again). Returns what was done, or None while the way being tried still has time."""
    if kind not in PLAYBOOK or (kind == 'stall' and str(subject).startswith('clock')):   # 0.100.435: more miners do not make time pass
        return None
    memory = c.a.setdefault('skills', {}).setdefault('workaround', {})
    open_ = memory.setdefault('open', {})
    key = '%s:%s' % (kind, subject)
    now = now if now is not None else (game_now(c.snapshot) if getattr(c, 'snapshot', None) else 0)
    t = open_.get(key)
    # 0.100.136: back within two game days of looking solved: the way did not work (setting a stalled side shaft aside
    # 'solved' it every day, and each time counted a win). It is noted failed and the next way is taken.
    back = (memory.get('settling') or {}).pop(key, None)
    if t is None and back is not None and back.get('way') in AGAIN_AND_AGAIN:
        note(kind, back['way'], True)
        back = None
    if t is None and back is not None and now - back.get('resolved_at', now) < SETTLE:
        t = open_[key] = back
        if t.get('way'):
            c.loop.event('workaround_came_back', trouble=kind, subject=subject, way=t['way'])
            note(kind, t['way'], False)
            t['at'] = now - 10 ** 9
            t['looks'] = LOOKS
            t['came_back'] = True
    elif back is not None and back.get('way'):
        note(kind, back['way'], True)   # Stayed away long enough: it worked.
    if t is None:
        t = open_[key] = {'kind': kind, 'subject': subject, 'since': now, 'tried': [], 'way': None, 'at': now,
                          **({'score': facts['score']} if (facts or {}).get('score') is not None else {})}
    if t.get('exhausted_at') is not None:
        # 0.100.407: a way that was not there before (newly learned, or possible only now) is tried without waiting for the season.
        fresh = [w for w in ranked(kind, t['tried']) if w[0] != 'tell_owner'
                 and bottleneck.FITS.get((kind, w[0]), lambda *a: True)(c, subject, facts or {})]
        if fresh:
            t.update(way=None, exhausted_at=None)
        elif now - t['exhausted_at'] < AGAIN:
            return None
        else:
            t.update(tried=[], way=None, exhausted_at=None)
    if t['way'] and t.pop('came_back', False):
        pass   # Already noted failed; straight to the next way.
    elif t['way']:
        patience = next((w[2] for w in PLAYBOOK[kind] if w[0] == t['way']), DAY)
        if t['way'] in WAITS:
            patience = min(patience, 7 * DAY)
        t['looks'] = t.get('looks', 0) + 1
        # Game time and three looks at least (0.100.122): in a fast game two days pass in ninety seconds.
        if now - t['at'] < patience or t['looks'] < (6 if kind in bottleneck.KINDS else LOOKS):   # Slow things are judged slowly.
            return None
        if t['way'] in WAITS:   # 0.100.406: it waits for a caravan and goes on by itself; the next way is taken beside it.
            c.loop.event('workaround_waits', trouble=kind, subject=subject, way=t['way'])
        else:
            note(kind, t['way'], False)
        if t['way'] not in WAITS:
            c.loop.event('workaround_failed', trouble=kind, subject=subject, way=t['way'])
    ways = [w for w in ranked(kind, t['tried']) if bottleneck.FITS.get((kind, w[0]), lambda *a: True)(c, subject, facts or {})]
    ways = [w for w in ways if w[0] != 'tell_owner'] or ways   # 0.100.395: only when nothing else is left to try.
    if not ways:
        t['exhausted_at'] = now
        t['way'] = None
        if kind == 'build_idle' and not t['tried']:
            return None     # 0.100.444: every room asked for is dug and nothing fits: that is rest, not trouble (the council ordered a cage for it)
        c.loop.event('workaround_exhausted', trouble=kind, subject=subject, tried=t['tried'])
        return 'every way round %s (%s) has been tried; it needs another way, and is tried again next season' % (
            kind.replace('_', ' '), subject)
    way, why = choose(c, kind, subject, ways, facts or {})
    fn = next(w[1] for w in PLAYBOOK[kind] if w[0] == way)
    t['tried'].append(way)
    t.update(way=way, at=now, looks=0)
    try:
        did = fn(c, subject)
    except Exception as exc:
        c.loop.event('workaround_unusable', trouble=kind, subject=subject, way=way, error=str(exc)[:200])
        t['way'] = None   # Unusable here: the next way at the next look, and no mark against this one (0.100.397).
        return None
    c.loop.event('workaround_chosen', trouble=kind, subject=subject, way=way, why=why, did=did)
    return 'Way round %s (%s): %s.' % (kind.replace('_', ' '), subject, did)


def unmoved(c, t, now=None):
    """0.100.414: a stalled room is no longer stalled the moment it is planned afresh, for its clock starts anew. Marking afresh was
    praised 132 times that way, never once blamed, and the model always chose it. The room itself must have come further."""
    if t.get('kind') != 'room_stalled' or t.get('score') is None or t.get('way') in (None, 'set_aside'):
        return False
    from fortress_rooms import progress_score
    rec = (_rooms(c).get('rooms') or {}).get(t.get('subject'))
    if rec is None:   # Planned afresh and not looked at yet; a room nobody asks for any more is let go after a week.
        return now is None or now - t.get('at', now) < 7 * DAY
    return (rec.get('status') in ('digging', 'furnishing') and progress_score(rec) >= t['score'])


def resolve(c, kind, subject, now=None):
    """The trouble is gone. The way is credited once it has stayed away for two game days (0.100.136): before that it
    is 'settling', and a trouble that comes back takes the next way."""
    memory = c.a.setdefault('skills', {}).setdefault('workaround', {})
    key = '%s:%s' % (kind, subject)
    if unmoved(c, (memory.get('open') or {}).get(key) or {}, now):
        return None
    t = (memory.get('open') or {}).pop(key, None)
    if t and t.get('way'):
        now = now if now is not None else (game_now(c.snapshot) if getattr(c, 'snapshot', None) else 0)
        memory.setdefault('settling', {})[key] = dict(t, resolved_at=now)
        c.loop.event('workaround_worked', trouble=kind, subject=subject, way=t['way'], tried=t['tried'])
        if kind == 'room_stalled' or kind == 'room_unreachable':
            m = _rooms(c)
            if subject in (m.get('urgent_rooms') or []):
                m['urgent_rooms'] = [n for n in m['urgent_rooms'] if n != subject]
    return t


# --- the look, once a game day ----------------------------------------------------------------------------------------
def troubles(c, snapshot):
    """{(kind, subject): facts} for every trouble the game shows now."""
    skills = c.a.get('skills') or {}
    rooms = skills.get('rooms') or {}
    records = rooms.get('rooms') or {}
    now = game_now(snapshot)
    found = {}
    from fortress_rooms import progress_score, stalled, MINES
    wanted_now = set(rooms.get('wanted') or records)   # 0.100.137: only rooms the build order still asks for.
    for name, rec in records.items():
        if name not in wanted_now:
            continue
        if rec.get('status') == 'digging' and stalled(rooms, name, now):
            found[('room_stalled', name)] = {'tiles_left': rec.get('left'), 'tiles_nobody_marked': rec.get('unmarked') or 0,
                                             'furniture_missing': rec.get('missing') or {}, 'score': progress_score(rec)}
        if rec.get('status') == 'skipped' and rec.get('why') == 'unreachable':
            found[('room_unreachable', name)] = {'retries': rec.get('retries', 0)}
    sound = [i for i, n in enumerate(MINES, 1) if (records.get(n) or {}).get('status') in ('furnishing', 'done')]
    deepest = max(sound or [0])
    nxt = MINES[deepest] if deepest < len(MINES) else None
    # Blocked only when the mine has stopped going deeper for three game days (0.100.126: it fired at the first wet look).
    wmem = c.a.setdefault('skills', {}).setdefault('workaround', {})
    seen = wmem.get('mine_seen') or [deepest, now]
    if deepest != seen[0]:
        seen = [deepest, now]
    wmem['mine_seen'] = seen
    # A cavern breach is the mine's end on that stair: the hatch and the deep rules take it. 0.100.152 (owner 2026-12-16:
    # "continue figuring out ways of getting to the depths ... adaptive and reactive"): an underground lake, or a level
    # given up as wet, is a blockage like a flood (Brassvessels' mine stood at a lake for a game year, unseen here).
    nrec = (records.get(nxt) or {}) if nxt else {}
    blocked = nrec.get('status') == 'flooded' or nrec.get('status') == 'skipped' or \
        (nrec.get('status') == 'breached' and nrec.get('breach') not in ('a cavern', 'open ground'))   # 0.100.397: open ground met deep down is the cavern
    if nxt and blocked and now - seen[1] >= 3 * DAY:
        found[('mine_blocked', nxt)] = {'deepest_sound_level': deepest, 'bypass': rooms.get('mine_bypass'),
                                        'why': nrec.get('breach') or nrec.get('why') or nrec.get('status'),
                                        'drifts': [{'level': d.get('level'), 'far': d.get('distance')}
                                                   for d in rooms.get('drifts') or []],
                                        'shafts_given_up': len(rooms.get('bypass_abandoned') or [])}
    digging = [n for n, r in records.items() if r.get('status') == 'digging']
    if not digging:
        found[('build_idle', 'fort')] = {'waiting_for_city': rooms.get('unplaced') or []}
    heads = max(snapshot.get('citizens') or 0, snapshot.get('dwellers') or 0, 1)
    food = (skills.get('food') or {}).get('food')
    if food is not None and food < 6 * heads:
        found[('food_short', 'fort')] = {'food': food, 'dwarves': heads}
    metal = (skills.get('supply') or {}).get('metal') or {}
    kit = metal.get('kit') if isinstance(metal.get('kit'), dict) else {}
    squad = ((skills.get('defence') or {}).get('squad') or {}).get('members') or 0
    # 0.100.124: a trouble only while the forges are not making progress. Brassvessels' forges made 27 axes and 15 shields in
    # ten minutes, yet with no plate yet the playbook counted it stuck and was about to tell the owner.
    wmem = c.a.setdefault('skills', {}).setdefault('workaround', {})
    made = sum(v for v in kit.values() if isinstance(v, (int, float))) if kit else 0
    seen = wmem.get('kit_seen') or [made, now]
    if made > seen[0]:
        seen = [made, now]
    wmem['kit_seen'] = seen
    if squad and kit and sum(v for k, v in kit.items() if k not in ('iron_battle_axe', 'iron_shield')) < squad // 2 \
            and now - seen[1] >= 2 * DAY:
        found[('kit_short', 'squads')] = {'soldiers': squad, 'armour_pieces': kit, 'fuel': metal.get('fuel'),
                                         'iron_bars': metal.get('iron_bars'), 'days_without_a_new_piece': (now - seen[1]) // DAY}
    from fortress_rooms import beds_coming
    beds = beds_coming(skills)
    bseen = wmem.get('beds_seen') or [beds, now]
    if beds > bseen[0]:
        bseen = [beds, now]
    wmem['beds_seen'] = bseen
    if beds < heads and now - bseen[1] >= 3 * DAY:
        found[('beds_short', 'fort')] = {'beds_built_and_coming': beds, 'dwarves': heads,
                                         'waiting_for_city': rooms.get('unplaced') or []}
    drink = ((skills.get('resilience') or {}).get('last') or {}).get('drink')
    if drink is not None and drink < 3 * heads:
        found[('drink_short', 'fort')] = {'drink': drink, 'dwarves': heads}
    try:
        found.update(bottleneck.troubles(c, snapshot, now))
    except Exception as exc:
        c.loop.event('bottleneck_failed', error=str(exc)[:200])
    return found


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('workaround', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, DAY // 4):
        return None
    controller.snapshot = snapshot
    now_found = troubles(controller, snapshot)
    messages = []
    try:
        bottleneck.upkeep(controller, snapshot, now)
    except Exception as exc:
        controller.loop.event('upkeep_failed', error=str(exc)[:200])
    try:
        import fortress_screenalerts
        said = fortress_screenalerts.step(controller, snapshot, now)
        if said:
            messages.append(said)
    except Exception as exc:
        controller.loop.event('screenalerts_failed', error=str(exc)[:200])
    for key, t in list((memory.get('open') or {}).items()):
        if (t['kind'], t['subject']) not in now_found and t['kind'] != 'stall':
            resolve(controller, t['kind'], t['subject'], now)
    for key, t in list((memory.get('settling') or {}).items()):   # Stayed away: the way worked.
        if now - t.get('resolved_at', now) >= SETTLE and (t['kind'], t['subject']) not in now_found:
            memory['settling'].pop(key)
            if t.get('way'):
                note(t['kind'], t['way'], True)
    for (kind, subject), facts in sorted(now_found.items()):
        said = encounter(controller, kind, subject, facts, now)
        if said:
            messages.append(said)
    controller.loop.save()
    return ' '.join(messages) or None
