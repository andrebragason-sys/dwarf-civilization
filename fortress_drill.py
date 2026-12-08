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
    from fortress_civic import guild_z
    gz = guild_z(skills)
    return gz + 1 if gz else None


def layout(skills):
    """The drill hall ('drill_hall'), or {} before the city has a site."""
    z = floor_z(skills)
    start = ((skills.get('quarry') or {}).get('plan') or {}).get('start')
    if not (z and start):
        return {}
    cx, cy = start['x'] + 52, start['y']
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
