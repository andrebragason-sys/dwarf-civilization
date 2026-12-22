"""The grand city: where it goes and what it is like.

Once the fort survives, a city is built slowly, deep underground, in floors:
a public floor (hospital, grand dining hall, tavern, library, temple), a floor
of workshops with a floor of storage directly beneath it, a floor of homes,
and a wing of fine rooms for the rulers; corridors three tiles wide join the
wings. This module decides two things the rest builds on:

  The site. The mine is the exploration shaft. The city takes the first five
  levels in a row, at least twenty levels below the ground, that the miners
  dug without meeting a cavern, water, magma or hot rock.

  The style. Every fort's city differs, after the temperament of its
  expedition leader (or the mayor who followed): the traits the game gives
  that dwarf choose the plan, the heart of the city, the width of its halls
  and how guarded it is. Chosen once per fort and kept.
"""
import json

from fortress_ai import ROOT

SOURCE = (ROOT / 'lua' / 'city.lua').read_text(encoding='utf-8')
MIN_DEPTH = 20   # Levels below the ground before a level can hold the city.
FLOORS = 5       # Clean levels in a row the city needs.
SOUND = ('furnishing', 'done')


def leader(steward, snapshot):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site']}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'CITY_RESULT:' not in output:
        raise RuntimeError('No city receipt')
    return json.JSONDecoder().raw_decode(output.split('CITY_RESULT:', 1)[1].lstrip())[0]


def depth_of(level, surface_z, quarry_z):
    """Levels below the ground of mine level `level` (1 is just under the stone quarter)."""
    return surface_z - (quarry_z - level)


