"""The drill hall (0.99.0; the owner, 2026-12-08: "make sure the training area for
squads is at least a room with as many tiles open as the size of the squad").

The barracks in the core is three tiles by three: nine tiles for forty soldiers
in four squads, and the volunteers' squads besides. The drill hall is a room of
its own on the level above the guild floor, around the same stair: a hall of
fifteen by nine tiles (135 open tiles) under one barracks zone, room for every
squad the fort may raise (six squads and four of volunteers, ten each). Once it
stands, the squads are given it to train in; the old barracks stays as it was.
"""
WIDTH, DEPTH = 15, 9          # The hall's open tiles: 135.
SQUAD = 10                    # Members a squad.
MOST_SQUADS = 10              # Six fighting squads and four of volunteers.


def floor_z(skills):
    return __import__('fortress_city').stack_z(skills, 5)   # 0.100.157: one past the guild floor, above or below the city.


def layout(skills):
    """The drill hall ('drill_hall'), or {} before the city has a site."""
    z = floor_z(skills)
    start = __import__('fortress_rooms').deep_start(skills)  # 0.100.156: the stair in use.
    if not (z and start):
        return {}
    from fortress_floorplans import version, drill_v2
    if version(skills, 'drill') == 2:  # 0.100.97: the drill hall behind a door off the stair hall.
        return drill_v2(skills, z)
    cx, cy = __import__('fortress_rooms').mine_x(skills, start), start['y']
    half = WIDTH // 2
    world = lambda u, v: {'x': cx + u, 'y': cy + v, 'z': z}
    cells = [world(u, v) for v in range(2, 2 + DEPTH) for u in range(-half, half + 1)]
    tiles = [dict(world(0, 0), dig='UpDownStair'), world(0, 1)] + cells
    zone = {'x': cx - half, 'y': cy + 2, 'z': z, 'w': WIDTH, 'h': DEPTH, 'code': 'B', 'type': 'Barracks'}
    return {'drill_hall': {'name': 'drill_hall', 'tiles': tiles, 'zones': [zone], 'finish': False,
                           # Dug first: forty soldiers drilled in nine tiles, and many longed for training.
                           'urgent': True,
                           'label': 'the drill hall (%d open tiles: room for %d squads of %d)' % (
                               len(cells), len(cells) // SQUAD, SQUAD)}}


def open_tiles():
    return WIDTH * DEPTH


def barracks(skills, records, core_barracks):
    """Where the squads train: the drill hall once it is ready, else the core's barracks."""
    hall = layout(skills).get('drill_hall')
    if hall and (records.get('drill_hall') or {}).get('status') in ('furnishing', 'done') and \
            (records.get('drill_hall') or {}).get('zones'):
        z = hall['zones'][0]
        return {'x': z['x'], 'y': z['y'], 'z': z['z']}
    return core_barracks


# How hard the squads drill (0.99.6; the owner, 2026-12-08: "let's make sure we are not
# drilling the dwarves so much that the hospital fills up"). In 262 every member of
# every squad sparred half the year: of 125 dwarves 110 carried wounds (539 of them
# dealt by fellow dwarves) and 63 waited to be diagnosed. The drill is now a dial, set
# from the wounds of the last week and the queue at the hospital: it eases as soon as
# fresh sparring wounds mount, long before the hospital fills, and comes back a step at
# a time once both have cleared.
LEVELS = (
    # share of a squad at drill in its training months, volunteers rest, fighting squads rest
    {'name': 'steady', 'share': 0.5, 'volunteers_rest': False, 'all_rest': False},
    {'name': 'light', 'share': 0.3, 'volunteers_rest': False, 'all_rest': False},
    {'name': 'volunteers rest', 'share': 0.3, 'volunteers_rest': True, 'all_rest': False},
    {'name': 'all rest', 'share': 0.3, 'volunteers_rest': True, 'all_rest': True},
)
EASE_SECONDS = 900            # A step back toward full drill, at most once in this long.


def wanted(citizens, waiting, spar_week):
    """The drill level the wounds call for (0 = steady)."""
    n = max(citizens or 0, 1)
    if waiting > n // 4:
        return 3
    if waiting > n // 6 or spar_week > n // 5:
        return 2
    if waiting > n // 10 or spar_week > n // 10:
        return 1
    return 0


def intensity(memory, citizens, waiting, spar_week, now):
    """The level to drill at: up at once, down one step at a time (EASE_SECONDS apart)."""
    state = memory.setdefault('drill', {'level': 0, 'changed_at': 0})
    target, level = wanted(citizens, waiting, spar_week), state.get('level', 0)
    if target > level or (target < level and now - state.get('changed_at', 0) >= EASE_SECONDS):
        state.update(level=target if target > level else level - 1, changed_at=now, previous=level)
    state.update(waiting=waiting, spar_week=spar_week)
    return LEVELS[state['level']]