def min_depth(surface_z):
    """How deep the city must lie: MIN_DEPTH, and on a shallow map (0.100.387: Hallcages has 47 levels under its grass, not
    150) a third of the ground there is, eight levels at the least."""
    return min(MIN_DEPTH, max(8, surface_z // 3))


def exploring(records, surface_z, quarry_z):
    """True while the mine has not yet dug FLOORS sound levels at city depth: it should hurry."""
    return site(records, surface_z, quarry_z) is None


def site(records, surface_z, quarry_z):
    """The first FLOORS mine levels in a row, MIN_DEPTH or more below ground, all dug sound."""
    from fortress_rooms import MINES
    run = []
    for level, name in enumerate(MINES, 1):
        sound = (records.get(name) or {}).get('status') in SOUND and depth_of(level, surface_z, quarry_z) >= min_depth(surface_z) \
            and not (records.get(name) or {}).get('aquifer_level')   # 0.100.130: never a city floor in an aquifer.
        run = run + [level] if sound else []
        if len(run) == FLOORS:
            return {'levels': run, 'top_z': quarry_z - run[0], 'bottom_z': quarry_z - run[-1],
                    'depth': depth_of(run[0], surface_z, quarry_z)}
    # A cavern before any such run: the city takes the five sound levels above
    # it, leaving one level of rock between, as deep as this ground allows.
    from fortress_rooms import breached_level
    met = breached_level(records)
    if met and met - 1 - FLOORS >= 1:
        levels = list(range(met - 1 - FLOORS, met - 1))
        if all((records.get(MINES[n - 1]) or {}).get('status') in SOUND and not (records.get(MINES[n - 1]) or {}).get('aquifer_level')
               for n in levels):
            return {'levels': levels, 'top_z': quarry_z - levels[0], 'bottom_z': quarry_z - levels[-1],
                    'depth': depth_of(levels[0], surface_z, quarry_z), 'above_cavern': depth_of(met, surface_z, quarry_z)}
    return None


def stack_z(skills, k):
    """The level of the k-th deep floor beside the city (0.100.157): great works 1, civic 2, burial 3, guilds 4, drill 5.
    They stood above the city's top floor, top_z + k. At Brassvessels the five levels above the city are the deep
    aquifer and the level under it (z131-135, passed through and walled), so the great works, civic and burial floors
    stood 'flooded'. When any of those levels is not a sound mine level the stack goes below the city's lowest floor
    instead, bottom_z - k, onto levels the mine digs on its way down."""
    site = ((skills.get('city') or {}).get('site') or {})
    top, bottom = site.get('top_z'), site.get('bottom_z')
    if not top:
        return None
    if not bottom or stack_above(skills):
        return top + k
    z = bottom - k
    # 0.100.158: never into a cavern. Brassvessels' mine met its first cavern at z123 (open to z119) and the burial, guild
    # and drill floors, stacked below the city, were being dug into it. As the city does, one level of rock is left over
    # the cavern: no floor below cavern_top + 2. A floor that does not fit is not laid.
    roof = cavern_top(skills)
    if roof is not None and z < roof + 2:
        return None
    return z


def cavern_top(skills):
    """The highest level of the first cavern the mine met (0.100.158), or None."""
    from fortress_rooms import MINES, mine_z
    quarry = (skills.get('quarry') or {}).get('plan') or {}
    records = ((skills.get('rooms') or {}).get('rooms') or {})
    base = mine_z(quarry)
    for n, name in enumerate(MINES, 1):
        rec = records.get(name) or {}
        if rec.get('status') == 'breached' and rec.get('breach') in ('a cavern', 'open ground') and base:   # 0.100.400: as Hallcages' was called
            return base - n
    levels = (((skills.get('delve') or {}).get('cavern') or {}).get('levels') or {})
    open_levels = [int(z) for z, v in levels.items() if (v or {}).get('open')]
    return max(open_levels) if open_levels else None


def stack_above(skills):
    """True when the five levels over the city's top floor are all sound, dry mine levels (0.100.157)."""
    from fortress_rooms import MINES, mine_z
    site = ((skills.get('city') or {}).get('site') or {})
    quarry = (skills.get('quarry') or {}).get('plan') or {}
    records = ((skills.get('rooms') or {}).get('rooms') or {})
    base, top = mine_z(quarry), site.get('top_z')
    if not (base and top):
        return True
    for z in range(top + 1, top + 6):
        n = base - z
        if n < 1 or n > len(MINES):
            continue   # Above the mine (the quarter's levels): judged by the quarter itself.
        rec = records.get(MINES[n - 1])
        if rec is None:
            continue   # No record: nothing known against it.
        if rec.get('status') not in SOUND or rec.get('aquifer_level'):
            return False
    return True


def style(traits, seed=0):
    """A city after its leader. Returns the choices and, in plain words, why."""
    t = lambda name: traits.get(name, 50)
    why = []
    if t('ORDERLINESS') >= 60:
        plan = 'grid'
        why.append('an orderly dwarf: wings in a strict, mirrored grid')
    elif t('GREGARIOUSNESS') >= 60:
        plan = 'ring'
        why.append('a sociable dwarf: wings in a ring around one great meeting hall')
    elif t('PRIVACY') >= 60 or t('BASHFUL') >= 60:
        plan = 'branches'
        why.append('a private dwarf: wings set apart on long branching corridors')
    else:
        plan = ('cross', 'spine')[seed % 2]
        why.append('an even-tempered dwarf: wings on a plain %s' % ('cross of two streets' if plan == 'cross' else 'single long street'))
    heart = 'tavern' if t('GREGARIOUSNESS') >= 60 else 'temple' if t('DUTIFULNESS') >= 60 else \
        'library' if t('CURIOUS') >= 60 or t('ABSTRACT_INCLINED') >= 60 else 'dining'
    why.append({'tavern': 'the tavern and dining hall at the centre, and large',
                'temple': 'the temple at the centre', 'library': 'the library at the centre',
                'dining': 'the dining hall at the centre'}[heart])
    hall = 5 if t('IMMODESTY') >= 60 or t('VANITY') >= 60 or t('AMBITION') >= 65 else 3
    if hall == 5:
        why.append('a proud dwarf: the main street five tiles wide (wing corridors stay three)')
    hospital = 'large' if t('ALTRUISM') >= 65 else 'plain'
    if hospital == 'large':
        why.append('a caring dwarf: a hospital with twice the usual beds')
    guarded = t('ANXIETY_PROPENSITY') >= 60 or t('BRAVERY') <= 40 or t('TRUST') <= 35
    if guarded:
        why.append('a wary dwarf: a guard room and a hatch at the city stair')
    engraving = 'everywhere' if t('ART_INCLINED') >= 60 else 'walls and the floor along them'
    if engraving == 'everywhere':
        why.append('a lover of art: every floor engraved, not only along the walls')
    rulers = 'apart' if t('PRIDE') >= 60 or t('GREED') >= 60 else 'among'
    why.append('the rulers\' wing set apart on the lowest floor' if rulers == 'apart'
               else 'the rulers\' wing beside the homes, not above them')
    return {'plan': plan, 'heart': heart, 'hall': hall, 'hospital': hospital, 'guarded': guarded,
            'engraving': engraving, 'rulers': rulers, 'why': why}


def array_threshold(traits):
    """How many dwarves before the fort builds its array of workshops (three
    carpenter's, three mason's, three jeweller's): fifty for a cheerful,
    hopeful, confident overseer, a hundred for a gloomy, anxious one."""
    t = lambda name: traits.get(name, 50)
    optimism = (t('CHEER_PROPENSITY') + t('HOPEFUL') + t('CONFIDENCE') +
                (100 - t('ANXIETY_PROPENSITY')) + (100 - t('DEPRESSION_PROPENSITY'))) / 5
    at = int(round(min(100, max(50, 100 - optimism / 2))))
    temper = 'a hopeful' if optimism >= 60 else 'a gloomy' if optimism <= 40 else 'a middling'
    return at, '%s overseer (optimism %d of 100): an array of workshops once the fort has %d dwarves' % (temper, optimism, at)


def step(controller, snapshot):
    """Record the city's style (once) and its site (when the mine has found one)."""
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('city', {})
    records = (skills.get('rooms') or {}).get('rooms') or {}
    quarry = (skills.get('quarry') or {}).get('plan') or {}
    core = (skills.get('core') or {}).get('plan') or {}
    messages = []
    if 'mine1' in records and not memory.get('style'):
        try:
            who = leader(controller.steward, snapshot)
        except Exception as exc:
            controller.loop.event('city_failed', error=str(exc))
            who = {}
        if isinstance(who.get('traits'), dict) and who.get('name'):
            chosen = style(who['traits'], seed=int(snapshot.get('site') or 0))
            memory.update(leader=who['name'], traits=who['traits'], style=chosen)
            controller.loop.event('city_style', leader=who['name'], style=chosen)
            messages.append('City: the grand city will be built after the temperament of %s: %s.' % (
                who['name'].split(',')[0], '; '.join(chosen['why'])))
    if memory.get('traits') and not memory.get('array'):
        at, why = array_threshold(memory['traits'])
        memory['array'] = {'at': at, 'why': why}
        controller.loop.event('workshop_array_planned', at=at, why=why)
        messages.append('Workshops: %s.' % why)
    if quarry.get('quarry_z') and (core.get('start') or {}).get('z') and not memory.get('site'):
        found = site(records, core['start']['z'], quarry.get('mine_z') or quarry['quarry_z'])  # 0.100.90: below the quarter.
        if found:
            memory['site'] = found
            controller.loop.event('city_site', site=found)
            if found.get('above_cavern'):
                messages.append('City: a cavern lies %d levels below the ground; the grand city takes the five sound levels above it, '
                                '%d to %d below the ground, with a level of rock left between.' % (
                                    found['above_cavern'], found['depth'], found['depth'] + FLOORS - 1))
            else:
                messages.append('City: five sound levels in a row, %d levels below the ground: the grand city will be built there.' % found['depth'])
        else:
            deepest = max([i for i, n in enumerate(__import__('fortress_rooms').MINES, 1)
                           if (records.get(n) or {}).get('status') in SOUND] or [0])
            memory['explored'] = depth_of(deepest, core['start']['z'], quarry.get('mine_z') or quarry['quarry_z']) if deepest else None
    # The owner's layout rules (2026-12-10, layout page): the city plan is checked once and what it
    # breaks is told, before the generators are changed to keep the rules (0.100.73).
    if memory.get('site') and memory.get('style') and memory.get('rules_checked') != 2:
        # 0.100.97: the strict check (a room's own way in is corridor, not its inside).
        from fortress_rooms import city_rooms
        from fortress_layout_rules import strict
        opened, touching = strict(city_rooms(skills))
        memory['rules_checked'] = 2
        memory['rule_breaches'] = len(opened) + len(touching)
        controller.loop.event('layout_rules_checked', opened=opened[:40], touching=[list(p) for p in touching[:40]],
                              count=memory['rule_breaches'])
        if opened or touching:
            messages.append('Layout: %d rooms of the grand city open straight onto a corridor and %d pairs touch; '
                            'the city was begun before the approved plans and keeps its old layout.' % (len(opened), len(touching)))
    return ' '.join(messages) or None


# ---------------------------------------------------------------------------
# The layout: floors, wings and corridors as room records for rooms.lua.
#
# The city stands around the mine stair. Every floor has the same skeleton of
# streets (three tiles wide; the main street five for a proud leader) and four
# wings, thirteen by thirteen, each entered through a three-wide opening:
#
#   ring      four spokes to a square ring street, wings outside the ring
#   cross     four spokes, a wing at the end of each
#   grid      one street east to west, wings in the four quarters beside it
#   spine     one long street, wings further out along it
#   branches  one street, wings set apart at the ends of side corridors
#
# Floors, top to bottom: public rooms; workshops; storage directly beneath
# them; homes; and the last floor for the rulers (or more homes, with the
# rulers' wings beside the homes above, as the style says).

WING = 6  # A wing reaches six tiles to each side of its entrance and thirteen deep.
WORKSHOPS = [('Furnace', 'WoodFurnace'), ('Furnace', 'Smelter'), ('Workshop', 'MetalsmithsForge'), ('Workshop', 'Jewelers'),
             ('Workshop', 'Masons'), ('Workshop', 'Mechanics'), ('Workshop', 'Carpenters'), ('Workshop', 'Craftsdwarfs'),
             ('Workshop', 'Bowyers'), ('Workshop', 'Still'), ('Workshop', 'Still'), ('Workshop', 'Kitchen'),
             ('Workshop', 'Butchers'), ('Workshop', 'Tanners'), ('Workshop', 'Leatherworks'), ('Workshop', 'Loom'),
             ('Workshop', 'Clothiers'), ('Workshop', 'Dyers'), ('Workshop', 'Farmers'), ('Workshop', 'Fishery'),
             ('Workshop', 'Ashery'), ('Furnace', 'Kiln'), ('Furnace', 'GlassFurnace'), ('Workshop', 'Siege')]
# Stockpiles under the workshop wings (quickfort codes): bars and gems under the
# metal wing, stone and wood under the stone and wood wing, and so on.
# 0.100.344: furniture ('u') where 'c' stood. In quickfort 'c' is a custom pile of nothing at all: Brassvessels' fourth
# storeroom took no item for years, the fort had no furniture pile, and buckets, barrels, mechanisms and beds lay where
# they were made while the haulers stood idle.
STORES = [('b', 'e'), ('s', 'w'), ('f', 'd'), ('u', 'l')]
RULERS = ('mayor', 'manager', 'broker', 'bookkeeper', 'militia commander', 'chief medical dwarf', 'baron', 'guest of rank')


def slots(plan):
    """Four wing entrances (u, v, out_u, out_v) and the street tiles (u, v) of a plan."""
    street = set()

    def run(u1, v1, u2, v2, half=1):
        for u in range(min(u1, u2), max(u1, u2) + 1):
            for v in range(min(v1, v2), max(v1, v2) + 1):
                for w in range(-half, half + 1):
                    street.add((u, v + w) if v1 == v2 else (u + w, v))

    if plan in ('ring', 'cross'):
        entries = [(0, 11, 0, 1), (11, 0, 1, 0), (0, -11, 0, -1), (-11, 0, -1, 0)]
        run(-11, 0, 11, 0)
        run(0, -11, 0, 11)
        if plan == 'ring':
            for a in (-9, 9):
                run(-10, a, 10, a)
                run(a, -10, a, 10)
    else:
        reach, side = {'grid': (9, 2), 'spine': (16, 2), 'branches': (17, 8)}[plan]
        entries = [(reach, side, 0, 1), (reach, -side, 0, -1), (-reach, -side, 0, -1), (-reach, side, 0, 1)]
        run(-reach - 7, 0, reach + 7, 0)
        for u in (reach, -reach):
            run(u, -side, u, side)
    return entries, street


def public_halls(chosen):
    """The public floor's halls (code, zone, label, furniture across and deep in a wing) and the four built."""
    tables = [(t, a + d, b) for b in (3, 6, 9, 12) for a in (-4, 0, 4) for t, d in (('Table', 0), ('Chair', -1), ('Chair', 1))]
    wards = [('Bed', a, b) for b in (2, 5, 8, 11) for a in (-5, -2, 2, 5)] + [('Table', 0, 4), ('Table', 0, 9), ('Box', 0, 6)]
    desks = [(t, a + d, b) for b in (3, 7, 11) for a in (-3, 3) for t, d in (('Table', 0), ('Chair', 1))] + [('Box', 0, 2)]
    chests = [('Box', -6, 1), ('Box', 6, 1)]  # Goblets and instruments are kept in a hall's chests (0.78.0).
    public = {'tavern': ('h{location=tavern}', 'DiningHall', 'the grand dining hall and tavern', tables + chests),
              'dining': ('h', 'DiningHall', 'the grand dining hall', tables),
              'hospital': ('m{location=hospital}', 'MeetingHall', 'the city hospital',
                           wards + ([('Bed', a, b) for b in (3, 6, 9, 12) for a in (-5, -2, 2, 5)] if chosen.get('hospital') == 'large' else [])),
              'hospital2': ('m{location=hospital}', 'MeetingHall', 'the hospital\'s second ward', wards),
              # Bookcases along both walls for the written works, chests for blank quires and scrolls (0.77.0).
              'library': ('m{location=library}', 'MeetingHall', 'the city library',
                          desks + [('Bookcase', a, b) for a in (-6, 6) for b in (2, 4, 6, 8, 10, 12)] + [('Box', a, 13) for a in (-2, 2)]),
              'temple': ('m{location=temple}', 'MeetingHall', 'the city temple', chests),
              'guildhall': ('m', 'MeetingHall', 'a guildhall', desks)}
    heart = chosen.get('heart', 'dining')
    # Four wings: the heart, the hospital, then library and temple (a large
    # hospital gets its second ward on the lowest floor's spare ground instead).
    first = [heart, 'hospital']
    rest = [k for k in ('tavern' if heart not in ('tavern', 'dining') else None, 'library', 'temple', 'guildhall') if k and k not in first]
    order = (first + rest)[:4]
    return public, order


def city_layout(found, chosen, centre):
    """Room records for the grand city: `found` from site(), `chosen` from style(),
    `centre` the stair's x and y. Returns {name: room} in building order."""
    entries, street = slots(chosen['plan'])
    if chosen.get('hall') == 5:  # A proud leader's main street: five wide along the east-west axis.
        street |= {(u, v) for (u, v0) in list(street) if v0 == 0 for v in (-2, 2)}
    wing_tiles = set()
    rooms = {}
    floors = list(range(found['top_z'], found['top_z'] - FLOORS, -1))

    def world(u, v, z):
        return {'x': centre['x'] + u, 'y': centre['y'] + v, 'z': z}

    def wing(index, z):
        """Local-to-world for wing `index`: a across (-6..6), b deep (1..13)."""
        eu, ev, ou, ov = entries[index]
        su, sv = (1, 0) if ou == 0 else (0, 1)
        at = lambda a, b: world(eu + a * su + b * ou, ev + a * sv + b * ov, z)
        rect = lambda a1, b1, a2, b2: _rect(at(a1, b1), at(a2, b2))
        return at, rect

    def _rect(p, q):
        return {'x': min(p['x'], q['x']), 'y': min(p['y'], q['y']), 'z': p['z'],
                'w': abs(p['x'] - q['x']) + 1, 'h': abs(p['y'] - q['y']) + 1}

    def streets(z, level):
        stair = dict(world(0, 0, z), dig='UpDownStair')
        tiles = [stair] + [world(u, v, z) for (u, v) in sorted(street) if (u, v) != (0, 0)]
        for eu, ev, ou, ov in entries:  # The three-wide opening into each wing.
            su, sv = (1, 0) if ou == 0 else (0, 1)
            tiles += [world(eu + a * su, ev + a * sv, z) for a in (-1, 0, 1) if (eu + a * su, ev + a * sv) not in street]
        return {'tiles': tiles, 'city': True, 'label': 'the streets of the grand city\'s %s floor' % level}

    def block(index, z):
        at, rect = wing(index, z)
        return at, rect, [at(a, b) for b in range(1, 14) for a in range(-WING, WING + 1)]

    def hall(index, z, code, kind, label, furniture=()):
        at, rect, tiles = block(index, z)
        return {'tiles': tiles, 'zones': [dict(rect(-WING, 1, WING, 13), code=code, type=kind)],
                'furniture': [dict(at(a, b), type=t) for t, a, b in furniture], 'city': True, 'label': label}

    public, order = public_halls(chosen)

    # Floor 1: the public rooms.
    rooms['city_streets1'] = streets(floors[0], 'public')
    for index, kind in enumerate(order):
        code, zone, label, furniture = public[kind]
        rooms['city_' + kind] = hall(index, floors[0], code, zone, label, furniture)
    # Floor 2: nothing but workshops, six to a wing with aisles between.
    rooms['city_streets2'] = streets(floors[1], 'workshop')
    for index in range(4):
        at, rect, tiles = block(index, floors[1])
        places = [(a, b) for b in (2, 6, 10) for a in (-5, 2)]
        kinds = WORKSHOPS[index * 6:index * 6 + 6]
        corner = lambda a, b: _rect(at(a, b), at(a + 2, b + 2))
        rooms['city_shops%d' % (index + 1)] = {
            'tiles': tiles, 'city': True, 'label': 'a wing of six workshops in the grand city',
            'furniture': [dict({k: v for k, v in corner(a, b).items() if k in 'xyz'}, type=t, subtype=sub)
                          for (a, b), (t, sub) in zip(places, kinds)]}
    # A soap maker's workshop (0.100.51; production chain 3, owner 2026-12-09 23:49): the four wings hold
    # the 24 workshops of the list, so the soap maker (the custom building SOAP_MAKER, where lye and
    # tallow make soap for the hospital) has a small room of its own behind the wing with the ashery.
    at, rect, _ = block(3, floors[1])
    rooms['city_soap'] = {'tiles': [at(a, b) for b in range(14, 19) for a in range(-2, 3)], 'city': True,
                          'via': 'city_shops4', 'label': 'a soap maker\'s workshop behind the workshop wing',
                          'furniture': [dict({k: v for k, v in _rect(at(-1, 15), at(1, 17)).items() if k in 'xyz'},
                                             type='Workshop', subtype='Custom', custom='SOAP_MAKER')]}
    # Floor 3: storage, directly beneath the workshops that use it.
    rooms['city_streets3'] = streets(floors[2], 'storage')
    for index in range(4):
        at, rect, tiles = block(index, floors[2])
        near, far = STORES[index]
        rooms['city_store%d' % (index + 1)] = {
            'tiles': tiles, 'city': True, 'label': 'a storage wing beneath the workshops',
            'stockpiles': [dict(rect(-WING, 1, WING, 6), code=near), dict(rect(-WING, 8, WING, 13), code=far)]}
    # A storeroom for crafts and trinkets (0.100.35; owner, 2026-12-09 21:00: "maybe there should
    # also be a rule about building a stockpile room for trinkets when it makes sense"): six rows
    # behind the storage wing beneath the craftsdwarfs and jewellers, entered through that wing.
    # It is dug only when finished goods have nowhere to go (fortress_rooms.goods_homeless).
    at, rect, _ = block(1, floors[2])
    rooms['city_goods'] = {'tiles': [at(a, b) for b in range(14, 20) for a in range(-WING, WING + 1)], 'city': True,
                           'via': 'city_store2', 'label': 'a storeroom for crafts and trinkets behind the storage wing',
                           'stockpiles': [dict(rect(-WING, 14, WING, 19), code='g')]}
    # Floors 4 and 5: homes, and the rulers' rooms (beside the homes, or apart below them).
    def homes(index, z, name):
        at, rect, tiles = block(index, z)
        aisle = [at(a, 7) for a in range(-WING, WING + 1)] + [at(0, b) for b in range(1, 7)]
        cells = []
        for a in (-6, -4, -2, 2, 4, 6):
            for sign in (-1, 1):
                door, bed, cabinet, chest = (at(a, 7 + sign * n) for n in (1, 2, 3, 4))
                sides = [at(a + d, 7 + sign * n) for n in (1, 2, 3, 4) for d in (-1, 1) if abs(a + d) <= WING + 1 and (a + d, sign) != (0, -1)]
                cells.append({'tiles': [door, bed, cabinet, chest], 'sides': sides + [at(a, 7 + sign * 5)],
                              'zone': dict(bed, w=1, h=1, code='b', type='Bedroom'),
                              'furniture': [dict(door, type='Door'), dict(bed, type='Bed'),
                                            dict(cabinet, type='Cabinet'), dict(chest, type='Box')]})
        rooms[name] = {'tiles': aisle, 'cells': cells, 'city': True, 'label': 'twelve private bedrooms in the grand city'}

    def rulers(index, z, name, first_ruler):
        at, rect, tiles = block(index, z)
        lobby = [at(a, b) for b in (1, 2, 3) for a in range(-WING, WING + 1)]
        room = {'tiles': list(lobby), 'zones': [], 'furniture': [], 'city': True, 'blocks': [],
                'label': 'two fine rooms for the rulers, six tiles by six, built of one kind of block'}
        for n, a0 in enumerate((-6, 1)):
            inside = [at(a, b) for b in range(5, 11) for a in range(a0, a0 + 6)]
            door = at(a0 + 2, 4)
            room['tiles'] += [door] + inside
            room['blocks'] += inside  # Floors laid in block; the rock around is smoothed and engraved.
            room['zones'] += [dict(rect(a0, 5, a0 + 5, 10), code='b', type='Bedroom'),]
            room['furniture'] += [dict(door, type='Door'), dict(at(a0, 10), type='Bed'), dict(at(a0 + 1, 10), type='Cabinet'),
                                  dict(at(a0 + 5, 10), type='Box'), dict(at(a0 + 3, 7), type='Table'), dict(at(a0 + 3, 8), type='Chair')]
            room.setdefault('for', []).append(RULERS[(first_ruler + n) % len(RULERS)])
        rooms[name] = room

    rooms['city_streets4'] = streets(floors[3], 'homes')
    rooms['city_streets5'] = streets(floors[4], 'lowest')
    if chosen.get('rulers') == 'apart':
        for index in range(4):
            homes(index, floors[3], 'city_homes%d' % (index + 1))
        for index in range(4):
            rulers(index, floors[4], 'city_rulers%d' % (index + 1), index * 2)
    else:
        for index in range(2):
            homes(index, floors[3], 'city_homes%d' % (index + 1))
            rulers(index + 2, floors[3], 'city_rulers%d' % (index + 1), index * 2)
        for index in range(2):
            homes(index, floors[4], 'city_homes%d' % (index + 3))
            rulers(index + 2, floors[4], 'city_rulers%d' % (index + 3), 4 + index * 2)
        homes_more = None
    if chosen.get('guarded'):
        rooms['city_streets1'].setdefault('furniture', []).append(dict(world(0, 0, floors[0] + 1), type='Hatch'))
        rooms['city_streets1']['label'] += ', with a hatch over the city stair'
    for name, room in rooms.items():
        room['name'] = name
        room['finish'] = True
    return rooms
