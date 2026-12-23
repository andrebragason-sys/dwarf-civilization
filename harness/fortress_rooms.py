"""A fortress that grows with its dwarves: rooms as data, added as they are needed.

Behind the core's stair a wing is laid out on the same level: two corridors with
rooms between them. Each room is a small record (ground to dig, a zone, a
stockpile, furniture) handed to rooms.lua; when a room is needed is a rule here.

    corridor A (row -1)
      dining hall | pantry | dormitory          rows -4..-2
    corridor B (row -5)
      tombs       | barracks | dormitory        rows -8..-6

One room is dug at a time. A room whose ground turns out wet is left alone and
the others go on. Furniture is placed as plans: the stock table makes the beds,
tables, chairs, coffins and the hatch, and the game fits them.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'aquifer_seal.lua').read_text(encoding='utf-8') + '\n' + (ROOT / 'lua' / 'rooms.lua').read_text(encoding='utf-8')  # 0.100.107
ARRAY = ('array1', 'array2', 'array3', 'array4')  # Three carpenters, masons, jewellers; then forges and furnaces.
FARMS = ('farm2', 'farm3', 'farm4', 'farm5', 'farm6', 'farm7', 'farm8', 'farm9')
LEVELS = (1, 2, 3)  # Levels of homes under the stone quarter, dug as the dwarves need them.
MINES = tuple('mine%d' % n for n in range(1, 31))  # Deeper and deeper for ore and gems, a level at a time.
MINE_PACE = 28 * 1200  # Game ticks between one mine level's start and the next.
EXPLORE_PACE = 7 * 1200  # Faster while the mine is still looking for the grand city's site.
OFFICES = tuple('office%d' % n for n in range(1, 10))  # Officers' offices beyond the wing (0.100.85).
# A stand-in in the main fortress for each room of the shallow wing, when that room is lost (0.100.111).
STAND_INS = {'dorm2': ('homes1', 'homes2'), 'dorm3': ('homes2',), 'dining': ('hall2', 'tavern'), 'kitchen0': ('kitchens',),
             'pantry': ('larder',), 'tombs': ('catacomb',), 'offices*': ('offices',)}
ORDER = ['gate'] + list(OFFICES) + ['dorm2', 'pantry', 'kitchen0'] + list(FARMS) + ['dining', 'barracks', 'tombs', 'dorm3', 'deep_hall', 'homes1', 'larder',
         # Soon after survival: metal and gems, and tunnels to look for them.
         'hall2', 'hall3', 'foundry', 'smithy', 'prospect_a',
         'homes2', 'hospital', 'tavern', 'temple', 'works', 'prospect_b', 'library', 'offices', 'offices2', 'offices3', 'offices4', 'offices5', 'offices6', 'offices7', 'offices8',
         'kitchens', 'leather', 'cloth', 'farmwork', 'prospect_c', 'cross', 'ashery', 'bowyer', 'kilns', 'crafts',
         'prospect_d', 'brewery',
         # Private bedrooms for the dwarves who keep coming: terraces off the side streets.
         'mess1', 'mess2', 'mess3', 'mess4', 'mess5', 'mess6', 'mess7', *('mess%d' % n for n in range(8, 25)), 'garden', 'garden2', 'garden3', 'garden4', 'garden5', 'garden6', 'jail_hall', 'homes3', 'homes4', 'homes5', 'homes6', 'homes7', 'homes8'] + \
        ['catacomb'] + list(ARRAY) + [name % n for n in LEVELS for name in ('lower%d', 'lower%da', 'lower%db')] + list(MINES)
TERRACES = {'homes3': (20, 1), 'homes4': (20, -1), 'homes5': (26, 1), 'homes6': (26, -1),
            'homes7': (32, 1), 'homes8': (32, -1)}
LABELS = {'ocrypt2': 'an overflow crypt on the second mine level', 'odorm1': 'an overflow dormitory on the first mine level', 'odorm2': 'an overflow dormitory on the second mine level', 'odorm3': 'an overflow dormitory on the third mine level', 'odorm4': 'an overflow dormitory on the fourth mine level', 'barracks_hall': 'the barracks in the great hall', 'farm2': 'another farm plot beside the dormitory', 'farm3': 'a farm plot beside the third dormitory',
          'farm4': 'a farm plot beyond the dining hall', 'farm5': 'a farm plot beyond the burial hall',
          'farm6': 'a farm plot further along the dormitory corridor', 'farm7': 'a farm plot further along the far corridor',
          'farm8': 'a farm plot further beyond the dining hall', 'farm9': 'a farm plot further beyond the burial hall',
          'gate': 'a hatch over the entrance stair', 'dorm2': 'a second dormitory', 'pantry': 'a food store', 'larder': 'a food store in the stone',
          'dining': 'a dining hall', 'barracks': 'a barracks', 'tombs': 'a burial hall', 'dorm3': 'a third dormitory',
          'deep_hall': 'a broad hall in the stone below the aquifer', 'homes1': 'eight private bedrooms in the stone',
          'homes2': 'eight more private bedrooms', 'hall2': 'the great hall of the stone quarter',
          'hospital': 'a hospital', 'tavern': 'a tavern with a great dining hall', 'temple': 'a temple',
          'works': 'stone workshops below the aquifer', 'library': 'a library', 'offices': 'offices for the bookkeeper and broker',
          'hall3': 'the workshop street', 'foundry': 'a wood furnace and a smelter', 'smithy': 'a forge and a jeweller\'s workshop',
          'kitchens': 'a kitchen and a butcher\'s', 'leather': 'a tannery and a leatherworks', 'cloth': 'a loom and a clothier\'s',
          'farmwork': 'a farmer\'s workshop and a quern', 'cross': 'a cross street off the great hall',
          'ashery': 'an ashery and a dyer\'s', 'bowyer': 'a bowyer\'s and a siege workshop', 'kilns': 'a kiln and a glass furnace',
          'crafts': 'a fishery and a second craftsdwarf\'s workshop', 'brewery': 'a brewery with two more stills',
          'prospect_a': 'a prospecting tunnel', 'prospect_b': 'a second prospecting tunnel',
          'prospect_c': 'a third prospecting tunnel', 'prospect_d': 'a fourth prospecting tunnel',
          'homes3': 'a terrace of private bedrooms off the cross street',
          'homes4': 'a second terrace of bedrooms across the great hall',
          'homes5': 'a third terrace of private bedrooms', 'homes6': 'a fourth terrace of private bedrooms',
          'homes7': 'a fifth terrace of private bedrooms', 'homes8': 'a sixth terrace of private bedrooms'}
LABELS.update({name: 'an office for an officer' for name in OFFICES})
LABELS['kitchen0'] = 'a kitchen on the main level'
LABELS.update({name: 'a mine gallery %d levels below the stone quarter' % (n + 1) for n, name in enumerate(MINES)})
LABELS['mine1'] = 'a mine stair from the workshop street and a first gallery below'
LABELS.update({'array1': 'a row of three carpenter\'s workshops', 'array2': 'a row of three mason\'s workshops',
               'array3': 'a row of three jeweller\'s workshops',
               'array4': 'two more forges and a wood furnace, to arm the squads'})
LABELS.update({'granted%d' % n: 'a hall promised to a guild or a faith' for n in range(1, 61)})
LABELS.update({'mess%d' % n: 'a dining hall with a seat for many' for n in range(1, 25)})
LABELS.update({'offices%d' % n: 'an office for an officer in the main fortress' for n in range(2, 9)})
LABELS.update({'temple%d' % n: 'a temple open to every god' for n in (2, 3, 4)})
LABELS.update({'extra%d' % n: 'a room for two more workshops of a kind that is always busy' for n in range(1, 9)})
LABELS.update({'drill%d' % n: 'a drill hall for the squads' for n in (1, 2, 3)})
LABELS['beasts'] = 'a training ground for war dogs and other animals'
LABELS['garden'] = 'a statue garden'
LABELS.update({'garden%d' % n: 'statue garden %d' % n for n in range(2, 7)})
LABELS['catacomb'] = 'a catacomb of eighteen tombs below the stone quarter'
LABELS['mine_seal'] = 'a locked hatch over the mine stair, a level above the cavern'
LABELS.update({'lower%d' % n: 'a stair down and a hall on %s level below the stone quarter' % w for n, w in
               zip(LEVELS, ('a new', 'a second new', 'a third new'))})
LABELS.update({'lower%da' % n: 'eighteen private bedrooms on the %s lower level' % w for n, w in
               zip(LEVELS, ('first', 'second', 'third'))})
LABELS.update({'lower%db' % n: 'twenty more private bedrooms on the %s lower level' % w for n, w in
               zip(LEVELS, ('first', 'second', 'third'))})


def layout(plan):
    """Room records in map coordinates, from the core's start tile and direction."""
    s, (fx, fy) = plan['start'], plan['dir']
    sx, sy = fy, fx
    z = s['z'] - 1

    def at(row, col):
        return {'x': s['x'] + fx * row + sx * col, 'y': s['y'] + fy * row + sy * col, 'z': z}

    def rect(r1, r2, c1, c2):
        a, b = at(r1, c1), at(r2, c2)
        return {'x': min(a['x'], b['x']), 'y': min(a['y'], b['y']), 'z': z,
                'w': abs(a['x'] - b['x']) + 1, 'h': abs(a['y'] - b['y']) + 1}

    def tiles(r1, r2, c1, c2):
        return [at(r, c) for r in range(min(r1, r2), max(r1, r2) + 1) for c in range(min(c1, c2), max(c1, c2) + 1)]

    corridor_a, corridor_b = tiles(-1, -1, -9, 9), tiles(-5, -5, -9, 9)
    way_b = corridor_a + tiles(-4, -2, 0, 0) + corridor_b  # Through the pantry's middle to the far corridor.

    def beds(rows, c1, c2):
        return [dict(at(r, c), type='Bed') for r in rows for c in range(c1, c2 + 1)]

    rooms = {
        'gate': {'tiles': [], 'furniture': [dict(s, type='Hatch')],
                 'burrow': dict(rect(-9, 9, -9, 9), name='Inside')},
        'dorm2': {'tiles': corridor_a + tiles(-4, -2, 3, 9), 'zones': [dict(rect(-4, -2, 3, 9), code='D', type='Dormitory')],
                  'furniture': beds((-4, -2), 3, 9)},
        'pantry': {'tiles': corridor_a + tiles(-4, -2, -1, 1), 'stockpile': dict(rect(-4, -2, -1, 1), code='f')},
        'dining': {'tiles': corridor_a + tiles(-4, -2, -9, -3),
                   'zones': [dict(rect(-4, -2, -9, -3), code='h', type='DiningHall')],
                   'furniture': [dict(at(-3, c), type='Table') for c in (-8, -6, -4)] +
                                [dict(at(-4, c), type='Chair') for c in (-8, -6, -4)], 'respace': True},
        'barracks': {'tiles': way_b + tiles(-8, -6, -1, 1), 'zones': [dict(rect(-8, -6, -1, 1), code='B', type='Barracks')]},
        'tombs': {'tiles': way_b + tiles(-8, -6, -9, -3),
                  'zones': [dict(rect(r, r, c, c), code='T', type='Tomb') for r in (-8, -6) for c in (-9, -7, -5, -3)],
                  'furniture': [dict(at(r, c), type='Coffin') for r in (-8, -6) for c in (-9, -7, -5, -3)]},
        'dorm3': {'tiles': way_b + tiles(-8, -6, 3, 9), 'zones': [dict(rect(-8, -6, 3, 9), code='D', type='Dormitory')],
                  'furniture': beds((-8, -6), 3, 9)},
    }
    # More farm plots as the dwarves multiply, three by seven, beyond the wing's ends.
    for name, rows, corridor, way, cols in (('farm2', (-4, -2), -1, corridor_a, (11, 17)), ('farm3', (-8, -6), -5, way_b, (11, 17)),
                                            ('farm4', (-4, -2), -1, corridor_a, (-17, -11)), ('farm5', (-8, -6), -5, way_b, (-17, -11)),
                                            ('farm6', (-4, -2), -1, corridor_a, (19, 25)), ('farm7', (-8, -6), -5, way_b, (19, 25)),
                                            ('farm8', (-4, -2), -1, corridor_a, (-25, -19)), ('farm9', (-8, -6), -5, way_b, (-25, -19))):
        reach = tiles(corridor, corridor, 10, cols[1]) if cols[0] > 0 else tiles(corridor, corridor, cols[0], -10)
        rooms[name] = {'tiles': way + reach + tiles(rows[0], rows[1], cols[0], cols[1]),
                       'furniture': [dict(rect(rows[0], rows[1], cols[0], cols[1]), type='FarmPlot')]}
    for name, room in rooms.items():
        room['name'] = name
    return rooms


def deep_layout(quarry_plan):
    """The stone quarter, at the level where the quarry shaft reached stone: a
    hall three tiles wide running from the shaft, with private bedrooms off
    both sides (a door, then a bed), walls left between them."""
    s = {'x': quarry_plan['start']['x'], 'y': quarry_plan['start']['y'], 'z': quarry_plan['quarry_z'] + 1}
    z = s['z'] - 1

    def at(row, col):
        return {'x': s['x'] + row, 'y': s['y'] + col, 'z': z}

    hall = [at(r, c) for r in range(1, 19) for c in (-1, 0, 1)]
    top = quarry_plan.get('stair_from')
    if top and top > z:  # 0.100.85: the quarter moved down past wet ground; carry the shaft's stair down.
        hall = [dict(at(0, 0), z=level, dig='UpDownStair') for level in range(top, z, -1)] + \
            [dict(at(0, 0), dig='UpStair')] + hall

    def homes(rows):
        tiles, zones, furniture = list(hall), [], []
        for row in rows:
            for side in (-1, 1):
                door, bed = at(row, 2 * side), at(row, 3 * side)
                cabinet, chest = at(row, 4 * side), at(row, 5 * side)
                tiles += [door, bed, cabinet, chest]
                # 0.100.142: the zone covers the room's inside (bed, cabinet and chest), not the bed alone.
                inside = min((bed, chest), key=lambda t: t['y'])
                zones.append(dict(inside, w=1, h=3, code='b', type='Bedroom', old={'x': bed['x'], 'y': bed['y']}))
                furniture += [dict(door, type='Door'), dict(bed, type='Bed'),
                              dict(cabinet, type='Cabinet'), dict(chest, type='Box')]
        return {'tiles': tiles, 'zones': zones, 'furniture': furniture}

    # Beyond the bedrooms the hall goes on, with the city's public rooms off both sides.
    hall2 = [at(r, c) for r in range(19, 41) for c in (-1, 0, 1)]
    way = hall + hall2

    def block(r1, r2, side):
        cols = range(2, 7) if side > 0 else range(-6, -1)
        return [at(r, c) for r in range(r1, r2 + 1) for c in cols]

    def area(r1, r2, side):
        a, b = at(r1, 2 * side), at(r2, 6 * side)
        return {'x': min(a['x'], b['x']), 'y': min(a['y'], b['y']), 'z': z,
                'w': abs(a['x'] - b['x']) + 1, 'h': abs(a['y'] - b['y']) + 1}

    def piece(kind, row, col, **more):
        return dict(at(row, col), type=kind, **more)

    cross = way + [at(r, c) for r in (19, 20) for c in list(range(2, 21)) + list(range(-20, -1))]

    def side_shops(c1, first, second):
        """A room off the cross street, five wide and seven long, between the
        bedrooms' outer wall and the street: two workshops or furnaces."""
        return {'tiles': cross + [at(r, c) for r in range(12, 19) for c in range(c1, c1 + 5)],
                'furniture': [piece(first[0], 12, c1 + 1, subtype=first[1]), piece(second[0], 16, c1 + 1, subtype=second[1])]}

    def shops(row, side, first, second, access=None):
        """A room seven long with two workshops or furnaces (each three by three)."""
        col = 3 if side > 0 else -5
        if access is None:
            access = way + [at(r, c) for r in range(41, min(row + 8, 65)) for c in (-1, 0, 1)]
        return {'tiles': access + block(row, row + 6, side),
                'furniture': [piece(first[0], row, col, subtype=first[1]), piece(second[0], row + 4, col, subtype=second[1])]}

    def tunnel(row):
        return {'tiles': way + [at(row, c) for c in range(2, 33)] + [at(row, -c) for c in range(2, 33)]}

    def terrace(street, side):
        """Thirteen private bedrooms in a row off a side street, a wall between
        each: from the street a door, then a bed, a cabinet and a chest."""
        cells = []
        for col in range(8, 33, 2):
            door, bed, cabinet, chest = (at(street + n, col * side) for n in (1, 2, 3, 4))
            # A bedroom is dug only where rock still stands on both sides and at its end
            # (the miners have followed ore through some of this ground).
            sides = [at(street + n, (col + d) * side) for n in (1, 2, 3, 4) for d in (-1, 1)] + [at(street + 5, col * side)]
            cells.append({'tiles': [door, bed, cabinet, chest], 'sides': sides,
                          'zone': dict(bed, w=1, h=1, code='b', type='Bedroom'),
                          'furniture': [dict(door, type='Door'), dict(bed, type='Bed'),
                                        dict(cabinet, type='Cabinet'), dict(chest, type='Box')]})
        return {'tiles': list(tunnel(street)['tiles']) + (cross if street == 20 else []), 'cells': cells}

    rooms = {
        'deep_hall': {'tiles': hall}, 'homes1': homes((3, 5, 7, 9)), 'homes2': homes((11, 13, 15, 17)),
        'hall2': {'tiles': way},
        'hospital': {'tiles': way + block(21, 25, 1),
                     'zones': [dict(area(21, 25, 1), code='m{location=hospital}', type='MeetingHall')],
                     'furniture': [piece('Bed', r, 6) for r in (21, 23, 25)] + [piece('Table', 23, 4), piece('Box', 21, 3)]},
        'temple': {'tiles': way + block(21, 25, -1),
                   'zones': [dict(area(21, 25, -1), code='m{location=temple}', type='MeetingHall')],
                   'furniture': [piece('Box', 25, -6)]},  # For the temple's instruments (0.78.0).
        'tavern': {'tiles': way + block(27, 31, 1),
                   'zones': [dict(area(27, 31, 1), code='h{location=tavern}', type='DiningHall')],
                   'furniture': [piece('Table', r, 4) for r in (27, 29, 31)] + [piece('Chair', r, 3) for r in (27, 29, 31)] +
                                # Chests for the tavern's goblets and instruments (0.78.0): it kept none.
                                [piece('Box', r, 6) for r in (27, 31)]},
        'library': {'tiles': way + block(27, 31, -1),
                    'zones': [dict(area(27, 31, -1), code='m{location=library}', type='MeetingHall')],
                    'furniture': [piece('Table', 28, -4), piece('Chair', 28, -5), piece('Table', 30, -4), piece('Chair', 30, -5),
                                  piece('Box', 27, -6),
                                  # Bookcases for the written works and a second chest for blank quires (0.77.0).
                                  ] + [piece('Bookcase', r, -6) for r in (28, 29, 30, 31)] + [piece('Box', 31, -3)]},
        'works': {'tiles': way + block(33, 39, 1),
                  'furniture': [piece('Workshop', 33, 3, subtype='Masons'), piece('Workshop', 37, 3, subtype='Mechanics')]},
        # The workshop street: every kind of workshop the fortress can use.
        'hall3': {'tiles': way + [at(r, c) for r in range(41, 65) for c in (-1, 0, 1)]},
        # A cross street off the great hall, both ways (the first street's far end met
        # water, and so did the ground behind the shaft).
        'cross': {'tiles': cross},
        'foundry': shops(41, 1, ('Furnace', 'WoodFurnace'), ('Furnace', 'Smelter')),
        'smithy': shops(41, -1, ('Workshop', 'MetalsmithsForge'), ('Workshop', 'Jewelers')),
        'kitchens': shops(49, 1, ('Workshop', 'Kitchen'), ('Workshop', 'Butchers')),
        'leather': shops(49, -1, ('Workshop', 'Tanners'), ('Workshop', 'Leatherworks')),
        'cloth': shops(57, 1, ('Workshop', 'Loom'), ('Workshop', 'Clothiers')),
        'farmwork': dict(shops(57, -1, ('Workshop', 'Farmers'), ('Workshop', 'Quern'))),
        'ashery': side_shops(8, ('Workshop', 'Ashery'), ('Workshop', 'Dyers')),
        'bowyer': side_shops(-12, ('Workshop', 'Bowyers'), ('Workshop', 'Siege')),
        'kilns': side_shops(14, ('Furnace', 'Kiln'), ('Furnace', 'GlassFurnace')),
        'crafts': side_shops(-18, ('Workshop', 'Fishery'), ('Workshop', 'Craftsdwarfs')),
        # One still brews one barrel at a time: two more, where the cross street ends.
        'brewery': side_shops(20, ('Workshop', 'Still'), ('Workshop', 'Still')),
        # Prospecting tunnels run out from the hall between the rooms, both ways.
        'prospect_a': tunnel(20), 'prospect_b': tunnel(26), 'prospect_c': tunnel(32),
        'prospect_d': tunnel(40),
        'offices': {'tiles': way + block(33, 39, -1),
                    'zones': [dict(area(33, 35, -1), code='o', type='Office'), dict(area(37, 39, -1), code='o', type='Office')],
                    'furniture': [piece('Table', 34, -4), piece('Chair', 34, -5), piece('Table', 38, -4), piece('Chair', 38, -5)]},
    }
    for name, (street, side) in TERRACES.items():
        rooms[name] = terrace(street, side)

    # New levels of homes under the stone quarter: a stair in the middle of the
    # bedroom hall, and on each level a hall with private bedrooms off both sides.
    def lower(n):
        zz = z - n
        low = lambda row, col: {'x': s['x'] + row, 'y': s['y'] + col, 'z': zz}
        stairs = [dict(at(10, 0), z=z - k, dig='DownStair' if k == 0 else 'UpDownStair') for k in range(n + 1)]
        hall_n = stairs + [low(r, c) for r in range(1, 41) for c in (-1, 0, 1) if (r, c) != (10, 0)]

        def bedrooms(rows):
            cells = []
            for row in rows:
                for side in (-1, 1):
                    door, bed, cabinet, chest = (low(row, c * side) for c in (2, 3, 4, 5))
                    sides = [low(row + d, c * side) for c in (2, 3, 4, 5) for d in (-1, 1)] + [low(row, 6 * side)]
                    cells.append({'tiles': [door, bed, cabinet, chest], 'sides': sides,
                                  'zone': dict(bed, w=1, h=1, code='b', type='Bedroom'),
                                  'furniture': [dict(door, type='Door'), dict(bed, type='Bed'),
                                                dict(cabinet, type='Cabinet'), dict(chest, type='Box')]})
            return {'tiles': list(hall_n), 'cells': cells}
        return {'lower%d' % n: {'tiles': hall_n}, 'lower%da' % n: bedrooms(range(3, 20, 2)),
                'lower%db' % n: bedrooms(range(21, 40, 2))}
    for n in LEVELS:
        rooms.update(lower(n))
    # A catacomb beyond the end of the first lower hall: eighteen tombs, each its own.
    low = lambda row, col: {'x': s['x'] + row, 'y': s['y'] + col, 'z': z - 1}
    graves = [low(r, c) for r in (43, 45, 47) for c in (-6, -4, -2, 2, 4, 6)]
    # The workshop array: three carpenter's, three mason's and three jeweller's,
    # for a fort past fifty to a hundred dwarves, in rows beside the third mine
    # level's long gallery (the ground beyond the catacomb lies under old water).
    def array_block(row, cols, kind):
        zz = z - 3
        at3 = lambda r, c: {'x': s['x'] + r, 'y': s['y'] + c, 'z': zz}
        kinds = kind if isinstance(kind, tuple) else (('Workshop', kind),) * 3
        return {'tiles': mine(3)['tiles'] + [at3(r, c) for r in range(row, row + 3) for c in cols],
                'furniture': [dict(at3(row, c), type=t, subtype=k) for c, (t, k) in zip((cols[0], cols[0] + 4, cols[0] + 8), kinds)]}
    rooms['catacomb'] = {'tiles': lower(1)['lower1']['tiles'] + [low(41, c) for c in (-1, 0, 1)] +
                                  [low(r, c) for r in range(42, 49) for c in range(-6, 7)],
                         'zones': [dict(g, w=1, h=1, code='T', type='Tomb') for g in graves],
                         'furniture': [dict(g, type='Coffin') for g in graves]}

    # The mine: a stair down from the middle of the workshop street (clear of the
    # levels of homes), a hatch over it, and on each level a gallery in a cross.
    # The miners follow whatever ore and gems the galleries uncover.
    def mine(n):
        zz = z - n
        stairs = [dict(at(52, 0), z=z - k, dig='DownStair' if k == 0 else 'UpDownStair') for k in range(n + 1)]
        gallery = [{'x': s['x'] + 52, 'y': s['y'] + c, 'z': zz} for c in range(-30, 31) if c] + \
                  [{'x': s['x'] + r, 'y': s['y'], 'z': zz} for r in range(44, 61) if r != 52]
        return {'tiles': stairs + gallery, 'furniture': [dict(at(52, 0), type='Hatch')], 'mine': True}
    for n, name in enumerate(MINES, 1):
        rooms[name] = mine(n)
    rooms.update({'array1': array_block(53, range(3, 14), 'Carpenters'), 'array2': array_block(53, range(-13, -2), 'Masons'),
                  'array3': array_block(49, range(3, 14), 'Jewelers'),
                  'array4': array_block(49, range(-13, -2), (('Workshop', 'MetalsmithsForge'), ('Workshop', 'MetalsmithsForge'),
                                                              ('Furnace', 'WoodFurnace')))})
    for name, room in rooms.items():
        room['name'] = name
        room['finish'] = not room.get('mine')  # Stone rooms are smoothed and engraved; a mine is left rough.
    # A screw press beside the quern (0.77.0): pig-tail slurry pressed into paper for the libraries.
    rooms['farmwork']['furniture'] = rooms['farmwork']['furniture'] + [piece('Workshop', 63, -5, subtype='Custom', custom='SCREW_PRESS')]
    return rooms


def box(quarry_plan):
    """The ground the stone quarter covers, for following veins."""
    s = quarry_plan['start']
    return {'x1': s['x'] - 3, 'x2': s['x'] + 66, 'y1': s['y'] - 34, 'y2': s['y'] + 34,
            'z1': quarry_plan['quarry_z'], 'z2': quarry_plan['quarry_z']}


PROSPECT = (ROOT / 'lua' / 'prospect.lua').read_text(encoding='utf-8')


def bedroom_walls(plan):
    """Every private bedroom's side tiles that belong to no planned room: these
    stay rock (veins are not followed through them) and, if dug away, are walled
    again (0.71.0). Sets `wall_sides` on each cell; returns the keys 'x,y,z'."""
    key = lambda q: '%d,%d,%d' % (q['x'], q['y'], q['z'])
    planned = set()
    for room in plan.values():
        for t in room.get('tiles') or []:
            planned.add(key(t))
        for cell in room.get('cells') or []:
            for t in cell.get('tiles') or []:
                planned.add(key(t))
    keep = set()
    for room in plan.values():
        for cell in room.get('cells') or []:
            sides = [s for s in cell.get('sides') or [] if key(s) not in planned]
            cell['wall_sides'] = sides
            keep.update(key(s) for s in sides)
        # Bedrooms of the older plan (a door, a bed, a cabinet and a chest in a row
        # off a hall): the bedroom is the furniture joined to its bed; its sides are
        # every tile around it that no room plans.
        # The rulers' rooms (0.100.0): the ring around each room no plan uses is walled,
        # so the fine rooms are closed (two had been dug open into each other).
        if room.get('blocks'):
            sides = {}
            for z in room.get('zones') or []:
                if z.get('type') != 'Bedroom':
                    continue
                x1, y1, x2, y2 = z['x'] - 1, z['y'] - 1, z['x'] + z.get('w', 1), z['y'] + z.get('h', 1)
                for x in range(x1, x2 + 1):
                    for y in range(y1, y2 + 1):
                        if x in (x1, x2) or y in (y1, y2):
                            q = {'x': x, 'y': y, 'z': z['z']}
                            if key(q) not in planned:
                                sides[key(q)] = q
            room['wall_sides'] = list(sides.values())
            keep.update(sides)
            continue
        beds = [z for z in room.get('zones') or [] if z.get('type') == 'Bedroom' and z.get('w', 1) == 1 and z.get('h', 1) == 1]
        if beds and not room.get('cells'):
            places = {(f['x'], f['y'], f['z']): f['type'] for f in room.get('furniture') or []}
            sides = {}
            for bed in beds:
                start = (bed['x'], bed['y'], bed['z'])
                seen, todo = {start}, [start]
                while todo:
                    x, y, zz = todo.pop()
                    if places.get((x, y, zz)) == 'Door' and (x, y, zz) != start:
                        continue  # The door closes the bedroom; the hall beyond is not part of it.
                    for n in ((x + 1, y, zz), (x - 1, y, zz), (x, y + 1, zz), (x, y - 1, zz)):
                        if n in places and n not in seen:
                            seen.add(n)
                            todo.append(n)
                for x, y, zz in seen:
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            q = {'x': x + dx, 'y': y + dy, 'z': zz}
                            if key(q) not in planned:
                                sides[key(q)] = q
            room['wall_sides'] = list(sides.values())
            keep.update(sides)
    return sorted(keep)


def prospect(steward, snapshot, area, keep=(), only=None, auto=False):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'designate': True, 'box': area, 'keep': list(keep),
               'auto': auto}
    if only in ('ores', 'gems'):
        payload['only'] = only
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + PROSPECT)
    if 'PROSPECT_RESULT:' not in output:
        raise RuntimeError('No prospecting receipt')
    return json.JSONDecoder().raw_decode(output.split('PROSPECT_RESULT:', 1)[1].lstrip())[0]


def old_walls(controller, snapshot, memory, plan, quarry_plan):
    """0.100.452: ore and coal beside old workings, clear of every room on the plans. Returns a message or None."""
    from fortress_oreveins import follow
    from fortress_quarter import quarter_of
    from fortress_rules import MAP_W
    from fortress_seasoncouncil import choice
    return follow(controller, snapshot, plan, quarter_of(memory, 0, quarry_plan['start'], MAP_W), quarry_plan['start'], quarry_plan['quarry_z'],
                  needed_only=choice(controller.a['skills'], 'veins', 'all') == 'none')


def _bedrooms(skills):
    """(beds planned, beds still missing) for each private-bedroom room that is dug."""
    records = (skills.get('rooms') or {}).get('rooms') or {}
    for name, record in records.items():
        if name.startswith(('homes', 'lower', 'city_homes')) and record.get('status') in ('furnishing', 'done'):
            missing = record.get('missing')
            yield record.get('slots', 0) // 4, (missing.get('Bed', 0) if isinstance(missing, dict) else 0)
        elif name.startswith('city_rulers') and record.get('status') in ('furnishing', 'done'):
            missing = record.get('missing')  # Two fine rooms, a bed in each.
            yield 2, (missing.get('Bed', 0) if isinstance(missing, dict) else 0)


def overflow_dorm(quarry_plan, n, top):
    """An overflow dormitory (0.100.128) on mine level n: a 9x10 room beside the gallery, 20 beds, zoned a dormitory.
    For when the main fortress's levels are full and the grand city has no site yet (Brassvessels: 139 dwarves, beds for
    about 90, 'lacks a bedroom' among the commonest bad thoughts). The stair and the gallery itself are never built on."""
    s = quarry_plan['start']
    z = mine_z(dict(quarry_plan, mine_z=quarry_plan.get('mine_z') or top - 6)) - n
    side = 1 if n % 2 else -1
    xs = [s['x'] + side * dx for dx in range(1, 10)]
    ys = [s['y'] + dy for dy in range(3, 13)]
    tiles = [{'x': x, 'y': y, 'z': z} for x in xs for y in ys]
    beds = [{'x': x, 'y': y, 'z': z, 'type': 'Bed'} for x in xs[1::2] for y in ys[::2]]
    zone = {'x': min(xs), 'y': min(ys), 'z': z, 'w': 9, 'h': 10, 'code': 'D', 'type': 'Dormitory'}
    # The way in: the gallery tiles at the room's side, already dug.
    return {'name': 'odorm%d' % n, 'tiles': tiles, 'zones': [zone], 'furniture': beds}


def overflow_crypt(quarry_plan, n, top, side=1, name=None):
    """An overflow crypt (0.100.132) on mine level n, north of the gallery (the dormitories lie south): a 9x10 room with
    twenty coffins, each its own tomb. Brassvessels' tombs were lost with the shallow wing and eighteen of its dead lay
    unburied in the halls: miasma, grief and ghosts. `side` -1 lays it north-west (0.100.300, mourning)."""
    s = quarry_plan['start']
    z = mine_z(dict(quarry_plan, mine_z=quarry_plan.get('mine_z') or top - 6)) - n
    xs = [s['x'] + side * dx for dx in range(1, 10)]
    ys = [s['y'] - dy for dy in range(3, 13)]
    tiles = [{'x': x, 'y': y, 'z': z} for x in xs for y in ys]
    graves = [{'x': x, 'y': y, 'z': z} for x in xs[1::2] for y in ys[::2]]
    return {'name': name or 'ocrypt%d' % n, 'tiles': tiles, 'furniture': [dict(g, type='Coffin') for g in graves],
            'zones': [dict(g, w=1, h=1, code='T', type='Tomb') for g in graves]}


def hall_room(cx, cy, z, way, door, shape, kind, name, label):
    """A round (radius 11) or diamond (14 to each point) hall centred at (cx, cy, z) behind the tunnel `way`, the door
    on `door`: memorial slabs in rows on every other tile, the aisle through the middle and a ring along the walls kept
    clear (kind 'memorial', its 'places'); or a coffin and its own tomb on each of those places (kind 'crypt')."""
    reach = 11 if shape == 'round' else 14
    inside = (lambda u, v: u * u + v * v <= reach * reach + reach) if shape == 'round' else \
        (lambda u, v: abs(u) + abs(v) <= reach)
    cells = [(u, v) for u in range(-reach, reach + 1) for v in range(-reach, reach + 1) if inside(u, v)]
    hall = [{'x': cx + u, 'y': cy + v, 'z': z} for u, v in cells]
    rim = {(u, v) for u, v in cells if any(not inside(u + a, v + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))}
    across = door['x'] == cx   # The aisle runs from the door through the middle.
    places = [{'x': cx + u, 'y': cy + v, 'z': z} for u, v in cells
              if u % 2 == 0 and v % 2 == 0 and (u != 0 if across else v != 0) and (u, v) not in rim]
    places.sort(key=lambda t: (abs(t['x'] - cx) + abs(t['y'] - cy), t['y'], t['x']))
    if kind == 'crypt':
        return {'name': name, 'tiles': way + hall,
                'furniture': [dict(door, type='Door')] + [dict(p, type='Coffin') for p in places],
                'zones': [dict(p, w=1, h=1, code='T', type='Tomb') for p in places], 'places': [],
                'shape': shape, 'burial': True, 'urgent': True,
                'label': 'a %s crypt hall %s, %d tombs' % (shape, label, len(places))}
    return {'name': name, 'tiles': way + hall, 'furniture': [dict(door, type='Door')], 'places': places,
            'shape': shape, 'memorial': True, 'urgent': True,
            'label': 'a %s memorial hall %s, room for %d memorials' % (shape, label, len(places))}


def memorial_hall(quarry_plan, n, top, side, shape, kind='memorial'):
    """A memorial hall (0.100.305; owner 2026-12-20 22:40: "there seem to be a lot of memorial slabs in the hallways ...
    lets not make this a habit, but place them in large/huge round or diamond shaped memorial rooms"). On mine level n,
    off the gallery along the free column between its quarters (side -1 north, 1 south), past the quarters; or, as a
    crypt hall (0.100.310), a coffin and tomb on each place. Returns the room; its 'places' are where slabs stand."""
    s = quarry_plan['start']
    z = mine_z(dict(quarry_plan, mine_z=quarry_plan.get('mine_z') or top - 6)) - n
    reach = 11 if shape == 'round' else 14
    cy = s['y'] + side * (14 + reach)
    way = [{'x': s['x'], 'y': s['y'] + side * d, 'z': z} for d in range(3, 14)]
    name = ('crypthall' if kind == 'crypt' else 'memhall') + '%d%s' % (n, 'n' if side < 0 else 's')
    return hall_room(s['x'], cy, z, way, way[-1], shape, kind, name, 'on mine level %d' % n)


def site_hall(spec, name):
    """A hall at a site found by lua/hallsite.lua (0.100.313): spec {'site': {cx, cy, z, way}, 'shape', 'kind'}."""
    st = spec['site']
    way = [dict(t) for t in st['way']]
    from fortress_rules import level_name
    return hall_room(st['cx'], st['cy'], st['z'], way, way[0], spec['shape'], spec.get('kind', 'memorial'), name,
                     'at %s' % level_name(st['z'], None))


SOLID = """local t=require('json').decode(%s) local bad,seen=0,0
for _,c in ipairs(t) do
 local f=dfhack.maps.getTileFlags(c.x,c.y,c.z)
 if not f then bad=bad+1 elseif not f.hidden then
  seen=seen+1
  local tt=dfhack.maps.getTileType(c.x,c.y,c.z)
  local sh=tt and df.tiletype_shape[df.tiletype.attrs[tt].shape]
  if sh~='WALL' or dfhack.buildings.findAtTile(c.x,c.y,c.z) or dfhack.constructions.findAtTile(c.x,c.y,c.z) then bad=bad+1 end
 end
end
print('SOLID_RESULT:'..bad..' '..seen)"""


def solid_ground(controller, room):
    """True when every tile the dwarves can see of a memorial hall and the ring around it is whole natural rock, nothing
    dug, built or constructed (0.100.305): a hall must not cut into rooms already there. Hidden tiles are dug blind; what
    they hold is not looked at (fair play)."""
    from fortress_autonomy import lua_string
    cells = {(t['x'], t['y'], t['z']) for t in room['tiles'][11:]}   # The hall; the way in may cross dug ground.
    ring = {(x + a, y + b, z) for x, y, z in cells for a in (-1, 0, 1) for b in (-1, 0, 1)}
    tiles = [{'x': x, 'y': y, 'z': z} for x, y, z in sorted(ring)]
    try:
        out = controller.steward._run('lua', SOLID % lua_string(json.dumps(tiles)))
        bad = int(out.split('SOLID_RESULT:', 1)[1].split()[0])
    except Exception as exc:
        controller.loop.event('memorial_hall_check_failed', error=str(exc)[:200])
        return False
    return bad == 0


HALLSITE = (ROOT / 'lua' / 'hallsite.lua').read_text(encoding='utf-8')


def find_hall_site(controller, zs, start, shape, key):
    """One slice of the search for a hall site (lua/hallsite.lua): {'state': 'found'|'searching'|'none', 'site'}."""
    from fortress_autonomy import lua_string
    payload = {'zs': zs, 'cx': start['x'], 'cy': start['y'], 'span': 60, 'reach': 11 if shape == 'round' else 14,
               'shape': shape, 'key': key}
    try:
        out = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + HALLSITE)
        return json.JSONDecoder().raw_decode(out.split('HALLSITE_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('memorial_hall_search_failed', error=str(exc)[:200])
        return {}


def graves_planned(skills, room):
    """A crypt hall laid takes its tombs off the graves the spring cleaning found missing (0.100.313), so halls are laid
    only until every body has one."""
    n = len([f for f in room.get('furniture') or [] if f.get('type') == 'Coffin'])
    sc = skills.setdefault('springclean', {})
    if n:
        sc['graves_needed'] = max(0, (sc.get('graves_needed') or 0) - n)


def memorial_halls(skills):
    """The memorial halls begun or planned (records), as rooms, in the order they are laid."""
    rooms = skills.get('rooms') or {}
    quarry = (skills.get('quarry') or {}).get('plan') or {}
    top = rooms.get('quarter_top')
    if not (quarry.get('start') and top):
        return []
    out = []
    for name, spec in sorted((rooms.get('memorial_halls') or {}).items()):
        if spec.get('refused') or spec.get('kind', 'memorial') != 'memorial':
            continue
        out.append(site_hall(spec, name) if spec.get('site') else memorial_hall(quarry, spec['n'], top, spec['side'], spec['shape']))
    return out


def overflow_slot(memory, records, name, deepest=4, skip=()):
    """A free quarter beside a dug mine level's gallery for an overflow room (0.100.135): (level, side_x, side_y), kept.
    The dormitories take the south side (east on odd levels, west on even), the crypt the north-east of level two.
    0.100.346: `deepest` reaches further down for the overflow storerooms (the sixteen quarters of levels 1-4 were all
    taken by 283); a level whose next level down met a cavern or water is passed over."""
    slots = memory.setdefault('overflow_slots', {})
    if name in slots:
        return tuple(slots[name])
    taken = {tuple(v) for v in slots.values()} | {(2, 1, -1)} | \
        {(k, 1 if k % 2 else -1, 1) for k in range(1, 5)}   # Dormitories and the crypt keep theirs.
    for n in range(1, deepest + 1):
        if (records.get(MINES[n - 1]) or {}).get('status') not in ('furnishing', 'done'):
            continue
        if n > 4 and (records.get(MINES[n]) or {}).get('status') in ('breached', 'flooded'):
            continue
        if n in skip:
            continue
        for sx in (1, -1):
            for sy in (1, -1):
                if (n, sx, sy) not in taken:
                    slots[name] = [n, sx, sy]
                    return n, sx, sy
    return None


def overflow_shops(quarry_plan, name, slot, top):
    """Workshops the main fortress has no room for, in a 9x10 room beside a mine level's gallery (0.100.135; Brassvessels'
    third array, three jewellers', waited for the grand city)."""
    from fortress_quarter import SHOPS
    n, sx, sy = slot
    s = quarry_plan['start']
    z = mine_z(dict(quarry_plan, mine_z=quarry_plan.get('mine_z') or top - 6)) - n
    xs = sorted(s['x'] + sx * dx for dx in range(1, 10))
    ys = sorted(s['y'] + sy * dy for dy in range(3, 13))
    tiles = [{'x': x, 'y': y, 'z': z} for x in xs for y in ys]
    corners = [(xs[0], ys[1]), (xs[4], ys[1]), (xs[0], ys[5]), (xs[4], ys[5])]
    furniture = [{'x': cx, 'y': cy, 'z': z, 'type': shop[0], 'subtype': shop[1]} for (cx, cy), shop in zip(corners, SHOPS[name])]
    return {'name': 'o_' + name, 'tiles': tiles, 'furniture': furniture, 'finish': True}


STORE_DEEPEST = 7   # 0.100.346: the overflow storerooms may go down to mine level 7.


def overflow_store(quarry_plan, kind, slot, top):
    """An overflow storeroom (0.100.344) for one kind of goods: a 9x10 room beside a mine level's gallery, the same room
    an overflow workshop takes, all of it a stockpile of that kind (fortress_storage)."""
    from fortress_storage import KINDS
    n, sx, sy = slot
    s = quarry_plan['start']
    z = mine_z(dict(quarry_plan, mine_z=quarry_plan.get('mine_z') or top - 6)) - n
    xs = sorted(s['x'] + sx * dx for dx in range(1, 10))
    ys = sorted(s['y'] + sy * dy for dy in range(3, 13))
    tiles = [{'x': x, 'y': y, 'z': z} for x in xs for y in ys]
    pile = {'x': xs[0], 'y': ys[1], 'z': z, 'w': len(xs), 'h': len(ys) - 1, 'code': KINDS[kind]}
    return {'name': 'ostore_' + kind, 'tiles': tiles, 'furniture': [], 'stockpiles': [pile], 'finish': True,
            'label': 'an overflow storeroom for %s on mine level %d' % (kind.replace('_', ' '), n)}


SPARE_BEDROOMS = 20   # 0.100.416 (the owner, 2026-12-22 21:15: "at least 20 more bedrooms ready than dwarves that currently reside")


def bedrooms_coming(skills):
    """Private bedrooms built and being furnished."""
    return sum(planned for planned, _ in _bedrooms(skills))


def order_of_homes(names):
    return [n for n in names if n.startswith('homes') or (n.startswith('lower') and n[-1:] in 'ab')]


def beds_built(skills):
    records = (skills.get('rooms') or {}).get('rooms') or {}
    dorms = sum((records.get(n) or {}).get('built', 0) for n in ('dorm2', 'dorm3') if 'dorm' not in ((skills.get('rooms') or {}).get('given_up') or [])) + \
        sum((r or {}).get('built', 0) for n, r in records.items() if n.startswith('odorm'))
    homes = sum(planned - missing for planned, missing in _bedrooms(skills))
    return ((skills.get('core') or {}).get('dorm') or {}).get('placed', 0) + dorms + homes


def beds_coming(skills):
    """Beds built plus those planned in bedrooms already dug."""
    records = (skills.get('rooms') or {}).get('rooms') or {}
    odorm = sum(((r or {}).get('missing') or {}).get('Bed', 0) for n, r in records.items()
                if n.startswith('odorm') and isinstance((r or {}).get('missing'), dict))
    return beds_built(skills) + sum(missing for _, missing in _bedrooms(skills)) + odorm


def wanted(controller, snapshot, memory):
    """Which rooms the fort needs now, in building order."""
    skills = controller.a.get('skills', {})
    # Everyone who lives in the hold, residents too (0.100.95; owner 2026-12-13: "the harness don't feel the need
    # to add any bedrooms to the hold, yet there are over 90 citizens"): 38 citizens and 54 residents slept in 52 beds.
    citizens = max(snapshot.get('citizens', 0), snapshot.get('dwellers') or 0)
    core = skills.get('core') or {}
    beds = beds_built(skills)
    records = memory.get('rooms', {})
    stone = (skills.get('quarry') or {}).get('status') in ('quarried', 'done') and \
        bool(((skills.get('quarry') or {}).get('plan') or {}).get('quarry_z'))
    # 0.100.116: a room that will never be built (lost) or has stalled for two game days holds nothing back.
    now_tick = game_now(snapshot) if 'year' in snapshot and 'tick' in snapshot else None
    gone = lambda name: (records.get(name) or {}).get('status') in ('flooded', 'skipped', 'breached')
    moving_on = lambda name: gone(name) or stalled(memory, name, now_tick)
    started = lambda name: (records.get(name) or {}).get('status') in ('furnishing', 'done') or moving_on(name)
    done = lambda name: (records.get(name) or {}).get('status') == 'done' or moving_on(name)
    settled = lambda name: (records.get(name) or {}).get('status') in ('furnishing', 'done', 'flooded', 'skipped', 'breached')
    status_of = lambda name: (records.get(name) or {}).get('status')
    from fortress_stonestore import stone_wanted
    deaths = bool((controller.a.get('saga_deaths') or 0)) or citizens >= 15
    need = {
        'gate': core.get('status') == 'ready',
        'dorm2': citizens > 8,
        'pantry': core.get('status') in ('dug', 'ready'),
        'dining': citizens >= 10,
        'barracks': bool((skills.get('defence') or {}).get('squad')),
        'tombs': deaths,
        'dorm3': citizens > 22 and beds < citizens,
        # The stone quarter: once stone is reached and the wing's dormitory is dug, or lost (0.100.109: Brassvessels'
        # wing stood under seven feet of pool water, its dormitory 'flooded', and the main fortress waited for it for ever).
        # 0.100.387: seven dwarves need no second dormitory: the main fortress's core is then begun at once.
        'deep_hall': stone and (settled('dorm2') or citizens <= 8 or stone_wanted(skills)),
        'homes1': stone and done('deep_hall'),
        'homes2': stone and done('homes1') and (started('homes2') or bedrooms_coming(skills) < citizens + SPARE_BEDROOMS),
        # The city's public rooms, each once the one before it is dug.
        'hall2': stone and started('homes1'),
        'hospital': stone and done('hall2') and citizens >= 10,
        'tavern': stone and started('hospital') and citizens >= 15,
        'temple': stone and started('tavern'),
        'works': stone and started('temple'),
        'library': stone and started('works') and citizens >= 20,
        'offices': stone and started('works') and citizens >= 20,
        # Metal and gems come soon after survival: straight after the first bedrooms.
        'hall3': stone and done('hall2'),
        'foundry': stone and done('hall3'),
        'smithy': stone and started('foundry'),
        'prospect_a': stone and started('smithy'),
        'prospect_b': stone and started('works'),
        'kitchens': stone and started('works'),
        'leather': stone and started('kitchens'),
        'cloth': stone and started('leather'),
        'farmwork': stone and started('cloth'),
        'prospect_c': stone and started('farmwork'),
        'cross': stone and started('farmwork'),
        'ashery': stone and done('cross'),
        'bowyer': stone and started('ashery'),
        'kilns': stone and started('bowyer'),
        'crafts': stone and started('kilns'),
        'prospect_d': stone and started('crafts'),
        'brewery': stone and done('cross') and citizens >= 40,
        # 0.100.400: a jail among the halls where no floor of its own fits (a cavern close under the fort).
        'jail_hall': stone and done('cross') and citizens >= 20 and bool((skills.get('justice') or {}).get('no_jail_level')),
        # 0.100.415: seats for all: the first dining hall holds six, the tavern eight.
        'mess1': stone and done('cross') and citizens >= 35,
        'mess2': stone and done('mess1') and citizens >= 90,
        'mess3': stone and done('mess2') and citizens >= 150,
        **{'mess%d' % n: stone and done('mess%d' % (n - 1)) and citizens >= 50 * n for n in range(4, 25)},
        # 0.100.417: a temple open to all, when the one there is was given to a faith that asked.
        **{'garden%d' % n: False for n in range(2, 7)},
        'garden': False,  # Only when the council asks for it (fortress_bottleneck.next_room).
        'larder': False,  # Only as the stand-in for a lost pantry (0.100.111).
    }
    for name in memory.get('asked_rooms') or []:   # Asked for out of turn (fortress_bottleneck, 0.100.393).
        if name in need and stone and done('deep_hall'):
            need[name] = True
    # The wing lost to water (0.100.109): its dining hall, kitchen and offices are taken up by the main fortress at once.
    # 0.100.111: as a player does, a room lost to water, magma or a cavern has its job done elsewhere at once: each room
    # of the shallow wing has a stand-in in the main fortress, asked for (without its usual population gate) as soon as
    # the main fortress's first hall stands. The stand-ins follow the build order's own chain.
    lost = lambda name: status_of(name) in ('flooded', 'skipped', 'breached')
    stand_in_ready = stone and done('deep_hall')
    for name, stand_ins in STAND_INS.items():
        if (any(lost(n) for n in OFFICES) if name == 'offices*' else lost(name)) and stand_in_ready:
            for n in stand_ins:
                if n in need:
                    need[n] = True
                    if n not in memory.setdefault('stand_ins', {}):
                        memory['stand_ins'][n] = name
                        controller.loop.event('room_stand_in', lost=name, stand_in=n)
    # More bedrooms whenever the dwarves outnumber the beds built and coming; each
    # terrace needs its street, and the one before it dug.
    room_for = beds_coming(skills)
    # 0.100.140: bedrooms ahead of the next migrant wave, a tenth of the fort (four at least), as a player builds them;
    # with the quarter full they go into a wing of compact bedrooms joined to a level.
    # 0.100.416: private bedrooms are counted now, not beds: twenty more than the dwarves who live here, so a wave of newcomers
    # finds its lodging ready.
    room_for = min(room_for, bedrooms_coming(skills))
    ahead = max(SPARE_BEDROOMS, citizens // 10)
    before = 'homes2'
    for name in ('homes3', 'homes4', 'homes5', 'homes6', 'homes7', 'homes8'):
        street = {20: 'prospect_a', 26: 'prospect_b', 32: 'prospect_c'}[TERRACES[name][0]]
        need[name] = stone and done('cross') and (done(street) or memory.get('quarter_mode')) and settled(before) and \
            (started(name) or room_for < citizens + ahead)
        before = name
    # Then new levels below: a stair and a hall, and bedrooms off it, eighteen and twenty at a time.
    for n in LEVELS:
        hall, first, second = 'lower%d' % n, 'lower%da' % n, 'lower%db' % n
        short = room_for < citizens + ahead
        # 0.100.416: never while bedrooms asked for above are still to be dug: three empty levels were opened at once.
        if status_of(hall) is None and any(need.get(h) and not settled(h) for h in ['homes%d' % i for i in range(3, 9)] +
                                           ['lower%d%s' % (i, x) for i in LEVELS if i < n for x in ('', 'a', 'b')]):
            short = False
        # 0.100.387: never before the levels above it: Hallcages began its fourth level first, for no home was asked for yet.
        need[hall] = stone and (settled(before) or not need.get(before)) and (status_of(hall) is not None or (short and done('cross')))
        need[first] = stone and done(hall) and (started(first) or short)
        need[second] = stone and done(hall) and settled(first) and (started(second) or short)
        before = second
    if memory.get('quarter_mode'):      # 0.100.441: and then thirteen at a time, wherever the main fortress has bedrooms left on its floors
        from fortress_quarter import MORE_HOMES
        begun = [n for n in order_of_homes(need) if need[n] and not settled(n)]
        for name in MORE_HOMES:
            if status_of(name) is None and (begun or not (stone and done('homes3')) or room_for >= citizens + ahead or
                                            name in (memory.get('unplaced') or [])):
                break
            need[name] = True
            if not settled(name):
                break
    # The dead need more than the first eight tombs once the fort is large.
    need['catacomb'] = stone and done('lower1') and done('tombs') and citizens >= 40
    if lost('tombs') and stand_in_ready:   # 0.100.132: the stand-in for lost tombs is not undone by the line above.
        need['catacomb'] = True
    # The workshop array, once the fort is as large as the overseer's optimism asks.
    from fortress_city import array_threshold
    traits = (skills.get('city') or {}).get('traits') or {}
    at = array_threshold(traits)[0]
    before = 'mine3'
    for name in ARRAY:
        need[name] = stone and (settled(before) or settled('o_' + before)) and (status_of(name) is not None or citizens >= at)  # Or its overflow room (0.100.135).
        before = name
    # The mine goes a level deeper once the level above is dug, no faster than one a month.
    began = memory.get('mine_at') or {}
    now = (snapshot['year'] * 403200 + snapshot['tick']) if 'year' in snapshot and 'tick' in snapshot else None
    before = None
    for name in MINES:
        if before is None:
            need[name] = stone and done('hall3') and done('smithy')
        else:
            from fortress_city import exploring
            surface = ((core.get('plan') or {}).get('start') or {}).get('z')
            quarry_z = mine_z((skills.get('quarry') or {}).get('plan') or {})
            from fortress_variety import mine_pace  # A delver's fort digs faster, a builder's slower.
            pace = EXPLORE_PACE if surface and quarry_z and exploring(records, surface, quarry_z) else mine_pace(skills, MINE_PACE)
            if memory.get('mine_hurry'):  # A way round (0.100.121): a level a week.
                pace = min(pace, EXPLORE_PACE)
            paced = now is None or now - began.get(before, now) >= pace
            need[name] = stone and started(before) and (status_of(name) is not None or paced)
        met_at = breached_level(records)   # 0.100.133: nothing below a breach on this stair (the deep rules go round it).
        if memory.get('pumped_dry'):       # 0.100.145: a screw pump emptied the stair's foot; the mine goes on below.
            met_at = None
        if met_at and MINES.index(name) + 1 > met_at:
            need[name] = False
        mine_top = mine_z((skills.get('quarry') or {}).get('plan') or {})
        if mine_top and mine_top - (MINES.index(name) + 1) < 2:   # 0.100.387: the map's own floor (Hallcages: 47 levels below the grass)
            need[name] = False
        before = name
    # More farm plots under the shallow fort while the plots are too few for the dwarves.
    from fortress_food import farms_short
    status = lambda name: (records.get(name) or {}).get('status')
    growing = sum(21 for name in FARMS if status(name) in ('digging', 'furnishing'))
    before = None
    for name in FARMS:
        need[name] = core.get('status') == 'ready' and (before is None or settled(before)) and \
            (status(name) in ('digging', 'furnishing', 'done') or farms_short(skills, citizens, growing))
        before = name
    # Officers' offices: one as soon as an officer has no office (0.100.85); a room begun goes on.
    held = memory.get('officer_offices') or {}
    for name in OFFICES:
        need[name] = core.get('status') == 'ready' and (status_of(name) is not None or held.get(name) is not None)
    given_up = memory.get('given_up') or []
    if 'offices' in given_up:
        need.update({name: False for name in OFFICES})
    if 'dorm' in given_up:
        need.update(dorm2=False, dorm3=False)
    # 0.100.416: an office in the main fortress for every officer: two in the first room pair, then one each. The shallow ones
    # are given up when all sit below (fortress_retire).
    from fortress_quarter import MORE_OFFICES
    need.update({name: False for name in MORE_OFFICES})
    officers = len({o.get('id') for o in snapshot.get('officers') or [] if o.get('id') is not None}) or len({v for v in held.values() if v is not None})
    if memory.get('quarter_mode') and officers:
        need['offices'] = need.get('offices') or (stone and done('cross'))
        before = 'offices'
        for k, name in enumerate(MORE_OFFICES, 3):
            need[name] = stone and done('cross') and settled(before) and (status_of(name) is not None or officers >= k)
            before = name
    need['kitchen0'] = core.get('status') == 'ready' and (started('dining') or citizens >= 10)  # After beds and food.
    order = list(ORDER) + [n for n in need if n.startswith('homes') and n not in ORDER]
    if breached_level(records):
        need['mine_seal'] = True
        order.append('mine_seal')
        # Deeper past the cavern (0.74.0): a second shaft beside it, a level at a time.
        from fortress_deep import current, is_shaft, rooms_of, wet_way
        quarry_plan = (skills.get('quarry') or {}).get('plan') or {}
        wet = wet_way(records)
        if wet:
            stopped = [n for n, r in records.items() if is_shaft(n) and (r or {}).get('status') == 'digging']
            for n in stopped:
                records[n] = {'status': 'skipped', 'why': 'the way to it met the aquifer'}
            if stopped or not memory.get('deep_wet'):
                memory['deep_wet'] = wet
                controller.loop.event('deep_way_wet', tunnel=wet, stopped=stopped)
        if quarry_plan.get('start') and not wet:
            from fortress_variety import mine_pace
            deep_safe = survival(skills, snapshot, beds=False)
            before = None
            from fortress_delve import allows
            for name in rooms_of(current(skills, quarry_plan, breached_level(records))):
                if not allows(skills, name) and status_of(name) is None:  # Deeper only in a delving campaign (0.99.0).
                    break
                if before is None:
                    need[name] = stone and (status_of(name) is not None or deep_safe)
                else:
                    paced = now is None or now - began.get(before, now) >= mine_pace(skills, MINE_PACE)
                    need[name] = stone and started(before) and (status_of(name) is not None or paced)
                order.append(name)
                before = name
            # The search grids below the first cavern (0.100.240): two at a time, shallowest first.
            from fortress_deep import grids, GRID_AT_ONCE
            search = list(grids(skills, records))
            active = sum(1 for g in search if status_of(g) == 'digging')
            for name in search:
                begun = status_of(name) is not None
                need[name] = stone and (begun or (active < GRID_AT_ONCE and deep_safe))
                if need[name] and not begun:
                    active += 1
                order.append(name)
        # The passage to the cavern's ground floor (0.99.0), once a shaft reaches its level.
        from fortress_delve import way
        passage = way(skills, records)
        if passage:
            need['cavern_way'] = stone and (status_of('cavern_way') is not None or survival(skills, snapshot, beds=False))
            order.append('cavern_way')
    # The civic floor (0.70.0): the jail and the refuse dump, in the institutions
    # council's order, before the rest of the city: they cost little and are overdue.
    from fortress_civic import layout as civic_layout, wanted_order as civic_order
    civic = civic_layout(skills)
    if civic:
        civic_safe = survival(skills, snapshot, beds=False)
        for name in civic_order(skills):
            if name not in civic:
                continue
            dep = None if name == 'civic_streets' else (
                'guild_streets' if name in ['civic_guild%d' % n for n in range(3, 7)] + ['civic_dump2'] else 'civic_streets')
            need[name] = stone and (dep is None or settled(dep)) and (status_of(name) is not None or civic_safe)
            order.append(name)
    # The drill hall (0.99.0): a hall of 135 tiles above the guild floor, for every squad.
    from fortress_drill import layout as drill_layout
    if drill_layout(skills):
        need['drill_hall'] = stone and bool((skills.get('defence') or {}).get('squad')) and (
            status_of('drill_hall') is not None or survival(skills, snapshot, beds=False))
        order.append('drill_hall')
    # The jail on a floor of its own (0.100.2).
    from fortress_justice import layout as jail_layout
    for jail_name in jail_layout(skills):
        need[jail_name] = stone and (status_of(jail_name) is not None or survival(skills, snapshot, beds=False))
        order.append(jail_name)
    # The burial floor (0.77.0): one level for the dead alone, shaped by the fort's character.
    from fortress_burial import layout as burial_layout
    burial_plan = burial_layout(skills)
    if 'burial_streets' in burial_plan:  # 0.100.97: the necropolis's street first, the hall behind its door.
        need['burial_streets'] = stone and (status_of('burial_streets') is not None or survival(skills, snapshot, beds=False))
        order.append('burial_streets')
    if burial_plan:
        need['burial_hall'] = stone and (status_of('burial_hall') is not None or survival(skills, snapshot, beds=False))
        order.append('burial_hall')
        # The catacomb, once the hall is done (0.100.24): more graves for the unburied.
        need['burial_catacomb'] = stone and status_of('burial_hall') == 'done' and (
            status_of('burial_catacomb') is not None or survival(skills, snapshot, beds=False))
        order.append('burial_catacomb')
        # Crypt halls (0.100.80), one at a time once the catacomb is done: the siege dead of 269.
        from fortress_burial import CRYPT_HALLS
        for k in range(1, CRYPT_HALLS + 1):
            before = 'burial_catacomb' if k == 1 else 'burial_crypt%d' % (k - 1)
            need['burial_crypt%d' % k] = stone and status_of(before) == 'done'
            order.append('burial_crypt%d' % k)
    # The grand city, once it has a site and a style: slowly, one room at a time,
    # a floor's streets before its wings, and only while the fort is safe.
    city = city_rooms(skills)
    if city:
        # 0.72.0: the city is built as a big fort builds, several rooms at once.
        # A wing waits only for its own floor's streets (a floor's streets for the
        # floor above, which carries the stair), not for every room before it.
        # Storage comes early (the fort had no stockpile but food), homes too
        # while beds are short; only the rulers' rooms wait for a bed for everyone.
        beds_ok = survival(skills, snapshot)
        safe = survival(skills, snapshot, beds=False)
        from fortress_seasoncouncil import choice
        names = city_order(list(city), beds_coming(skills) < citizens, choice(skills, 'wings'))
        dep = city_dependency(names, city)
        for name in names:
            gate = beds_ok if name.startswith('city_rulers') else safe
            need[name] = stone and (dep.get(name) is None or settled(dep[name])) and (status_of(name) is not None or gate)
            if name == 'city_soap':  # Behind the fourth workshop wing, once that wing is done (0.100.51).
                need[name] = need[name] and (status_of(name) is not None or status_of('city_shops4') == 'done')
            if name == 'city_coop':  # Only while birds are kept and nest boxes wait to be placed (0.100.318).
                need[name] = need[name] and (status_of(name) is not None or coop_wanted(skills))
            if name == 'city_apiary':  # Only while stone hives wait to be placed (0.100.363).
                need[name] = need[name] and (status_of(name) is not None or apiary_wanted(skills))
            if name == 'city_goods':  # Only when finished goods have nowhere to go (0.100.35).
                need[name] = need[name] and (status_of(name) is not None or (
                    status_of('city_store2') == 'done' and goods_homeless(skills)))
        order += names
    # Great works (0.69.0) and the civic floor (0.70.0): each wing waits only for its floor's streets.
    from fortress_greatworks import layout as great_layout
    great = great_layout(skills, (skills.get('greatworks') or {}).get('chosen') or [])
    if great:
        great_safe = survival(skills, snapshot, beds=False)
        for name in great:
            dep = None if name == 'great_streets' else 'great_streets'
            need[name] = stone and (dep is None or settled(dep)) and (status_of(name) is not None or great_safe)
        order += list(great)
    # 0.100.412: halls promised to guilds and faiths, in the main fortress where the ground has no place for a city.
    from fortress_quarter import GRANTED
    for name, _ in zip(GRANTED, (skills.get('petitions') or {}).get('promised') or []):
        need[name] = stone and done('deep_hall')
        order.append(name)
    if memory.get('quarter_mode'):   # 0.100.422: barracks and animal training get rooms of their own, never a hall in use
        from fortress_zones import rooms_wanted
        for name, wants in rooms_wanted(skills).items():
            need[name] = stone and done('deep_hall') and (wants or status_of(name) is not None)
            order.append(name)
    from fortress_quarter import TEMPLES, next_temple
    name = next_temple(records, (skills.get('petitions') or {}).get('open_temples'))
    if name:   # A temple just finished is counted first: the temples are looked at once a day (fortress_petitions).
        before = TEMPLES[TEMPLES.index(name) - 1] if TEMPLES.index(name) else 'temple'
        finished = ((memory.get('progress') or {}).get(before) or {}).get('at')
        if status_of(name) is None and finished is not None and finished >= ((skills.get('petitions') or {}).get('checked_at') or 0):
            name = None
    if name:
        need[name] = stone
        order.append(name)
    stores = memory.get('store_rooms') or {}   # 0.100.425: a storeroom for goods with nowhere to go; the food's comes first
    for name in sorted(stores, key=lambda n: int(n[5:])):
        need[name] = stone and done('deep_hall')
        if stores[name] == 'food' and 'deep_hall' in order:
            order.insert(order.index('deep_hall') + 1, name)
        else:
            order.append(name)
    for name, v in sorted((memory.get('quarter_nobles') or {}).items(), key=lambda kv: int(kv[0][5:])):
        need[name] = stone and done('deep_hall') and (v.get('unit') is not None or status_of(name) is not None)
        order.append(name)
    for name in sorted(memory.get('extra_shops') or {}):   # 0.100.417: asked for by a workshop kind that is always full
        need[name] = stone and done('deep_hall')
        order.append(name)
    # 0.100.419: what is begun is finished, though the fort would not ask for it again: ten bedrooms half marked stood 'digging',
    # wanted by nobody, and while they did the fort never counted as having nothing to dig, with 33 of 52 dwarves idle.
    for name in TEMPLES:
        need.setdefault(name, status_of(name) is not None)
        if name not in order:
            order.append(name)
    for name in order:
        if status_of(name) in ('digging', 'furnishing') and name not in OFFICES and name not in MINES and not name.startswith('dorm'):
            need[name] = True
    for name in memory.get('asked_rooms') or []:   # 0.100.407: rows, homes and catacomb are reckoned after the first asking.
        if name in need and stone and done('deep_hall'):
            need[name] = True
    return [name for name in order if need[name]]


def first_seal(memory, records, quarry_plan):
    """The mine's very first level met the cavern (0.100.397: Hallcages' lies ten levels under its grass, straight below the
    main fortress, and its stair stood open to it with no hatch at all, for a seal was only planned from the second level on).
    The hatch lies on the stair of the lowest hall dug so far, where a builder can stand; not locked, for the halls below it
    are still to be dug through it. The defence pass locks it when a great beast comes. A new one follows each new hall."""
    top = memory.get('quarter_top')
    if top is None:
        return None
    dug = [g['level'] for n, g in ((memory.get('quarter') or {}).get('given') or {}).items()
           if not g.get('rooms') and (records.get(n) or {}).get('status') in ('furnishing', 'done')]
    return top - max(dug) if dug else None


def known_cavern_seal(controller, bypass, hatch_z):
    """The level straight over the cavern the fort has found, when the mine's own reckoning would put the seal higher up on the
    same stair (0.100.375). Brassvessels' wide city halls passed for a cavern at z131, so the seal was planned at z135: built
    and locked it would have shut the grand city out with the beasts. The hatch at z124 already stood. It is left unlocked;
    the defence pass locks it when a great beast comes (0.100.198)."""
    if not bypass:
        return None
    from fortress_works3d import cavern_top
    try:
        top = cavern_top(controller.loop.directory, hatch_z)
    except Exception:
        return None
    return top + 1 if top is not None and top + 1 < hatch_z else None


def breached_level(records):
    """The first mine level that met a cavern (or magma, or hot rock), or None."""
    for level, name in enumerate(MINES, 1):
        if (records.get(name) or {}).get('status') == 'breached':
            return level
    return None


GOODS_LOOSE = 60    # Trinkets lying outside any stockpile...
GOODS_ROOM = 10     # ...while the finished-goods stockpiles have fewer free tiles than this.


def apiary_wanted(skills):
    """An apiary (0.100.363): a hive in store."""
    return (((skills.get('stocks') or {}).get('free') or {}).get('hive') or 0) >= 1


def coop_wanted(skills):
    """A hen coop (0.100.318): two or more grown birds kept (the herd count) and a nest box in store."""
    kinds = (skills.get('herd') or {}).get('kinds') or {}
    birds = sum((v or {}).get('adults') or 0 for k, v in kinds.items() if str(k).startswith('BIRD_'))
    boxes = ((skills.get('stocks') or {}).get('free') or {}).get('nest_box') or 0
    return birds >= 2 and boxes >= 1


def goods_homeless(skills):
    """Finished goods with nowhere to go (0.100.35): many trinkets lying loose (in workshops,
    on floors) and the finished-goods stockpiles all but full, as the refuse pass last counted."""
    goods = (skills.get('refuse') or {}).get('goods') or {}
    return (goods.get('loose') or 0) >= GOODS_LOOSE and (goods.get('free') or 0) < GOODS_ROOM


def city_rooms(skills):
    """The grand city's rooms, in building order, once its site and style are known."""
    city = skills.get('city') or {}
    start = deep_start(skills)   # 0.100.156: round the stair the mine really goes down.
    if not (city.get('site') and city.get('style') and start):
        return {}
    from fortress_city import city_layout
    centre = {'x': start['x'], 'y': start['y']} if (skills.get('rooms') or {}).get('quarter_mode') else \
        {'x': start['x'] + 52, 'y': start['y']}  # 0.100.90: the quarter's stair is the mine's.
    from fortress_floorplans import version, city_v2
    if version(skills, 'city') == 2:  # 0.100.97: the city's floors on the approved plans.
        return city_v2(skills, city['site'], city['style'], centre)
    return city_layout(city['site'], city['style'], centre)


def special_floors(skills, below_z=None):
    """The deep floors' rooms (city, great works, civic, burial, drill, jail), each kept only when all its
    ground lies beneath `below_z`."""
    from fortress_greatworks import layout as great_layout
    from fortress_civic import layout as civic_layout
    from fortress_burial import layout as burial_layout
    from fortress_drill import layout as drill_layout
    from fortress_justice import layout as jail_layout
    out = {}
    for part in (city_rooms(skills), great_layout(skills, (skills.get('greatworks') or {}).get('chosen') or []),
                 civic_layout(skills), burial_layout(skills), drill_layout(skills), jail_layout(skills)):
        for name, rec in part.items():
            zs = [t['z'] for t in rec.get('tiles') or []] + [t['z'] for c in rec.get('cells') or [] for t in c.get('tiles') or []]
            if None in zs:   # 0.100.172: a floor with no level (its stack level does not fit) is not laid.
                continue
            if below_z is None or (zs and max(zs) < below_z):
                out[name] = rec
            elif name.startswith('jail_floor') and rec.get('zones'):
                # The jail has its own way down from open floor above; only its hall must miss the quarter's levels.
                from fortress_quarter import LEVELS
                if not below_z <= rec['zones'][0]['z'] <= below_z + LEVELS:
                    out[name] = rec
    return out


def survival(skills, snapshot, beds=True):
    """The city waits for survival: a working well, four meals and four drinks a
    dwarf in store, a bed for everyone (unless `beds` is False), and a squad
    ready to fight: ten soldiers (or the whole squad, if smaller) armed and in
    iron armour. Until 0.67.0 this asked for every soldier of every squad in
    all eight iron pieces, which forty soldiers never reached, and the city
    stopped after its first floor."""
    citizens = max(snapshot.get('citizens') or 0, 1)
    drink = (snapshot.get('supplies') or {}).get('DRINK', 0)
    food = (skills.get('food') or {}).get('food') or 0
    defence = skills.get('defence') or {}
    members = (defence.get('squad') or {}).get('members', 0)
    last = defence.get('last') or {}
    ready = last.get('ready', last.get('in_iron', 0)) or 0
    return ((skills.get('well') or {}).get('status') == 'working' and food >= 4 * citizens and drink >= 4 * citizens
            and (not beds or beds_built(skills) >= citizens) and members > 0 and ready >= min(members, 10))


CITY_KIND = (('city_streets', 0), ('city_store', 2), ('city_homes', 3), ('city_shops', 4), ('city_rulers', 5))


def city_order(names, beds_short, wings=None):
    """The city's rooms by what the fort needs first: every floor's streets (the
    stair), the public halls, storage, homes (before storage while beds are
    short), workshops, and the rulers' rooms last."""
    def rank(name):
        if name.startswith('city_streets'):
            return (0, int(name[len('city_streets'):] or 0))
        if name.startswith('city_homes'):
            return (1 if beds_short else (2 + list(wings).index('homes') if wings else 3), 0)
        if wings and name.startswith('city_store'):
            return (2 + list(wings).index('storage'), 0)
        if wings and name.startswith('city_shops'):
            return (2 + list(wings).index('workshops'), 0)
        for prefix, r in CITY_KIND:
            if name.startswith(prefix):
                return (r, 0)
        return (1, 0)  # The public halls.
    return sorted(names, key=lambda n: (rank(n), names.index(n)))


def city_dependency(names, city):
    """What each city room waits for: a floor's streets wait for the floor above's
    streets (the stair runs through them); a wing waits for its own floor's streets."""
    streets = sorted((n for n in names if n.startswith('city_streets')), key=lambda n: int(n[len('city_streets'):] or 0))
    dep, by_z, prev = {}, {}, None
    for s in streets:
        dep[s] = prev
        prev = s
        tiles = city[s].get('tiles') or []
        if tiles:
            by_z[tiles[0]['z']] = s
    for n in names:
        if n in dep:
            continue
        room = city[n]
        tiles = room.get('tiles') or [t for cell in room.get('cells') or [] for t in cell.get('tiles') or []]
        dep[n] = by_z.get(tiles[0]['z']) if tiles else None
    return dep


def crews(citizens):
    """How many rooms may be dug at once: one for a small fort, one more for every
    thirty dwarves, five at most (owner, 2026-12-07: enough dwarves to work on more
    than one thing at a time)."""
    return max(1, min(5, 1 + (citizens or 0) // 30))


def BEDS_FIRST(names):
    """The homes floor: its streets (and the stairs above it) and its bedrooms."""
    return [n for n in names if n.startswith('city_homes') or n in ('city_streets2', 'city_streets3', 'city_streets4')]


def city_beds_first(names, records):
    """The city's building order with the homes floor brought forward, after
    whatever is already begun. Each floor's streets carry the central stair, so
    the streets of the floors above the homes come with it."""
    begun = [n for n in names if (records.get(n) or {}).get('status') is not None]
    first = [n for n in BEDS_FIRST(names) if n not in begun]
    rest = [n for n in names if n not in begun and n not in first]
    return begun + first + rest


def one_seat(room):
    """No table with more than one chair (0.100.462; the owner, 2026-12-23), whatever layout the room came from. A chair by no table stays."""
    furniture = room.get('furniture') or []
    spot = lambda f: (f['x'], f['y'], f.get('z'))
    chairs = {spot(f) for f in furniture if f.get('type') == 'Chair'}
    tables = [spot(f) for f in furniture if f.get('type') == 'Table']
    beside = lambda t: [q for q in ((t[0] + 1, t[1], t[2]), (t[0] - 1, t[1], t[2]), (t[0], t[1] + 1, t[2]), (t[0], t[1] - 1, t[2])) if q in chairs]
    kept = set()
    for t in sorted(tables, key=lambda t: len(beside(t))):
        q = next((q for q in beside(t) if q not in kept), None)
        if q:
            kept.add(q)
    extra = {q for t in tables for q in beside(t)} - kept
    return dict(room, furniture=[f for f in furniture if f.get('type') != 'Chair' or spot(f) not in extra]) if extra else room


def dining_supplies(room):
    """A dining hall's own food and drink (0.100.174; owner 2026-12-16: "make sure that dining halls have zones within
    them for food and drink to be delivered to"): a prepared-meals pile and a drink pile inside the hall, on floor free
    of furniture, along a wall and never in front of a door, and two chests for the goblets ("a couple coffers for
    goblets"). The piles are optional: one the game refuses never holds the hall back."""
    zones = [z for z in room.get('zones') or [] if z.get('type') == 'DiningHall']
    if not zones or any((p or {}).get('dining') for p in room.get('stockpiles') or []):
        return room
    z0 = zones[0]
    zx, zy = (z0['x'], z0['x'] + z0.get('w', 1) - 1), (z0['y'], z0['y'] + z0.get('h', 1) - 1)
    floor = {(t['x'], t['y']) for t in room.get('tiles') or [] if not t.get('dig') and t.get('z') == z0['z']}
    inside = {(x, y) for x, y in floor if zx[0] <= x <= zx[1] and zy[0] <= y <= zy[1]}
    furniture = list(room.get('furniture') or [])
    used = {(f['x'], f['y']) for f in furniture if f.get('z', z0['z']) == z0['z']}
    doors = [(f['x'], f['y']) for f in furniture if f.get('type') in ('Door', 'Hatch')]
    near_door = {(x + dx, y + dy) for x, y in doors for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    edge = lambda x, y: any((x + dx, y + dy) not in floor for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    free = {t for t in inside if t not in used and t not in near_door}
    room = dict(room)
    # Two chests for goblets, if the hall has fewer.
    boxes = sum(1 for f in furniture if f.get('type') == 'Box')
    for x, y in sorted((t for t in free if edge(*t)), key=lambda t: (t[1], t[0])):
        if boxes >= 2:
            break
        furniture.append({'x': x, 'y': y, 'z': z0['z'], 'type': 'Box'})
        free.discard((x, y))
        boxes += 1
    room['furniture'] = furniture
    piles = list(room.get('stockpiles') or ([room['stockpile']] if room.get('stockpile') else []))
    for code in ('c{name="Dining meals"}:+preparedmeals', 'c{name="Dining drink"}:+booze'):
        best = None
        for w, h in ((3, 1), (1, 3), (2, 1), (1, 2), (1, 1)):
            for x, y in sorted(free, key=lambda t: (not edge(*t), t[1], t[0])):
                cells = {(x + i, y + j) for i in range(w) for j in range(h)}
                if cells <= free and any(edge(*c) for c in cells):
                    best = (x, y, w, h, cells)
                    break
            if best:
                break
        if not best:
            continue
        x, y, w, h, cells = best
        free -= cells
        free -= {(cx + dx, cy + dy) for cx, cy in cells for dx in (-1, 0, 1) for dy in (-1, 0, 1)}  # Room to pass.
        piles.append({'code': code, 'x': x, 'y': y, 'z': z0['z'], 'w': w, 'h': h, 'dining': True, 'optional': True,
                      'area': {'x': zx[0], 'y': zy[0], 'z': z0['z'], 'w': zx[1] - zx[0] + 1, 'h': zy[1] - zy[0] + 1}})
    room['stockpiles'] = piles
    room.pop('stockpile', None)
    return room


def label(name, plan=None):
    return LABELS.get(name) or ((plan or {}).get(name) or {}).get('label') or name.replace('_', ' ')


def rooms(steward, snapshot, specs, designate):
    from fortress_autonomy import lua_string
    import time
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'designate': designate, 'rooms': specs}
    text = json.dumps(payload)
    started = time.time()
    # 0.100.289: timed, to find what holds the game still (owner, 2026-12-20 10:53: stalls every couple of seconds):
    # the Lua side reports its own seconds (decode and work) beside the wall time and the payload's size.
    output = steward._run('lua', 'local __t0=os.clock();local p=require("json").decode(' + lua_string(text) + ');'
                          'rawset(_G,"claude_rooms_decode",os.clock()-__t0);\n' + SOURCE)
    if 'ROOMS_RESULT:' not in output:
        raise RuntimeError('No rooms receipt')
    result = json.JSONDecoder().raw_decode(output.split('ROOMS_RESULT:', 1)[1].lstrip())[0]
    result['timing'] = {'wall': round(time.time() - started, 2), 'payload_kb': len(text) // 1024,
                        'decode': result.get('decode_secs'), 'lua': result.get('lua_secs')}
    if not isinstance(result.get('rooms'), dict):
        result['rooms'] = {}
    return result


def office_layout(plan, holders):
    """0.100.85 (owner 2026-12-12: "lets make sure there are offices created immediately for all officers
    as they are appointed"): offices beyond the wing's far side, on the core's level. Row 9 is the wall
    of the rooms behind corridor B, so a passage runs from corridor B through the barracks' middle (a
    door in that wall) to corridor C (row 10). Off corridor C, behind a wall with a door each, four
    offices of three by three (rows 12-14); the passage goes on between them to corridor D (row 16),
    and off it five more (rows 18-20). Each office: a door, a table and a chair, an office zone given
    to its officer (rooms.lua sets the owner). `holders`: {office name: unit id}."""
    s, (fx, fy) = plan['start'], plan['dir']
    sx, sy = fy, fx
    z = s['z'] - 1

    def at(row, col):
        return {'x': s['x'] + fx * row + sx * col, 'y': s['y'] + fy * row + sy * col, 'z': z}

    def tiles(r1, r2, c1, c2):
        return [at(r, c) for r in range(min(r1, r2), max(r1, r2) + 1) for c in range(min(c1, c2), max(c1, c2) + 1)]

    def rect(r1, r2, c1, c2):
        a, b = at(r1, c1), at(r2, c2)
        return {'x': min(a['x'], b['x']), 'y': min(a['y'], b['y']), 'z': z,
                'w': abs(a['x'] - b['x']) + 1, 'h': abs(a['y'] - b['y']) + 1}

    way_c = tiles(-1, -1, -9, 9) + tiles(-4, -2, 0, 0) + tiles(-5, -5, -9, 9) + tiles(-9, -6, 0, 0) + tiles(-10, -10, -9, 9)
    way_d = way_c + tiles(-15, -11, 0, 0) + tiles(-16, -16, -9, 9)
    slots = [(way_c, -11, (-14, -12), c) for c in (-8, -4, 4, 8)] + [(way_d, -17, (-20, -18), c) for c in (-8, -4, 0, 4, 8)]
    rooms = {}
    for name, (way, door_row, rows, col) in zip(OFFICES, slots):
        door = at(door_row, col)
        zone = dict(rect(rows[0], rows[1], col - 1, col + 1), code='o', type='Office')
        if holders.get(name) is not None:
            zone['owner'] = holders[name]
        rooms[name] = {'name': name, 'urgent': True,
                       'tiles': way + [door] + tiles(rows[0], rows[1], col - 1, col + 1),
                       'zones': [zone],
                       'furniture': [dict(at(-9, 0), type='Door'), dict(door, type='Door'),
                                     dict(at(rows[1], col), type='Table'), dict(at(rows[1] - 1, col), type='Chair')]}
    # The first kitchen (0.100.85; owner: "make sure that a kitchen is built on the main current fortress
    # level, and cooks start making meals there"): the workshop hall has no room for one, so a room of
    # three by five off corridor C, past the last office, behind a wall with a door, holds it.
    kitchen_way = way_c + tiles(-10, -10, 10, 13)
    room = tiles(-14, -12, 11, 15)
    corner = rect(-14, -12, 12, 14)
    rooms['kitchen0'] = {'name': 'kitchen0', 'tiles': kitchen_way + [at(-11, 13)] + room,
                         'furniture': [dict(at(-9, 0), type='Door'), dict(at(-11, 13), type='Door'),
                                       {'x': corner['x'], 'y': corner['y'], 'z': z, 'type': 'Workshop', 'subtype': 'Kitchen'}]}
    return rooms


WING_NAMES = ('dorm2', 'pantry', 'dining', 'barracks', 'tombs', 'dorm3') + FARMS


def wing_version(memory):
    """0.100.90: a fort that has dug none of the shallow wing gets the wing laid out by the owner's rules
    (version 2); a fort that has keeps the wing it has (version 1), so its rooms are never dug again."""
    if memory.get('wing') is None:
        records = memory.get('rooms') or {}
        begun = any((records.get(n) or {}).get('status') in ('digging', 'furnishing', 'done', 'flooded') for n in WING_NAMES)
        memory['wing'] = 1 if begun else 2
    return memory['wing']


def wing_frame(plan):
    s, (fx, fy) = plan['start'], plan['dir']
    sx, sy = fy, fx
    z = s['z'] - 1

    def at(row, col):
        return {'x': s['x'] + fx * row + sx * col, 'y': s['y'] + fy * row + sy * col, 'z': z}

    def rect(r1, r2, c1, c2):
        a, b = at(r1, c1), at(r2, c2)
        return {'x': min(a['x'], b['x']), 'y': min(a['y'], b['y']), 'z': z,
                'w': abs(a['x'] - b['x']) + 1, 'h': abs(a['y'] - b['y']) + 1}

    def tiles(r1, r2, c1, c2):
        return [at(r, c) for r in range(min(r1, r2), max(r1, r2) + 1) for c in range(min(c1, c2), max(c1, c2) + 1)]
    return at, rect, tiles


def layout_v2(plan):
    """The shallow wing by the owner's rules (rules 1-4): corridors three wide behind the core's stair
    (A, rows 1-3 back; B, rows 9-11), joined by cross corridors at both ends (columns 11-13 either side);
    every room three deep behind a wall with its own door, a tile of rock between neighbours."""
    at, rect, tiles = wing_frame(plan)
    s = plan['start']
    corridor_a, corridor_b = tiles(-3, -1, -29, 29), tiles(-11, -9, -29, 29)
    cross = tiles(-16, -4, 11, 13) + tiles(-16, -4, -13, -11)
    way_a, way_b = corridor_a, corridor_a + cross + corridor_b

    def walled(way, door_row, rows, c1, c2):
        door = at(door_row, (c1 + c2) // 2)
        return way + [door] + tiles(rows[0], rows[1], c1, c2), door

    def beds(rows, c1, c2):
        return [dict(at(r, c), type='Bed') for r in rows for c in range(c1, c2 + 1)]
    rooms = {'gate': {'tiles': [], 'furniture': [dict(s, type='Hatch')],
                      'burrow': dict(rect(-31, 9, -29, 29), name='Inside')}}
    t, d = walled(way_a, -4, (-7, -5), 3, 9)
    rooms['dorm2'] = {'tiles': t, 'zones': [dict(rect(-7, -5, 3, 9), code='D', type='Dormitory')],
                      'furniture': [dict(d, type='Door')] + beds((-7, -5), 3, 9)}
    t, d = walled(way_a, -4, (-7, -5), -1, 1)
    rooms['pantry'] = {'tiles': t, 'stockpile': dict(rect(-7, -5, -1, 1), code='f'), 'furniture': [dict(d, type='Door')]}
    t, d = walled(way_a, -4, (-7, -5), -9, -3)
    rooms['dining'] = {'tiles': t, 'zones': [dict(rect(-7, -5, -9, -3), code='h', type='DiningHall')],
                       'furniture': [dict(d, type='Door')] + [dict(at(-6, c), type='Table') for c in (-8, -6, -4)] +
                                    [dict(at(-7, c), type='Chair') for c in (-8, -6, -4)], 'respace': True}
    t, d = walled(way_b, -12, (-15, -13), -1, 1)
    rooms['barracks'] = {'tiles': t, 'zones': [dict(rect(-15, -13, -1, 1), code='B', type='Barracks')],
                         'furniture': [dict(d, type='Door')]}
    t, d = walled(way_b, -12, (-15, -13), -9, -3)
    rooms['tombs'] = {'tiles': t, 'zones': [dict(rect(r, r, c, c), code='T', type='Tomb') for r in (-15, -13) for c in (-9, -7, -5, -3)],
                      'furniture': [dict(d, type='Door')] + [dict(at(r, c), type='Coffin') for r in (-15, -13) for c in (-9, -7, -5, -3)]}
    t, d = walled(way_b, -12, (-15, -13), 3, 9)
    rooms['dorm3'] = {'tiles': t, 'zones': [dict(rect(-15, -13, 3, 9), code='D', type='Dormitory')],
                      'furniture': [dict(d, type='Door')] + beds((-15, -13), 3, 9)}
    for name, way, door_row, rows, cols in (('farm2', way_a, -4, (-7, -5), (15, 21)), ('farm3', way_b, -12, (-15, -13), (15, 21)),
                                            ('farm4', way_a, -4, (-7, -5), (-21, -15)), ('farm5', way_b, -12, (-15, -13), (-21, -15)),
                                            ('farm6', way_a, -4, (-7, -5), (23, 29)), ('farm7', way_b, -12, (-15, -13), (23, 29)),
                                            ('farm8', way_a, -4, (-7, -5), (-29, -23)), ('farm9', way_b, -12, (-15, -13), (-29, -23))):
        t, d = walled(way, door_row, rows, cols[0], cols[1])
        rooms[name] = {'tiles': t, 'furniture': [dict(d, type='Door'), dict(rect(rows[0], rows[1], cols[0], cols[1]), type='FarmPlot')]}
    for name, room in rooms.items():
        room['name'] = name
    return rooms


def office_layout_v2(plan, holders):
    """Version 2's offices: corridor C (rows 17-19 back) off the cross corridors, five offices behind a
    wall with a door each (rows 21-23) and the kitchen room beside them; corridor D (rows 25-27) and
    four more offices behind it (rows 29-31)."""
    at, rect, tiles = wing_frame(plan)
    corridor_a, corridor_b = tiles(-3, -1, -29, 29), tiles(-11, -9, -29, 29)
    cross = tiles(-16, -4, 11, 13) + tiles(-16, -4, -13, -11)
    way_c = corridor_a + cross + corridor_b + tiles(-19, -17, -13, 19)
    way_d = way_c + tiles(-24, -20, 11, 13) + tiles(-27, -25, -13, 13)
    slots = [(way_c, -20, (-23, -21), c) for c in (-8, -4, 0, 4, 8)] + [(way_d, -28, (-31, -29), c) for c in (-8, -4, 0, 4)]
    rooms = {}
    for name, (way, door_row, rows, col) in zip(OFFICES, slots):
        door = at(door_row, col)
        zone = dict(rect(rows[0], rows[1], col - 1, col + 1), code='o', type='Office')
        if holders.get(name) is not None:
            zone['owner'] = holders[name]
        rooms[name] = {'name': name, 'urgent': True, 'tiles': way + [door] + tiles(rows[0], rows[1], col - 1, col + 1),
                       'zones': [zone], 'furniture': [dict(door, type='Door'), dict(at(rows[1], col), type='Table'),
                                                      dict(at(rows[1] - 1, col), type='Chair')]}
    door = at(-20, 17)
    corner = rect(-23, -21, 16, 18)
    rooms['kitchen0'] = {'name': 'kitchen0', 'tiles': way_c + [door] + tiles(-23, -21, 15, 19),
                         'furniture': [dict(door, type='Door'),
                                       {'x': corner['x'], 'y': corner['y'], 'z': corner['z'], 'type': 'Workshop', 'subtype': 'Kitchen'}]}
    return rooms


def assign_suites(memory, snapshot):
    """0.100.230 (owner 2026-12-18: the nobles screen showed the mayor without an office, a dining room or the chests,
    cabinet, weapon rack and armour stand the post asks for, and the bookkeeper without an office; their offices had
    been laid in the old quarter, now flooded): each officer whose post asks for rooms is given one of the rulers' fine
    rooms as a suite (bedroom, office and dining room over the same room, all theirs), the most demanding post first.
    A unit holding several posts takes the largest of each demand. Kept once given; freed when the post is lost.
    Returns {suite: {'unit': id, 'code': post, demands...}}."""
    if 'officers' not in snapshot:
        return memory.get('noble_suites') or {}
    need = {}
    for o in snapshot.get('officers') or []:
        uid = o.get('id')
        if uid is None or not any((o.get(k) or 0) > 0 for k in ('office', 'bedroom', 'dining')):
            continue
        cur = need.setdefault(uid, {'unit': uid, 'code': o.get('code')})
        for k in ('office', 'bedroom', 'dining', 'boxes', 'cabinets', 'racks', 'stands'):
            if (o.get(k) or 0) > (cur.get(k) or 0):
                cur[k] = o.get(k) or 0
                if k in ('office', 'bedroom', 'dining'):
                    cur['code'] = o.get('code') if (o.get(k) or 0) >= max(cur.get('office', 0), cur.get('dining', 0)) else cur['code']
    suites = memory.setdefault('noble_suites', {})
    for name in list(suites):
        if suites[name]['unit'] not in need:
            suites.pop(name)          # the post was lost: the suite is free again
        else:
            suites[name].update(need[suites[name]['unit']])
    # 0.100.244: a noble whose post asks for a tomb (a baroness: tomb 500) is given one of the rulers' rooms as a tomb of
    # her own, from the far end of the list (the fort's one-tile tomb cells are worth far less). Kept once given.
    tomb_need = {}
    for o in snapshot.get('officers') or []:
        if o.get('id') is not None and (o.get('tomb') or 0) > 0:
            cur = tomb_need.setdefault(o['id'], {'unit': o['id'], 'code': o.get('code'), 'tomb': 0})
            if (o.get('tomb') or 0) > cur['tomb']:
                cur.update(tomb=o['tomb'], code=o.get('code'))
    tombs = memory.setdefault('noble_tombs', {})
    for name in list(tombs):
        if tombs[name]['unit'] not in tomb_need:
            tombs.pop(name)
    entombed = {v['unit'] for v in tombs.values()}
    for v in sorted(tomb_need.values(), key=lambda v: -v['tomb']):
        if v['unit'] in entombed:
            continue
        free = next((n for n in reversed(SUITES) if n not in suites and n not in tombs), None)
        if free is None:
            break
        tombs[free] = dict(v)
        entombed.add(v['unit'])
    given = {v['unit'] for v in suites.values()}
    order = sorted(need.values(), key=lambda v: -(v.get('office', 0) + v.get('dining', 0) + v.get('bedroom', 0)))
    for v in order:
        if v['unit'] in given:
            continue
        free = next((n for n in SUITES if n not in suites and n not in tombs), None)
        if free is None:
            break
        suites[free] = dict(v)
        given.add(v['unit'])
    return suites


def assign_quarter_nobles(skills, snapshot):
    """0.100.436: a dining room of one's own for every post that asks for one, and a tomb. The rulers' manors stand in the grand
    city; under Hallcages lies a cavern, no city will come, and its first baron, mayor, captain and sheriff had suites given to
    them in rooms nobody could ever dig. Their offices and bedrooms they have in the main fortress already."""
    from fortress_petitions import cityless
    from fortress_quarter import NOBLE
    memory = skills.get('rooms') or {}
    if 'officers' not in snapshot or not cityless(skills):
        return memory.get('quarter_nobles') or {}
    need = {}
    for o in snapshot.get('officers') or []:
        for kind in ('dining', 'tomb'):
            if o.get('id') is not None and (o.get(kind) or 0) > 0:
                cur = need.setdefault((o['id'], kind), {'unit': o['id'], 'kind': kind, 'code': o.get('code'), 'asks': 0})
                cur['asks'] = max(cur['asks'], o[kind])
                for k in ('boxes', 'cabinets', 'racks', 'stands'):
                    cur[k] = max(cur.get(k) or 0, o.get(k) or 0)
    held = memory.setdefault('quarter_nobles', {})
    for v in held.values():
        key = (v.get('unit'), v.get('kind'))
        if key in need:
            v.update(need.pop(key))
        elif v.get('kind') != 'tomb':      # the post was lost: the room waits for the next who holds one
            v['unit'] = None
    for v in sorted(need.values(), key=lambda v: (-v['asks'], v['kind'], v['unit'])):
        empty = next((n for n, h in held.items() if h.get('unit') is None and h.get('kind') == v['kind']), None)
        name = empty or next((n for n in NOBLE if n not in held), None)
        if name:
            held[name] = v
    return held


SUITES = tuple('city_rulers%d:%d' % (i, n) for i in range(1, 5) for n in (0, 1))   # the rulers' eight fine rooms


def assign_offices(memory, snapshot):
    """Give every officer without an office one of the office slots, as soon as they hold the post.
    An officer who already owns an office (the manager's in the core) needs none. A slot whose
    holder no longer holds a post (or has died) is freed for the next officer."""
    officers = []
    for o in snapshot.get('officers') or []:
        if o.get('id') is not None and o['id'] not in officers:
            officers.append(o['id'])
    if not officers and 'officers' not in snapshot:
        return memory.get('officer_offices') or {}
    held = memory.setdefault('officer_offices', {})
    if 'offices' in (memory.get('given_up') or []):
        held.clear()
        return held
    for name in list(held):
        if held[name] not in officers:
            held[name] = None
    mine = {v for v in held.values() if v is not None}
    elsewhere = {o['unit_id'] for o in snapshot.get('owned_offices') or []} - mine
    for unit in officers:
        if unit in mine or unit in elsewhere:
            continue
        free = next((n for n in OFFICES if held.get(n) is None), None)
        if free is None:
            break
        held[free] = unit
        mine.add(unit)
    return held


def leader_chooser(controller, snapshot):
    """Rule 6: a new level's plan after the leader of the day, asked of the game once per pass."""
    asked = {}

    def choose_plan(k):
        from fortress_levelplan import choose
        if 'leader' not in asked:
            try:
                from fortress_city import leader
                asked['leader'] = leader(controller.steward, snapshot) or {}
            except Exception as exc:
                controller.loop.event('quarter_leader_unread', error=str(exc)[:200])
                asked['leader'] = {}
        who = asked['leader']
        key, why = choose(who.get('traits') or {}, who.get('values') or {}, k)
        return key, why, who.get('name')
    return choose_plan


def take_back_marks(controller, snapshot, tiles):
    """Dig marks on these tiles taken back, and their waiting dig jobs cancelled (0.100.162). Returns how many, or None."""
    if not tiles:
        return 0
    from fortress_autonomy import lua_string
    code = ('local T=require("json").decode(' + lua_string(json.dumps([[t['x'], t['y'], t['z']] for t in tiles])) + ')\n'
            'local utils=require("utils") local key,n={},0\n'
            'for _,t in ipairs(T) do key[t[1]..","..t[2]..","..t[3]]=true\n'
            ' local f=dfhack.maps.getTileFlags(t[1],t[2],t[3])\n'
            ' if f and f.dig~=df.tile_dig_designation.No then f.dig=df.tile_dig_designation.No;n=n+1 end end\n'
            'for _,j in utils.listpairs(df.global.world.jobs.list) do local tn=df.job_type[j.job_type]\n'
            ' if (tn:find("Dig") or tn:find("Carve")) and key[j.pos.x..","..j.pos.y..","..j.pos.z] and not dfhack.job.getWorker(j) then\n'
            '  if dfhack.job.removeJob(j) then n=n+1 end end end\n'
            'print("UNMARK:"..n)')
    try:
        out = controller.steward._run('lua', code)
        return int(out.split('UNMARK:', 1)[1].split()[0])
    except Exception as exc:
        controller.loop.event('unmark_failed', error=str(exc)[:200])
        return None


def deep_start(skills):
    """The stair the deep floors hang from (0.100.156): the quarry's start, moved to the mine's bypass stair when one is in
    use. Brassvessels' grand city was laid around the quarry's first stair (95,86), whose column drowned at the aquifer,
    beside the lake; its levels had been judged sound along the stair the mine really went down (119,35), so the city's
    streets, temple, hall and library stood 'flooded' with 96-147 wet tiles each."""
    start = ((skills.get('quarry') or {}).get('plan') or {}).get('start')
    rooms = skills.get('rooms') or {}
    bp = rooms.get('mine_bypass')
    if start and bp and rooms.get('quarter_mode'):
        return dict(start, x=bp['x'], y=bp['y'])
    return start


def mine_x(skills, start):
    """The mine stair's x (0.100.90): on the quarter's stair in a fort laid out on the approved plans,
    52 tiles out from the quarry shaft in a fort with the old stone quarter."""
    return start['x'] if (skills.get('rooms') or {}).get('quarter_mode') else start['x'] + 52


BEGUN = ('digging', 'furnishing', 'done')


def quarter_mode(memory, records):
    """0.100.90: the stone quarter on the approved plans (fortress_quarter). 'full': a fort whose stone
    quarter had not begun lays it all out so, from the stone level down. 'below': a fort that began the
    old quarter keeps what is begun on the stone level, and everything else (what met water there too)
    goes onto planned levels from the level beneath."""
    if memory.get('quarter_kind') is None:
        from fortress_quarter import NAMES
        old = any((records.get(n) or {}).get('status') in BEGUN for n in NAMES if n != 'deep_hall')
        memory['quarter_kind'] = 'below' if old else 'full'
        if old:
            for n in NAMES:  # Rooms the old quarter met water for are planned again on the new levels.
                if (records.get(n) or {}).get('status') in ('flooded', 'skipped'):
                    records.pop(n)
        memory['quarter_mode'] = True
    return memory['quarter_kind']


def mine_z(quarry_plan):
    """The level the mine's levels are counted from: the stone level, or below the quarter's levels."""
    return quarry_plan.get('mine_z') or quarry_plan.get('quarry_z')


def quarter_mines(quarry_plan, top=None, bypass=None):
    """The mine on the quarter's stair (rule 5): the stair goes on down below the quarter's levels and
    on each mine level a gallery runs out in a cross; a hatch closes it at the quarter's deepest level."""
    from fortress_quarter import LEVELS
    s = quarry_plan['start']
    top, base = (top or quarry_plan['quarry_z']), mine_z(quarry_plan)
    rooms = {}
    for n, name in enumerate(MINES, 1):
        zz = base - n
        # Top to bottom: rooms.lua cuts a stair one level at a time, in the list's order (0.100.94).
        stairs = [dict(x=s['x'], y=s['y'], z=top, dig='DownStair')] + \
            [dict(x=s['x'], y=s['y'], z=z, dig='UpDownStair') for z in range(top - 1, base - n, -1)] + \
            [dict(x=s['x'], y=s['y'], z=base - n, dig='UpStair')]
        c0 = s
        if bypass and n > bypass['level']:
            # 0.100.116: below water in the shaft, the stair goes down from the bypass on the last dry level.
            c0, zb = bypass, base - bypass['level']
            stairs = [dict(x=c0['x'], y=c0['y'], z=zb, dig='DownStair')] + \
                [dict(x=c0['x'], y=c0['y'], z=z, dig='UpDownStair') for z in range(zb - 1, zz, -1)] + \
                [dict(x=c0['x'], y=c0['y'], z=zz, dig='UpStair')]
        gallery = [{'x': c0['x'], 'y': c0['y'] + c, 'z': zz} for c in range(-30, 31) if c] + \
                  [{'x': c0['x'] + r, 'y': c0['y'], 'z': zz} for r in range(-8, 9) if r]
        rooms[name] = {'name': name, 'tiles': stairs + gallery, 'mine': True, 'finish': False,
                       'furniture': [dict(x=s['x'], y=s['y'], z=top - LEVELS + 1, type='Hatch')]}
    return rooms


def quarter_stair_top(quarry_plan, top):
    """The level the quarter's stair is cut down from (0.100.115): where the shaft's stair ends. Brassvessels' quarry
    reached stone on z146 and the quarter was laid a level lower, on z145, under the sealed aquifer; the stair was cut
    from quarry_z (145) itself, so the first level had no stair at all, every one of the deep hall's 444 marked tiles
    lay beyond reach, and the hall was dropped as unreachable again and again."""
    shaft = quarry_plan.get('stair_from')
    return max(quarry_plan['quarry_z'], shaft) if shaft and shaft > top else quarry_plan['quarry_z']


DIG_AHEAD = 60  # Tiles of digging marked for each miner before the crews' number holds the next room back (0.100.391).
MAX_DROPS = 4  # Levels the stone quarter may move down past wet ground.

# The adaptive build order (0.100.116; owner 2026-12-15: "Make the build order adaptive and flexible so progress is always
# being made"). Brassvessels, 99 dwarves, stood with nothing to dig for hours: its mine's fifth level saw water and was
# given up, so the mine stopped and the grand city never found its site; the quarter's six levels were full, so homes8
# and the third workshop array were dropped without a word; and the lower levels waited on homes8, which was never
# needed. A player never lets one stuck job stop the fort. So:
#   * every room's progress is kept (tiles left to dig, furniture missing); a room that has not moved for two game days
#     is stalled: it keeps its marks but gives up its crew to the next room, and rooms waiting on it go ahead;
#   * a room lost to water, a cavern or dug-open ground never holds back the rooms after it;
#   * rooms the fort is short of come first (bedrooms while beds are short, farms and food rooms while food is);
#   * a flooded mine level or room is looked at again once a month (water dries, and a gallery can now stop short);
#   * rooms the main fortress has no level for are said, once, and wait for the grand city.
STALL = 2 * 1200
STILL_LOOKS = 3
RECHECK = 28 * 1200
DONE_RECHECK = 1200   # 0.100.290: a finished room is looked over about once a game day
DONE_PER_PASS = 20
RECHECK_MINE = 7 * 1200
BED_ROOMS = ('dorm', 'homes', 'lower', 'city_homes')
FOOD_ROOMS = set(FARMS) | {'larder', 'pantry', 'kitchen0', 'kitchens', 'farmwork'}


def _missing_total(rec):
    m = rec.get('missing')
    if isinstance(m, dict):
        return sum(v for v in m.values() if isinstance(v, (int, float)))
    return len(m) if isinstance(m, list) else 0


def progress_score(rec):
    """Lower is further along: tiles left to dig and furniture missing, less what is built."""
    return (rec.get('left') or 0) + _missing_total(rec) - (rec.get('built') or 0) - (rec.get('placed') or 0)


def note_progress(memory, name, rec, now):
    """Keep the room's best progress and when it was last made."""
    ledger = memory.setdefault('progress', {})
    entry, score, status = ledger.get(name), progress_score(rec), rec.get('status')
    if entry is None or entry.get('status') != status or score < entry.get('best', score + 1):
        ledger[name] = {'status': status, 'best': score, 'at': now, 'still': 0}
    else:
        entry['still'] = entry.get('still', 0) + 1   # Another look without progress.


def stalled(memory, name, now):
    """True when a room being dug or fitted out has made no progress for two game days and three looks in a row (a fast
    game can pass two days between two looks; 0.100.117)."""
    entry = (memory.get('progress') or {}).get(name)
    return bool(entry) and entry.get('status') in ('digging', 'furnishing') and now is not None and \
        now - entry.get('at', now) >= STALL and entry.get('still', 0) >= STILL_LOOKS


def priority(name, plan, records, beds_short, food_short):
    """0 begun, 1 urgent, 2 what the fort is short of, 3 the rest (the build order keeps its order within each)."""
    if (records.get(name) or {}).get('status') in ('digging', 'furnishing', 'done'):
        return 0
    if (plan.get(name) or {}).get('urgent') or name == 'gate':  # The hatch over the way in keeps everyone safe.
        return 1
    if (beds_short and name.startswith(BED_ROOMS)) or (food_short and name in FOOD_ROOMS):
        return 2
    return 3


BYPASS = (ROOT / 'lua' / 'mine_bypass.lua').read_text(encoding='utf-8')
DRIFT = (ROOT / 'lua' / 'drift.lua').read_text(encoding='utf-8')
DRIFT_LENGTH = 24   # Tiles an exploration drift runs out from a mine level's gallery (0.100.152).
DRIFT_NEAR = 10     # A new stair nearer than this to water asks for a drift on its level first.
MAX_DRIFTS = 4


WIDEN = (ROOT / 'lua' / 'widen.lua').read_text(encoding='utf-8')


def plan_widen(controller, snapshot, memory, plan):
    """Narrow passages widened to three tiles (0.100.165; owner 2026-12-16 08:54: "I see there is a diagonally dug hallway
    at lvl -6, lets make sure it is at least 3 tiles wide"). Each memory['widen_wanted'] entry {z, seed} is turned once
    into a room of the rock tiles beside the passage (widen.lua), kept clear of every planned room's walls, and dug like
    any room. Returns a message or None."""
    wanted = memory.get('widen_wanted') or []
    if not wanted:
        return None
    w = wanted[0]
    keep = sorted({'%d,%d' % (t['x'], t['y']) for r in plan.values() for t in r.get('tiles') or []
                   if t.get('z') == w['z'] and not r.get('mine')})
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'z': w['z'], 'seed': w['seed'], 'keep': keep}
    try:
        out = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + WIDEN)
        got = json.JSONDecoder().raw_decode(out.split('WIDEN_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('widen_failed', error=str(exc)[:300])
        return None
    memory['widen_wanted'] = wanted[1:]
    tiles = got.get('tiles') or []
    if not tiles:
        return None
    widens = memory.setdefault('widen', [])
    name = 'widen%d' % (len(widens) + 1)
    widens.append({'name': name, 'z': w['z'], 'tiles': tiles})
    controller.loop.event('widen', room=name, z=w['z'], passage=got.get('passage'), tiles=len(tiles))
    return 'a narrow passage on z%d (%d tiles) is widened to three tiles: %d tiles of rock beside it are dug' % (
        w['z'], got.get('passage') or 0, len(tiles))


def drift_tiles(memory, z):
    """The dug-or-planned tiles of the drifts on level z (0.100.152): more places a new stair may start from."""
    return [t for d in memory.get('drifts') or [] for t in d.get('tiles') or [] if t.get('z') == z]


def plan_drift(controller, snapshot, memory, plan):
    """An exploration drift (0.100.152; owner 2026-12-16 00:04: "continue figuring out ways of getting to the depths ...
    teaching the ollama harness to be adaptive and reactive until it can get down there"). When a new stair had to be
    cut near water (memory['drift_wanted'] = its level), a tunnel is driven from that level's gallery in the direction
    whose far end lies farthest from all water seen (drift.lua), so the next stair, if one is needed, starts far out.
    Returns a message or None."""
    level = memory.get('drift_wanted')
    drifts = memory.setdefault('drifts', [])
    bp = memory.get('mine_bypass') or {}
    if not level and bp and (bp.get('distance') or 99) < DRIFT_NEAR and not any(d.get('level') == bp.get('level') for d in drifts):
        level = bp.get('level')   # The stair in use stands near water: a drift for the next try, already now.
    if not level or len(drifts) >= MAX_DRIFTS or any(d.get('level') == level for d in drifts):
        memory.pop('drift_wanted', None)
        return None
    name = MINES[level - 1]
    if name not in plan:
        return None
    gallery = [t for t in plan[name]['tiles'] if t.get('z') == plan[name]['tiles'][-1]['z'] and 'dig' not in t]
    gallery += drift_tiles(memory, gallery[0]['z'] if gallery else None)
    if not gallery:
        return None
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'z': gallery[0]['z'], 'tiles': gallery,
               'length': DRIFT_LENGTH, 'avoid': [{'x': a['x'], 'y': a['y']} for a in memory.get('bypass_abandoned') or []]}
    try:
        output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + DRIFT)
        got = json.JSONDecoder().raw_decode(output.split('DRIFT_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('drift_failed', error=str(exc)[:300])
        return None
    memory.pop('drift_wanted', None)
    if not got.get('tiles') or (got.get('distance') or 0) <= 0:
        controller.loop.event('drift_none', level=level)
        return None
    d = {'name': 'drift%d' % (len(drifts) + 1), 'level': level, 'tiles': got['tiles'], 'distance': got['distance']}
    drifts.append(d)
    controller.loop.event('drift', drift=d['name'], level=level, distance=got['distance'],
                          start=got['tiles'][0], end=got['tiles'][-1])
    return ('an exploration drift is driven out from %s, %d tiles, to ground %d tiles from any water seen, '
            'where a later stair can start' % (label(name), len(got['tiles']), got['distance']))


LAKE_TRIES = 2   # New stairs tried round an underground lake before the pump stack (0.100.151).


def mine_bypass(controller, snapshot, memory, records, plan):
    """When a mine level is lost to water with the level above it sound, the mine goes on from a new stair on that level,
    as far from the water as its gallery allows (0.100.116). Returns a message or None."""
    quarter_sound = ('furnishing', 'done')
    # 0.100.120: a bypass stair whose foot has drowned (its stair dug to the bottom, the level still flooded) is given up
    # and a new one chosen from the same dry level, away from all water seen, the old stair's included.
    bp = memory.get('mine_bypass')
    if bp:
        for name in MINES[bp['level']:]:
            rec = records.get(name) or {}
            if rec.get('status') == 'flooded' and rec.get('aquifer_level') and not rec.get('left'):
                memory.setdefault('bypass_abandoned', []).append(dict(bp, drowned_at=name))
                memory.pop('mine_bypass')
                for later in MINES[bp['level']:]:
                    records.pop(later, None)
                controller.loop.event('mine_bypass_drowned', at={'x': bp['x'], 'y': bp['y']}, level=name)
                records[MINES[bp['level']]] = {'status': 'flooded', 'why': 'bypass drowned'}  # Chosen again below.
                break
    # 0.100.151 (owner 2026-12-16 00:00, the deep city: "try nr1, then nr2"): a bypass whose levels below met an
    # underground lake is given up for a new stair from the same dry level, as far from all water seen as its gallery
    # allows, the lake included (Brassvessels' stair at 95,70 met the lake at z131; a pump beside it drowned in the drip
    # of the aquifer above). Twice at most; then the deep route turns to a powered pump stack (deep_route 'pump_stack').
    bp = memory.get('mine_bypass')
    if bp and memory.get('deep_route') != 'pump_stack':
        lake = next((n for n in MINES[bp['level']:] if (records.get(n) or {}).get('status') == 'breached'
                     and (records.get(n) or {}).get('breach') == 'an underground lake'), None)
        if lake:
            tries = [a for a in memory.get('bypass_abandoned') or [] if a.get('met_lake')]
            if len(tries) >= LAKE_TRIES:
                memory['deep_route'] = 'pump_stack'
                controller.loop.event('deep_route', route='pump_stack', tries=len(tries))
            else:
                memory.setdefault('bypass_abandoned', []).append(dict(bp, met_lake=lake))
                memory.pop('mine_bypass')
                for later in MINES[bp['level']:]:
                    records.pop(later, None)
                records[MINES[bp['level']]] = {'status': 'flooded', 'why': 'bypass met a lake'}  # Chosen again below.
                pump = (controller.a.setdefault('skills', {}).setdefault('pump', {}))
                if pump.get('status') not in (None, 'dry'):
                    pump['status'] = 'given_up'
                controller.loop.event('mine_bypass_lake', at={'x': bp['x'], 'y': bp['y']}, level=lake)
    for n, name in enumerate(MINES, 1):
        if n < 2 or (records.get(name) or {}).get('status') != 'flooded':
            continue
        above = MINES[n - 2]
        if (records.get(above) or {}).get('status') not in quarter_sound or above not in plan:
            return None
        done_bypass = memory.get('mine_bypass') or {}
        if done_bypass.get('level', 0) >= n - 1:
            return None   # Already going round it, and still wet there: the recheck and the trim take it from here.
        if (records.get(above) or {}).get('aquifer_level') or (done_bypass and done_bypass.get('level', 0) >= n - 2):
            return None   # The level above is the stair through an aquifer: its own seep, walled and rechecked, not a new way.
        tried = memory.setdefault('bypass_tried', {})
        if tried.get(name) == [snapshot.get('year'), (snapshot.get('tick') or 0) // (7 * 1200)]:
            return None   # Looked once this week.
        gallery = [t for t in plan[above]['tiles'] if t.get('z') == plan[above]['tiles'][-1]['z'] and 'dig' not in t]
        if not gallery:
            return None
        z = gallery[0]['z']
        gallery = gallery + drift_tiles(memory, z)   # 0.100.152: a drift's tiles are places to start from too.
        centre = {k: plan[above]['tiles'][0][k] for k in ('x', 'y')}
        from fortress_autonomy import lua_string
        gone = [(a['x'], a['y']) for a in memory.get('bypass_abandoned') or []]
        gallery = [t for t in gallery if all(max(abs(t['x'] - x), abs(t['y'] - y)) >= 8 for x, y in gone)]
        payload = {'save': snapshot['save'], 'site': snapshot['site'], 'z': z, 'tiles': gallery, 'centre': centre}
        try:
            output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + BYPASS)
            got = json.JSONDecoder().raw_decode(output.split('MINE_BYPASS_RESULT:', 1)[1].lstrip())[0]
        except Exception as exc:
            controller.loop.event('mine_bypass_failed', error=str(exc)[:300])
            return None
        tried[name] = [snapshot.get('year'), (snapshot.get('tick') or 0) // (7 * 1200)]
        best = got.get('best')
        if not best or (got.get('distance') or 0) < 6:
            controller.loop.event('mine_bypass_none', level=n, distance=got.get('distance'))
            return None
        memory['mine_bypass'] = {'level': n - 1, 'x': best['x'], 'y': best['y'], 'distance': got.get('distance')}
        if (got.get('distance') or 0) < DRIFT_NEAR:   # 0.100.152: near water; drive a drift for the next try.
            memory['drift_wanted'] = n - 1
        for later in MINES[n - 1:]:
            records.pop(later, None)
        controller.loop.event('mine_bypass', level=n, at=best, distance=got.get('distance'))
        return ('the shaft met water at %s; the mine goes on down a new stair from %s, %d tiles from the nearest water' % (
            label(name), label(above), got.get('distance')))
    return None


def recheck_lost(controller, memory, records, now):
    """Rooms lost to water are looked at again once a month; a stand-in already doing a lost room's job keeps it."""
    stood = set((memory.get('stand_ins') or {}).values())
    checked = memory.setdefault('rechecked', {})
    for name, rec in list(records.items()):
        if rec.get('status') != 'flooded' or name in stood or name in STAND_INS or name in OFFICES:
            continue
        wait = RECHECK_MINE if name in MINES else RECHECK   # Seep in a mine's stair dries in days once walled.
        if now - checked.get(name, rec.get('lost_at', now)) >= wait:
            checked[name] = now
            records.pop(name)
            controller.loop.event('room_rechecked', room=name)
        elif 'lost_at' not in rec:
            rec['lost_at'] = now



def drop_stone_quarter(controller, quarry_plan, records):
    """0.100.85 (owner 2026-12-12: "make sure construction on main fortress (deeper below) is started as
    soon as the fort has built out what it has built out now"): the stone quarter's first hall is laid
    on the level where the quarry shaft met stone. When that hall turns out wet ('flooded') nothing
    deeper could ever start, since every later room waits for it. Move the quarter a level down instead:
    the quarry's stone level drops by one, the shaft's stair is carried down to it (deep_layout), and
    the hall is planned again. At most MAX_DROPS levels."""
    hall = records.get('deep_hall') or {}
    if hall.get('status') != 'flooded' or not quarry_plan.get('quarry_z') or not quarry_plan.get('start'):
        return None
    drops = quarry_plan.setdefault('drops', [])
    if len(drops) >= MAX_DROPS:
        return None
    quarry_plan.setdefault('stair_from', quarry_plan['quarry_z'])
    drops.append(quarry_plan['quarry_z'])
    quarry_plan['quarry_z'] -= 1
    quarry_plan['bottom'] = quarry_plan['quarry_z']
    from fortress_rules import level_name
    surface = (quarry_plan.get('start') or {}).get('z')
    quarry_plan.setdefault('log', []).append('wet ground at %s; the stone quarter moves to %s'
                                             % (level_name(drops[-1], surface), level_name(quarry_plan['quarry_z'], surface)))
    records.pop('deep_hall', None)
    controller.loop.event('stone_quarter_lowered', wet_level=drops[-1], level=quarry_plan['quarry_z'])
    controller.loop.save()
    return quarry_plan['quarry_z']


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('rooms', {'rooms': {}})
    if idle(controller):
        return None
    core = skills.get('core') or {}
    # Once the core has been dug the rooms go on, whatever later happens to it
    # (a sapling sprouting in the hall once froze every room for two months).
    if core.get('status') in ('dug', 'ready'):
        memory['core_dug'] = True
    if not core.get('plan') or not memory.get('core_dug'):
        if not (core.get('plan') and memory.get('rooms')):
            return None
    if not due(memory, game_now(snapshot), 600):
        return None
    if wing_version(memory) == 2:  # 0.100.90: the shallow wing by the owner's rules.
        plan = layout_v2(core['plan'])
        assign_quarter_nobles(skills, snapshot)
        assign_suites(memory, snapshot)   # 0.100.230: the rulers' rooms as the nobles' suites
        plan.update(office_layout_v2(core['plan'], assign_offices(memory, snapshot)))
    else:
        plan = layout(core['plan'])
        plan.update(office_layout(core['plan'], assign_offices(memory, snapshot)))
    quarry_plan = (skills.get('quarry') or {}).get('plan') or {}
    dropped = drop_stone_quarter(controller, quarry_plan, memory.setdefault('rooms', {}))
    if dropped is not None:
        return ('Rooms: the ground was wet where the broad hall of the stone quarter was to go, so the stone '
                'quarter moves a level deeper (%s) and the shaft\'s stair goes down to it.' % __import__('fortress_rules').level_name(
                    dropped, (quarry_plan.get('start') or {}).get('z')))
    records_now = memory.setdefault('rooms', {})
    quartered = quarter_mode(memory, records_now) if quarry_plan.get('quarry_z') and quarry_plan.get('start') else None
    held = quartered and (ROOT / 'autonomy-runtime' / 'quarter-hold').exists()
    # 0.100.91: the game closed at 11:22 on 2026-12-13 just after the quarter's second pass. While
    # autonomy-runtime/quarter-hold exists the quarter's levels are neither planned nor dug; what the old
    # quarter built stays, and nothing else of the quarter is asked for.
    if quartered:
        from fortress_quarter import LEVELS, begin_cores, quarter_of
        top = quarry_plan['quarry_z'] - (1 if quartered == 'below' else 0)
        # 0.100.110: a level of rock between the aquifer and the quarter. An aquifer seeps down into any open tile beneath
        # it, so a level dug right under it leaks (Brassvessels' quarter, planned on z146 under its aquifer at z147, had its
        # first room 'flooded' at once). The quarry's own shaft stays; the quarter's levels start one lower.
        if (quarry_plan['quarry_z'] + 1) in (quarry_plan.get('sealed') or []):
            top -= 1
        if memory.get('quarter_top') != top:
            for n in ((memory.get('quarter') or {}).get('given') or {}):  # Laid one level lower: looked at afresh.
                if (records_now.get(n) or {}).get('status') in ('flooded', 'skipped'):
                    records_now.pop(n)
        memory['quarter_top'] = top
        # 0.100.463 (the owner, 2026-12-23): the mine's galleries begin five levels under the fort's lowest floor, not straight under it.
        # A fort whose mine is begun keeps the count it has.
        if 'mine_gap' not in memory:
            from fortress_stonestore import QUARRY_UNDER
            memory['mine_gap'] = 0 if any(n in records_now for n in MINES) else QUARRY_UNDER - 1
        quarry_plan['mine_z'] = top - LEVELS - memory['mine_gap']
        old = deep_layout(quarry_plan)
        given = set(((memory.get('quarter') or {}).get('given') or {}))
        if quartered == 'below':  # What the old quarter began stays as it is; never a room given to the new levels.
            plan.update({n: r for n, r in old.items()
                         if (records_now.get(n) or {}).get('status') in BEGUN and n not in given})
        if not memory.get('quarter_fix_91'):
            # 0.100.91: while the quarter was held, hall3 and the kitchens were checked on the old level 123
            # (where the old quarter met water) and marked flooded; their rooms are on level 122.
            for n in given:
                if (records_now.get(n) or {}).get('status') in ('flooded', 'skipped'):
                    records_now.pop(n)
            memory['quarter_fix_91'] = True
        if not held and (memory.get('quarter') or {}).get('cores') is None:
            # 0.100.387: a fort whose main fortress is not begun lays it on centre cores; the old plan's marks are taken back.
            was = quarter_of(memory, 1 if quartered == 'below' else 0).records(quarry_plan['start'], top, quarter_stair_top(quarry_plan, top))
            undone = begin_cores(memory, records_now, quartered, was)
            if undone is not None:
                tiles = [t for n in undone for t in (was.get(n) or {}).get('tiles', []) if (records_now.get(n) or {}).get('status') == 'digging']
                for n in undone:
                    records_now.pop(n, None)
                    (memory.get('progress') or {}).pop(n, None)
                controller.loop.event('quarter_on_cores', undone=sorted(undone), unmarked=take_back_marks(controller, snapshot, tiles))
        if not held:
            plan.update(quarter_mines(quarry_plan, top, memory.get('mine_bypass')))
            plan.update(quarter_of(memory, 1 if quartered == 'below' else 0, quarry_plan['start'], __import__('fortress_rules').MAP_W).records(quarry_plan['start'], top, quarter_stair_top(quarry_plan, top)))
            # 0.100.97: the deep floors below the quarter (the grand city, great works, civic, burial, guild, drill
            # and jail floors) were left out of a quartered fort's plan, so they were never dug. Only floors
            # wholly beneath the quarter's levels are taken.
            plan.update(special_floors(skills, quarry_plan['mine_z']))
        if quartered == 'full' and 'deep_hall' in plan:  # The shaft's stair carried down past wet ground.
            plan['deep_hall']['tiles'] = [t for t in old['deep_hall']['tiles'] if t.get('dig')] + plan['deep_hall']['tiles']
    if quarry_plan.get('quarry_z') and quarry_plan.get('start') and not quartered:
        plan.update(deep_layout(quarry_plan))
        plan.update(city_rooms(skills))
        from fortress_greatworks import layout as great_layout
        plan.update(great_layout(skills, (skills.get('greatworks') or {}).get('chosen') or []))
        from fortress_civic import layout as civic_layout
        plan.update(civic_layout(skills))
        from fortress_burial import layout as burial_layout
        plan.update(burial_layout(skills))  # The floor of the dead, alone on its level (0.77.0).
        from fortress_drill import layout as drill_layout
        plan.update(drill_layout(skills))  # Room for every squad to train (0.99.0).
        from fortress_justice import layout as jail_layout
        plan.update(jail_layout(skills))  # The jail, alone on its floor (0.100.2).
    keep = bedroom_walls(plan)  # Bedroom walls: never dug for ore, and walled again if dug away.
    from fortress_burial import keep as burial_keep
    keep = set(keep) | burial_keep(skills)  # No vein is followed into the burial floor.
    records = memory.setdefault('rooms', {})
    # A mine level that met a cavern: the stair is shut with a locked hatch one level above it.
    met = breached_level(records)
    from fortress_city import cavern_top
    roof = cavern_top(skills) if quartered else None
    if roof is not None:
        memory['quarter_floor'] = roof   # 0.100.400: read on every pass; no hall of the main fortress into the cavern.
    if met and 'mine1' in plan:
        # 0.100.133: its own name; 'top' is the quarter's top level, used again below (the first breach, Brassvessels'
        # mine8, stopped every room with "'>' not supported between 'int' and 'dict'").
        seal_at = plan['mine1']['tiles'][0]
        if quartered:  # The mine's levels are counted from mine_z (0.100.94), not from its stair's top.
            seal_at = dict(seal_at, z=mine_z(quarry_plan))
        bp = memory.get('mine_bypass')
        hatch_z = seal_at['z'] - (met - 1)
        if bp and met - 1 > bp['level']:  # 0.100.130: the hatch goes over the stair in use, the bypass's.
            seal_at = dict(seal_at, x=bp['x'], y=bp['y'])
            # 0.100.138: at the bypass's top, where its gallery leaves room to build; deeper, every stair through the
            # aquifer is walled all round and no builder can stand beside it (Brassvessels' hatch waited at z132).
            # 0.100.159: only when the level over the breach is such a level. Brassvessels' third stair met a cavern at
            # z123, under the grand city (z130-126); a hatch locked at the bypass's top (z135) would have shut the city
            # off with the cavern. Over a dry level it goes there, just above the cavern.
            if (records.get(MINES[met - 2]) or {}).get('aquifer_level'):
                hatch_z = seal_at['z'] - bp['level']
        below_city = known_cavern_seal(controller, bp, hatch_z)
        if below_city:
            seal_at, hatch_z = dict(seal_at, x=bp['x'], y=bp['y']), below_city
        above = first_seal(memory, records, quarry_plan) if met == 1 and quartered and not bp else None
        if above:
            hatch_z = above
        plan['mine_seal'] = {'name': 'mine_seal', 'tiles': [], 'lock': not below_city and not above,
                             'furniture': [dict(seal_at, z=hatch_z, type='Hatch')]}
        plan['mine_seal']['furniture'][0].pop('dig', None)
        memory['mine_seal_at'] = {k: v for k, v in plan['mine_seal']['furniture'][0].items() if k in 'xyz'}   # For the defence pass.
        # The seal is the one way into the cavern: opened while monster slayers live here (0.74.0).
        from fortress_deep import entrance_open, layout as deep_rooms
        from fortress_pump import active as pump_active
        if entrance_open(skills) or pump_active(skills) or memory.get('pumped_dry'):
            # 0.100.145: open while a screw pump is made ready below and after it emptied the stair (a lake, sealed off).
            plan['mine_seal'].update(lock=False, unlock=True)
        # 0.100.137: no side shafts from an aquifer level: its gallery is dropped, so nothing leads to them (Brassvessels'
        # deepB1-3 waited, unreachable, at z132).
        # 0.100.232: unless a shaft already goes down sound from there: new attempts begin at the deepest of them
        # (Brassvessels' shaft I from D's foot at z104, reached down D's own stair), never at the aquifer level.
        from fortress_deep import deepest_point
        if deepest_point(skills, records) or (not (records.get(MINES[met - 2]) or {}).get('aquifer_level') if met >= 2 else True):
            from fortress_deep import refresh as deep_refresh, layout as deep_old
            qplan = (skills.get('quarry') or {}).get('plan') or {}
            before = deep_old(skills, records, qplan, met)   # The attempts as they stood, for their marks.
            dropped = deep_refresh(skills, records, qplan, met)
            if dropped:   # 0.100.162: shafts begun from an old breach or an old stair begin again; their marks go.
                tiles = [t for n in dropped for t in (before.get(n) or {}).get('tiles', [])]
                controller.loop.event('deep_shafts_restarted', dropped=sorted(dropped), met=met,
                                      unmarked=take_back_marks(controller, snapshot, tiles))
            plan.update(deep_rooms(skills, records, qplan, met))
            from fortress_delve import way
            plan.update(way(skills, records))  # The way down to the cavern's floor (0.99.0).
    if memory.get('fix_159') != 2:   # 0.100.159/160: lake breaches judged on the whole planned cross are judged again.
        memory['fix_159'] = 2
        for n in MINES:
            rec = records.get(n) or {}
            if rec.get('status') == 'breached' and rec.get('breach') == 'an underground lake' and rec.get('gallery_dropped'):
                records.pop(n, None)
                controller.loop.event('breach_rejudged', room=n)
        if memory.get('deep_route') == 'pump_stack':
            memory.pop('deep_route')
    if not memory.get('fix_172'):   # 0.100.172: mine levels called breached by cave moss and a sapling are judged again.
        memory['fix_172'] = True
        for n in MINES:
            rec = records.get(n) or {}
            if rec.get('status') == 'breached' and rec.get('breach') == 'a cavern':
                records.pop(n, None)
                controller.loop.event('breach_rejudged', room=n)
    if not memory.get('fix_130') and memory.get('mine_bypass'):
        memory['fix_130'] = True   # 0.100.130: Brassvessels' mine8 met a lake; its levels are judged again.
        for n in MINES[memory['mine_bypass']['level']:]:
            if (records.get(n) or {}).get('status') in ('skipped', 'flooded', 'done'):
                records.pop(n, None)
    new_levels, messages_pre = [], []
    if (memory.get('rooms') or {}) and any(n in plan for n in MINES[:2]):
        said = mine_bypass(controller, snapshot, memory, records, plan)
        if said:
            messages_pre.append(said)
            plan.update(quarter_mines(quarry_plan, memory.get('quarter_top'), memory.get('mine_bypass'))
                        if memory.get('quarter_mode') and quarry_plan.get('start') else {})
        said = plan_drift(controller, snapshot, memory, plan)
        if said:
            messages_pre.append(said)
    if not memory.get('widen_130'):   # 0.100.165: the owner's diagonal hallway, z130 south of the city's tavern.
        memory['widen_130'] = True
        if memory.get('mine_bypass', {}).get('x') == 119:   # Brassvessels only.
            memory.setdefault('widen_wanted', []).append({'z': 130, 'seed': {'x': 123, 'y': 66}})
    said = plan_widen(controller, snapshot, memory, plan)
    if said:
        messages_pre.append(said)
    for w in memory.get('widen') or []:   # 0.100.165: widened passages, dug like a room.
        plan[w['name']] = {'name': w['name'], 'tiles': w['tiles'], 'finish': False,
                           'label': 'a passage on z%d widened to three tiles' % w['z']}
    # 0.100.156: the deep floors follow the stair in use; when it moves, their rooms not yet built are planned afresh
    # there (records of rooms lost to water at the old place are dropped).
    ds = deep_start(skills)
    from fortress_city import stack_above
    key = [ds['x'], ds['y']] + ([] if stack_above(skills) else ['below']) if ds else None   # 0.100.157: and the stack's side.
    if key and memory.get('deep_centre') != key:
        if memory.get('deep_centre') is not None or any(n.startswith(('city_', 'great')) for n in records):
            deep = set(city_rooms(skills)) | set(special_floors(skills))
            moved = [n for n in deep if n in records and (records[n] or {}).get('status') != 'done']
            for n in moved:
                records.pop(n, None)
            controller.loop.event('deep_floors_moved', to=key, rooms=sorted(moved))
        memory['deep_centre'] = key
    for i, n in enumerate(MINES[1:], 1):   # 0.100.154: a level under an aquifer level watches its gallery for drip.
        above = records.get(MINES[i - 1]) or {}
        # 0.100.155: only under a true aquifer level, not under a level passed through for drip (Brassvessels' mine9 took
        # the water that ran down the stair from mine8 for drip, and walls were planned round its stair).
        if n in plan and above.get('aquifer_level') and not above.get('drip'):
            plan[n] = dict(plan[n], aquifer_above=True)
    for d in memory.get('drifts') or []:   # 0.100.152: exploration drifts, dug like a mine's gallery.
        plan[d['name']] = {'name': d['name'], 'tiles': d['tiles'], 'mine': True, 'finish': False,
                           'label': 'an exploration drift on mine level %d' % d['level']}
    want = [n for n in wanted(controller, snapshot, memory)
            if (records.get(n) or {}).get('status') not in ('flooded', 'skipped', 'breached')]
    if quartered and held:
        want = [n for n in want if n in plan]
    if quartered and not held:  # Rooms for the names the fort now asks for, a new level planned when needed (rule 6).
        from fortress_quarter import handles, quarter_of
        quarter = quarter_of(memory, 1 if quartered == 'below' else 0, quarry_plan['start'], __import__('fortress_rules').MAP_W)
        levels_before = len((memory.get('quarter') or {}).get('levels') or [])
        chooser = leader_chooser(controller, snapshot)
        unplaced = []
        # 0.100.465: a room found no place last time: the floors may grow north and south too, once the ground there is known. Once a day.
        if memory.get('quarter', {}).get('cores') and set(memory.get('unplaced') or []) & {n for n in want if handles(n) and n not in plan} \
                and game_now(snapshot) - (memory.get('ground_read') or -10 ** 9) >= 1200:
            from fortress_quarter import read_ground
            memory['ground_read'] = game_now(snapshot)
            try:
                quarter.ground = read_ground(controller.steward, snapshot, range(1, levels_before), top)
            except Exception as exc:
                controller.loop.event('ground_unread', error=str(exc)[:300])
        joined = len(quarter.m.get('wings_added') or [])
        for n in want:
            if handles(n) and n not in plan and not quarter.give(n, chooser):
                unplaced.append(n)
        # 0.100.116: the quarter's levels are full; say so once, and the room waits for the grand city.
        told = set(memory.get('unplaced') or [])
        for n in unplaced:
            if n not in told:
                controller.loop.event('room_unplaceable', room=n, levels=len(quarter.m['levels']))
                messages_pre.append('%s has no room on the main fortress\'s levels; it waits for the grand city' % label(n))
        memory['unplaced'] = sorted(unplaced)
        for w in (quarter.m.get('wings_added') or [])[joined:]:
            if w['side'] in 'NS':     # the plan's north and south are the map's west and east (fortress_levelplan.to_map)
                from fortress_rules import shown
                controller.loop.event('floor_grows', side={'N': 'west', 'S': 'east'}[w['side']], plan=w.get('plan'), elevation=shown(top - w['level']))
                messages_pre.append('a new part of the fortress is joined to the %s side of the stair hall on Elevation %d' % (
                    'west' if w['side'] == 'N' else 'east', shown(top - w['level'])))
        plan.update(quarter.records(quarry_plan['start'], top, quarter_stair_top(quarry_plan, top)))
        for level in quarter.m['levels'][levels_before:]:
            level['where'] = __import__('fortress_rules').level_name(
                top - quarter.m['levels'].index(level), (quarry_plan.get('start') or {}).get('z'))
            controller.loop.event('quarter_level_planned', plan=level['plan'], why=level['why'], leader=level.get('leader'),
                                  level=top - quarter.m['levels'].index(level))
            new_levels.append(level)
        want = [n for n in want if n in plan]
    # Everything already started goes on; new rooms are dug several at a time in a
    # big fort (crews: one, and one more for every thirty dwarves, five at most).
    # An urgent room (the hall of the dead, the refuse floor) takes a crew first
    # (0.95.1): marked urgent, the guild floor's streets still waited behind four
    # other rooms, and their new ground was never marked to dig.
    # 0.100.125: the barracks lost with the shallow wing: as a player does, the squads train in a great hall, the barracks
    # zoned over it. Brassvessels' forty soldiers had no barracks at all; the drill hall waits for the grand city.
    # 0.100.422 (the owner: "never overlap any zones on top of each other"): where the main fortress is laid on plans the squads
    # get a drill hall of their own (fortress_zones); no barracks is laid over a hall any more.
    if (records.get('barracks') or {}).get('status') in ('flooded', 'skipped', 'breached') and not memory.get('quarter_mode'):
        host = next((n for n in ('hall2', 'dining', 'tavern') if (records.get(n) or {}).get('status') == 'done'
                     and (plan.get(n) or {}).get('zones')), None)
        if host:
            z = {k: v for k, v in plan[host]['zones'][0].items() if k in ('x', 'y', 'z', 'w', 'h')}
            plan['barracks_hall'] = {'name': 'barracks_hall', 'tiles': [], 'zones': [dict(z, code='B', type='Barracks')],
                                     'finish': False}
            if 'barracks_hall' not in want:
                want.append('barracks_hall')
            if memory.get('barracks_host') != host:
                memory['barracks_host'] = host
                controller.loop.event('room_stand_in', lost='barracks', stand_in='barracks_hall', host=host)
    # 0.100.132: the dead must lie somewhere: while the tombs are lost and neither catacomb nor hall of the dead stands, an
    # overflow crypt on the second mine level.
    if quarry_plan.get('start') and memory.get('quarter_top') and \
            (((records.get('tombs') or {}).get('status') in ('flooded', 'skipped', 'breached') and
              not any((records.get(n) or {}).get('status') == 'done' for n in ('catacomb', 'burial_hall', 'burial_catacomb'))
              and (records.get('mine2') or {}).get('status') in ('furnishing', 'done'))
             or (records.get('ocrypt2') or {}).get('status') in BEGUN):   # Begun, it is finished (0.100.137).
        plan['ocrypt2'] = overflow_crypt(quarry_plan, 2, memory['quarter_top'])
        if 'ocrypt2' not in want:
            want.append('ocrypt2')
    # 0.100.300: in mourning (fortress_mourning), as the council chose: more overflow crypts in the free northern quarters
    # of the dug mine levels, twenty graves each, dug first (urgent) with the hall of the dead; their coffins are ordered as
    # furniture the rooms wait for. One begun is always finished.
    from fortress_mourning import crypts_wanted
    wanted_crypts = crypts_wanted(skills)
    if quarry_plan.get('start') and memory.get('quarter_top'):
        slots = memory.setdefault('overflow_slots', {})
        taken = {tuple(v) for k, v in slots.items() if not k.startswith('mcrypt')} | {(2, 1, -1)}
        count = 0
        for n in range(1, 5):
            for sx in (1, -1):
                cname = 'mcrypt%d%s' % (n, 'e' if sx > 0 else 'w')
                begun = (records.get(cname) or {}).get('status') in BEGUN
                if not begun and (count >= wanted_crypts or (n, sx, -1) in taken or
                                  (records.get(MINES[n - 1]) or {}).get('status') not in ('furnishing', 'done')):
                    continue
                slots[cname] = [n, sx, -1]
                plan[cname] = overflow_crypt(quarry_plan, n, memory['quarter_top'], side=sx, name=cname)
                count += 1   # 0.100.301: crypts already begun count toward the council's number too (six were dug for 'both').
                if not begun:
                    plan[cname]['urgent'] = True
                if cname not in want:
                    want.append(cname)
        if wanted_crypts and 'burial_hall' in plan:
            plan['burial_hall'] = dict(plan['burial_hall'], urgent=True)
        # 0.100.305: memorial halls, round or diamond, one at a time while the memorials have nowhere to stand
        # (fortress_memorial sets memorial.short); every hall begun is finished.
        halls = memory.setdefault('memorial_halls', {})
        short = ((skills.get('memorial') or {}).get('short'))
        # 0.100.310: crypt halls too, while the spring cleaning finds our dead lying with no coffin free for them.
        graves = ((skills.get('springclean') or {}).get('graves_needed') or 0)
        pending = [n for n in halls if not halls[n].get('refused') and
                   (records.get(n) or {}).get('status') not in ('done', 'flooded', 'skipped', 'breached')]
        hall_kind = 'crypt' if graves > 0 and not short else 'memorial'
        planned_now = False
        from fortress_variety import lean
        def hall_shape():
            # Round for a splendid or devout hold, diamond for a martial or deep one; else they alternate.
            shape = 'round' if max(lean(skills, 'splendour'), lean(skills, 'faith')) > \
                max(lean(skills, 'arms'), lean(skills, 'depth')) else 'diamond'
            return ('diamond' if shape == 'round' else 'round') if len(halls) % 2 else shape
        if (short or graves > 0) and not pending and len([h for h in halls.values() if not h.get('refused')]) < 8:
            for n in range(1, 5):
                if (records.get(MINES[n - 1]) or {}).get('status') not in ('furnishing', 'done'):
                    continue
                for side in (-1, 1):
                    suffix = '%d%s' % (n, 'n' if side < 0 else 's')
                    hname = ('crypthall' if hall_kind == 'crypt' else 'memhall') + suffix
                    if 'memhall' + suffix in halls or 'crypthall' + suffix in halls:
                        continue
                    shape = hall_shape()
                    room = memorial_hall(quarry_plan, n, memory['quarter_top'], side, shape, hall_kind)
                    if not solid_ground(controller, room):
                        halls[hname] = {'n': n, 'side': side, 'shape': shape, 'refused': True, 'kind': hall_kind}
                        controller.loop.event('memorial_hall_refused', hall=hname, shape=shape)
                        continue
                    halls[hname] = {'n': n, 'side': side, 'shape': shape, 'kind': hall_kind}
                    controller.loop.event('memorial_hall_planned', hall=hname, shape=shape, places=len(room['places']))
                    graves_planned(skills, room)
                    planned_now = True
                    break
                else:
                    continue
                break
        # 0.100.313: when the places off the galleries are all taken or refused (Brassvessels: all eight refused, dug or
        # built ground), lua/hallsite.lua looks for solid rock on the mine levels and the levels above them, a slice a
        # pass, and the hall is laid where it finds one.
        if (short or graves > 0) and not pending and not planned_now and \
                game_now(snapshot) - memory.get('hall_search_failed', -10 ** 9) >= 100800:   # A fruitless search rests a season.
            shape = hall_shape()
            base = mine_z(dict(quarry_plan, mine_z=quarry_plan.get('mine_z') or memory['quarter_top'] - 6))
            zs = [base - k for k in range(1, 9)] + [base + k for k in range(0, 12)]
            hk = '%s-%s-%d' % (hall_kind, shape, len(halls))
            got = find_hall_site(controller, zs, quarry_plan['start'], shape, hk)
            if got.get('state') == 'found':
                idx = 1 + len([h for h in halls if h.startswith(('crypthall', 'memhall'))])
                hname = ('crypthall' if hall_kind == 'crypt' else 'memhall') + 'X%d' % idx
                halls[hname] = {'site': got['site'], 'shape': shape, 'kind': hall_kind}
                controller.loop.event('memorial_hall_planned', hall=hname, shape=shape, site=got['site'])
                graves_planned(skills, site_hall(halls[hname], hname))
            elif got.get('state') == 'none':
                memory['hall_search_failed'] = game_now(snapshot)
                controller.loop.event('memorial_hall_no_site', kind=hall_kind, shape=shape)
        for hname, spec in halls.items():
            if spec.get('refused') or (records.get(hname) or {}).get('status') in ('flooded', 'skipped', 'breached'):
                continue
            if spec.get('site'):
                room = site_hall(spec, hname)
            else:
                room = memorial_hall(quarry_plan, spec['n'], memory['quarter_top'], spec['side'], spec['shape'],
                                     spec.get('kind', 'memorial'))
            plan[hname] = {k: v for k, v in room.items() if k != 'places'}
            if hname not in want:
                want.append(hname)
    # 0.100.182: stone stores beside the stone workshops (fortress_stonestore finds the rock). One that would cut into a
    # room of the plan is refused, and its tiles kept out of the next search.
    from fortress_stonestore import rooms_of
    planned = {(t['x'], t['y'], t['z']) for r in plan.values() for t in (r or {}).get('tiles') or []}
    for sname, spec in rooms_of(memory.get('stonestores') or []).items():
        if (records.get(sname) or {}).get('status') is None and any((t['x'], t['y'], t['z']) in planned for t in spec['tiles']):
            bad = memory.setdefault('stonestores', [])
            memory['stonestores'] = [x for x in bad if 'stonestore%d' % x['z'] != sname]
            skills.setdefault('stonestore', {}).setdefault('keep', []).extend(
                {'x': t['x'], 'y': t['y'], 'z': t['z']} for t in spec['tiles'] if (t['x'], t['y'], t['z']) in planned)
            controller.loop.event('stone_store_refused', room=sname)
            continue
        plan[sname] = spec
        if sname not in want:
            want.append(sname)
    # 0.100.471: the way down to the deep quarries (fortress_quarryway), a level at a time.
    from fortress_quarryway import is_way, rooms_of as way_rooms, wanted as way_wanted
    way = skills.get('quarryway') or {}
    for sname, spec in way_rooms(way).items():
        plan[sname] = spec
    want = [n for n in want if not is_way(n)] + way_wanted(way, records)
    # 0.100.461: spent quarries turned into storerooms (fortress_storage).
    from fortress_storage import quarry_rooms
    for sname, spec in quarry_rooms(memory.get('quarry_stores')).items():
        plan[sname] = spec
        if sname not in want:
            want.append(sname)
    # 0.100.186: districts grown east from the city's floors (the civic centre first), never below the cavern. A
    # district that would cut into a room of the plan is not laid.
    from fortress_districts import placed as districts
    laid = districts(skills)
    # A mine's gallery or a passage may run into a district's street (Brassvessels' mine10 cross does): it is not a room.
    taken = {(t['x'], t['y'], t['z']) for n, r in plan.items() for t in (r or {}).get('tiles') or []
             if not n.startswith(('mine', 'drift', 'widen', 'deep', 'cross', 'prospect', 'quarryway'))}
    if laid and not any((t['x'], t['y'], t['z']) in taken for r in laid.values() for t in r['tiles']):
        for dname, spec in laid.items():
            plan[dname] = spec
            if dname not in want:
                want.append(dname)
    elif laid and memory.get('district_refused') != sorted(laid):
        memory['district_refused'] = sorted(laid)
        mine = {(t['x'], t['y'], t['z']) for r in laid.values() for t in r['tiles']}
        hit = sorted(n for n, r in plan.items() if any((t['x'], t['y'], t['z']) in mine for t in (r or {}).get('tiles') or []))
        controller.loop.event('district_refused', rooms=sorted(laid), cut_into=hit[:10])
    # 0.100.135: workshops with no room on the main fortress's levels go to an overflow room on a mine level.
    if quarry_plan.get('start') and memory.get('quarter_top'):
        from fortress_quarter import SHOPS
        for n in list(memory.get('unplaced') or []):
            if n in SHOPS and len(SHOPS[n]) <= 4:
                slot = overflow_slot(memory, records, n)
                if slot:
                    plan['o_' + n] = overflow_shops(quarry_plan, n, slot, memory['quarter_top'])
                    if 'o_' + n not in want:
                        want.append('o_' + n)
    # 0.100.344: a kind of goods with no room left in the stores gets an overflow storeroom (fortress_storage), two at a time.
    if quarry_plan.get('start') and memory.get('quarter_top'):
        from fortress_storage import rooms_to_plan, kind_of, AT_ONCE
        planned = skills.setdefault('storage', {}).setdefault('rooms', [])
        for entry in rooms_to_plan(skills, records):
            name = 'ostore_' + entry
            open_ = [k for k in planned if (records.get('ostore_' + k) or {}).get('status') not in ('done', 'flooded', 'breached', 'skipped')]
            if entry not in planned and len(open_) >= AT_ONCE:
                break
            # 0.100.347: a mine level where an overflow storeroom met water is not tried again.
            wet = {tuple(v)[0] for k, v in (memory.get('overflow_slots') or {}).items()
                   if k.startswith('ostore_') and (records.get(k) or {}).get('status') in ('flooded', 'breached')}
            slot = overflow_slot(memory, records, name, deepest=STORE_DEEPEST, skip=wet)
            if not slot:
                break
            if entry not in planned:
                planned.append(entry)
            plan[name] = dict(overflow_store(quarry_plan, kind_of(entry), slot, memory['quarter_top']), name=name)
            if name not in want and (records.get(name) or {}).get('status') not in ('done', 'flooded', 'breached', 'skipped'):
                want.append(name)
    if quarry_plan.get('start') and memory.get('quarter_top'):
        for w in memory.get('widen') or []:   # 0.100.165
            if w['name'] not in want and (records.get(w['name']) or {}).get('status') not in ('done', 'flooded', 'breached', 'skipped'):
                want.append(w['name'])
        for d in memory.get('drifts') or []:   # 0.100.152: the drifts are dug as soon as they are planned.
            if d['name'] not in want and (records.get(d['name']) or {}).get('status') not in ('done', 'flooded', 'breached', 'skipped'):
                want.append(d['name'])
        for k in memory.get('overflow_dorms') or []:  # Asked for by a way round (0.100.128).
            plan['odorm%d' % k] = overflow_dorm(quarry_plan, k, memory['quarter_top'])
            if 'odorm%d' % k not in want:
                want.append('odorm%d' % k)
    for n in memory.get('urgent_rooms') or []:  # Dug first by a way round (fortress_workaround, 0.100.121).
        if n in plan:
            plan[n] = dict(plan[n], urgent=True)
    from fortress_stonestore import stone_wanted
    if stone_wanted(skills) and 'deep_hall' in plan:   # 0.100.388: the fort's first stone comes out of its first hall.
        plan['deep_hall'] = dict(plan['deep_hall'], urgent=True)
    citizens_now = max(snapshot.get('citizens') or 0, snapshot.get('dwellers') or 0)
    beds_short = beds_coming(skills) < citizens_now
    food_short = ((skills.get('food') or {}).get('food') or 0) < 6 * max(citizens_now, 1)
    want = sorted(want, key=lambda n: priority(n, plan, records, beds_short, food_short))
    # Ground nobody can reach (0.100.96): a room the watchdog has had to clear twice is left, so the fort goes on
    # with the next (Raptorpicks reported the same three unreachable tiles 131 times).
    cleared = ((controller.a.get('watchdog') or {}).get('cleared_tiles') or {})
    left_rooms = []
    # 0.100.113: a room left as unreachable is tried again after a game day, three times at most (the ground may have
    # been only waiting behind other digging, as Brassvessels' main hall was); its tiles' clear counts start afresh.
    now_tick = game_now(snapshot)
    recheck_lost(controller, memory, records, now_tick)
    for name, rec in list(records.items()):
        if rec.get('status') == 'skipped' and (rec.get('why') == 'set_aside' or (rec.get('why') == 'unreachable' and rec.get('retries', 0) < 3)) \
                and now_tick - rec.get('skipped_at', now_tick - 1200) >= 1200:
            for t in (plan.get(name) or {}).get('tiles') or []:
                cleared.pop('%d,%d,%d' % (t['x'], t['y'], t['z']), None)
            records[name] = {'status': None, 'retries': rec.get('retries', 0) + 1}
            records.pop(name)
            memory.setdefault('unreachable_retries', {})[name] = rec.get('retries', 0) + 1
            controller.loop.event('room_retried', room=name, tries=rec.get('retries', 0) + 1)
    if cleared:
        for name in list(want):
            if (records.get(name) or {}).get('status') != 'digging':
                continue
            hits = sum(1 for t in (plan.get(name) or {}).get('tiles') or []
                       if cleared.get('%d,%d,%d' % (t['x'], t['y'], t['z']), 0) >= 2)
            if hits >= 3:
                records[name] = dict(records.get(name) or {}, status='skipped', why='unreachable', skipped_at=game_now(snapshot),
                                     retries=(memory.get('unreachable_retries') or {}).get(name, 0))
                want.remove(name)
                left_rooms.append(name)
                controller.loop.event('room_left_unreachable', room=name, tiles=hits)
    active, digging, stalled_now = [], 0, []
    limit = crews(snapshot.get('citizens', 0))
    from fortress_seasoncouncil import choice  # The season's council may hold the crews back (0.75.0).
    if choice(skills, 'focus') != 'building':
        limit = max(1, min(limit, int(choice(skills, 'crews', limit) or limit)))
    limit += memory.get('crew_bonus', 0)  # More rooms at once, by a way round (0.100.121).
    held_back = 0
    # 0.100.391: the miners never stand waiting for the next look. Hallcages' three dug seventy tiles in a day and stood idle
    # for four, for one room of eighty was marked at a time: while less than two days' work is marked the next room is too.
    diggers = ((controller.a.get('watchdog') or {}).get('dig') or {}).get('miners') or 1
    enough, marked = memory.get('dig_ahead', DIG_AHEAD) * min(diggers, 8), 0

    def tiles_left(n):
        left = (records.get(n) or {}).get('left')
        spec = plan.get(n) or {}
        return left if left is not None else len(spec.get('tiles') or []) + sum(len(c.get('tiles') or []) for c in spec.get('cells') or [])

    # 0.100.290: finished rooms are looked over a few at a time, each about once a game day, not all on every pass: with
    # 177 rooms the pass sent 1.2 MB and held the game still for 5-6 seconds every cycle (owner, 2026-12-20: "the game
    # seems to be stalling every couple of seconds").
    done_seen = memory.setdefault('done_checked', {})
    turn = {n for n in want if (records.get(n) or {}).get('respace_turn')}   # 0.100.467: the hall being set out anew, on every pass
    done_due = sorted((n for n in want if (records.get(n) or {}).get('status') == 'done'
                       and not (0 <= (now_tick or 0) - done_seen.get(n, -10 ** 9) < DONE_RECHECK)),
                      key=lambda n: done_seen.get(n, -10 ** 9))[:DONE_PER_PASS]
    for n in done_due:
        done_seen[n] = now_tick or 0
    done_due = set(done_due) | {n for n in turn if (records.get(n) or {}).get('status') == 'done'}
    for name in want:
        status = (records.get(name) or {}).get('status')
        if status == 'done' and name not in done_due:
            continue
        if status in ('furnishing', 'done'):
            active.append(name)
        elif status == 'digging' and stalled(memory, name, now_tick):
            # Stalled: its marks stay, but its crew goes to the next room (0.100.116).
            if held_back < limit + 2:
                active.append(name)
                held_back += 1
            entry = memory['progress'][name]
            if not entry.get('told'):
                entry['told'] = True
                controller.loop.event('room_stalled', room=name, since=entry.get('at'), left=(records.get(name) or {}).get('left'))
                stalled_now.append(name)
        elif digging < limit or (digging < limit + 3 and 0 < marked < enough):
            active.append(name)
            digging += 1
            marked += tiles_left(name)
    memory['dig_backlog'] = sum(tiles_left(n) for n in want if (records.get(n) or {}).get('status') in (None, 'digging'))
    if digging == 0 and held_back == 0:
        # Nothing new to dig: say once a month what the fort waits for (0.100.116).
        month = (now_tick or 0) // RECHECK
        if memory.get('idle_told') != month:
            memory['idle_told'] = month
            waiting = sorted(memory.get('unplaced') or [])
            lost_now = sorted(n for n, r in records.items() if (r or {}).get('status') in ('flooded', 'breached'))
            controller.loop.event('build_idle', unplaced=waiting, lost=lost_now[:20])
    if not active:
        # 0.100.454: with no room to dig the pass ended here, and the ore was never looked at just when the miners were free.
        said = None
        if quartered == 'full' and records.get('deep_hall'):
            try:
                said = old_walls(controller, snapshot, memory, plan, quarry_plan)
            except Exception as exc:
                controller.loop.event('prospect_failed', error=str(exc)[:300])
        controller.loop.save()
        return 'Rooms: %s.' % said if said else None
    if 'burial_hall' in active:  # Its shape is kept once begun.
        from fortress_burial import remember
        remember(skills, dict(records, burial_hall={'status': 'digging'}))
    # 0.100.342 (owner 2026-12-21 19:14 and 19:26): every planned room's zone lies inside its walls, never through a corridor.
    # The whole plan is checked once for each new set of records; what breaks the rule is told (the enclose service closes
    # what the map shows open). The generators of new floors are held to it by tests/test_fortress_zone_rules.py.
    zone_key = '%d:%d' % (len(plan), sum(len(r.get('zones') or []) + len(r.get('cells') or []) for r in plan.values()))
    if memory.get('zone_rules_key') != zone_key:
        from fortress_layout_rules import zone_breaches
        found = zone_breaches(plan)
        memory['zone_rules_key'] = zone_key
        memory['zone_breaches'] = [dict(b, status=(records.get(b['room']) or {}).get('status')) for b in found[:40]]
        controller.loop.event('zone_rules_checked', rooms=len(plan), breaches=len(found),
                              examples=memory['zone_breaches'][:8])
    # Each room is decorated after the character it was begun under (fortress_variety).
    from fortress_variety import dress
    specs = dress(skills, [plan[n] for n in active], records, memory, game_now(snapshot))
    specs = [dining_supplies(one_seat(sp)) for sp in specs]   # 0.100.174: food, drink and goblet chests in every dining hall.
    # 0.100.175: the room being polished is walled by the polish alone. The bedrooms' own re-walling put up walls of
    # any stone (blocks out of reach among them) in the ring polish had just dug; polish took them down as unreachable,
    # and the two undid each other every minute (city rulers 3, 14 walls, for an hour).
    cur = (skills.get('polish') or {}).get('current') or {}
    if cur.get('phase') in ('dig', 'build'):
        specs = [dict(sp, polishing=True) if sp.get('name') == cur.get('room') else sp for sp in specs]
    if memory.get('smooth_later') and memory.get('dig_backlog', 0) > enough:   # fortress_bottleneck's lever (0.100.393)
        specs = [dict(sp, finish=False) if sp.get('finish') else sp for sp in specs]
    state = rooms(controller.steward, snapshot, specs, designate=True)
    timing = state.get('timing') or {}
    memory['timing'] = dict(timing, rooms=len(specs))  # 0.100.289
    if (timing.get('wall') or 0) >= 2:
        controller.loop.event('rooms_slow', rooms=len(specs), **timing)
    messages = list(messages_pre)
    for name in left_rooms:
        messages.append('%s is left: nobody can reach its ground' % label(name, plan))
    for name in stalled_now:
        messages.append('%s has not moved for two days; its marks stay, and the crew goes on to the next room' % label(name, plan))
    from fortress_levelplan import NAMES as PLAN_NAMES
    for level in new_levels:  # Rule 6: each new level after the leader of the day.
        messages.append('a new level of the main fortress (%s) is laid out as %s: %s' % (
            level.get('where', 'below'), PLAN_NAMES.get(level['plan'], level['plan']), level['why']))
    if met:  # A shaft beside the cavern that met it in turn: the next attempt, further off (0.74.0).
        from fortress_deep import advance, column
        for name in active:
            if __import__('fortress_deep').is_shaft(name) and (state['rooms'].get(name) or {}).get('status') in ('breached', 'flooded'):
                records[name] = state['rooms'][name]
        new = advance(skills, records, quarry_plan, met)
        if new:
            controller.loop.event('deep_shaft_moved', attempt=new)
            messages.append('the shaft beside the cavern met open ground; a new one is begun %d levels down, further off' % (
                new.get('depth_before', 0)))
    # Aquifer faces dug out and walled (0.100.107).
    sealed = {n: (state['rooms'].get(n) or {}).get('aquifer') for n in active if (state['rooms'].get(n) or {}).get('aquifer')}
    planned = sum((s or {}).get('walls_planned', 0) for s in sealed.values())
    if planned:
        controller.loop.event('aquifer_walled', rooms=sealed)
        messages.append('%d aquifer faces beside the new rooms are walled with built walls, so no water seeps in (%s)' % (
            planned, ', '.join(label(n, plan) for n in sorted(sealed))))
    walled = {n: (state['rooms'].get(n) or {}).get('walls', 0) for n in active}
    walled = {n: w for n, w in walled.items() if w}
    if walled:
        controller.loop.event('bedroom_walls', rooms=walled)
        messages.append('%d open sides of bedrooms are walled again (%s)' % (
            sum(walled.values()), ', '.join(label(n, plan) for n in sorted(walled))))
    records_before = {n: dict(records.get(n) or {}) for n in active}
    for name in active:
        new = state['rooms'].get(name)
        if not new:
            continue
        old = (records.get(name) or {}).get('status')
        records[name] = new
        note_progress(memory, name, new, game_now(snapshot))
        if new.get('trimmed') and new.get('trimmed') != (records_before.get(name) or {}).get('trimmed'):
            controller.loop.event('mine_trimmed', room=name, dropped=new['trimmed'])
            messages.append('the gallery of %s stops short of water: %d of its tiles are left undug' % (label(name, plan), new['trimmed']))
        if name in MINES and new.get('status') == 'breached' and quartered:   # 0.100.397: no hall of the main fortress into it.
            memory['quarter_floor'] = mine_z(quarry_plan) - (MINES.index(name) + 1)
        if (name in MINES or __import__('fortress_deep').is_shaft(name)) and name not in memory.setdefault('mine_at', {}):
            memory['mine_at'][name] = game_now(snapshot)
        if new['status'] != old:
            controller.loop.event('room_progress', room=name, status=new['status'], detail=new)
            called = label(name, plan)
            text = {'digging': 'digging %s' % called, 'furnishing': '%s is dug and being fitted out' % called,
                    'done': '%s is finished' % called,
                    'flooded': 'water was found where %s was planned; it is left alone' % called,
                    'skipped': 'the ground for %s is already dug open; it is left as it is' % called,
                    'breached': 'the miners met %s at %s; the mine stops there and a hatch will be locked over the stair above it' % (
                        new.get('breach') or 'open ground', called)}[new['status']]
            messages.append(text)
    from fortress_seasoncouncil import choice as season_choice
    veins = season_choice(skills, 'veins', 'all')  # The season's council: which veins to follow (0.75.0).
    if quarry_plan.get('quarry_z') and quarry_plan.get('start') and records.get('deep_hall') and veins != 'none':
        try:  # Follow the ore and gems the digging has uncovered.
            # The quarter's levels are left as planned: no vein is followed through them (0.100.90).
            found = {'ore': 0, 'gems': 0, 'marked': 0, 'kinds': {}} if quartered == 'full' else \
                prospect(controller.steward, snapshot, box(quarry_plan), keep, veins)
            deepest = max([i for i, name in enumerate(MINES, 1) if name in records] or [0])
            if met:  # Nothing is followed on the cavern's level or the sealed one above it.
                deepest = min(deepest, met - 2)
            if deepest:  # The mine's levels, under the workshop street only (the homes below keep their walls).
                base = mine_z(quarry_plan)
                area = dict(box(quarry_plan), x1=quarry_plan['start']['x'] + (-34 if quartered else 41),
                            z1=base - deepest, z2=base - 1)
                below = prospect(controller.steward, snapshot, area, keep, veins)
                kinds = dict(found.get('kinds') if isinstance(found.get('kinds'), dict) else {})
                kinds.update(below.get('kinds') if isinstance(below.get('kinds'), dict) else {})
                found = {'ore': found.get('ore', 0) + below.get('ore', 0), 'gems': found.get('gems', 0) + below.get('gems', 0),
                         'marked': found.get('marked', 0) + below.get('marked', 0), 'kinds': kinds}
            # 0.100.305 (owner 2026-12-20 22:47: "when digging the exploratory grid pattern in the deep, we should use the
            # auto mine minerals (apply that to the mineral tiles found once the initial grid is done) and let the dwarves
            # mine those veins automatically"): each finished search grid's ore and gems are marked with the game's own
            # automated vein and gem mining, so the miners follow each vein on as it opens.
            from fortress_deep import grids as deep_grids
            gdone = memory.setdefault('grid_auto', {})   # Once a grid's veins carry the auto mark the game follows them on.
            gleft = 4                                     # A few grids a pass: each is a call into the game.
            for gname, groom in deep_grids(skills, records).items():
                if (records.get(gname) or {}).get('status') != 'done' or gname in gdone or gleft <= 0:
                    continue
                gleft -= 1
                gdone[gname] = game_now(snapshot)
                gt = groom.get('tiles') or []
                if not gt:
                    continue
                garea = {'x1': min(t['x'] for t in gt) - 1, 'x2': max(t['x'] for t in gt) + 1,
                         'y1': min(t['y'] for t in gt) - 1, 'y2': max(t['y'] for t in gt) + 1,
                         'z1': gt[0]['z'], 'z2': gt[0]['z']}
                got = prospect(controller.steward, snapshot, garea, keep, veins, auto=True)
                if got.get('marked') or got.get('auto'):
                    controller.loop.event('grid_veins_auto', grid=gname, marked=got.get('marked'), auto=got.get('auto'),
                                          kinds=got.get('kinds'))
                    found['marked'] = found.get('marked', 0) + (got.get('marked') or 0)
                    kinds = dict(found.get('kinds') if isinstance(found.get('kinds'), dict) else {})
                    kinds.update(got.get('kinds') if isinstance(got.get('kinds'), dict) else {})
                    found['kinds'] = kinds
            if found.get('marked'):
                controller.loop.event('veins_followed', found=found)
                kinds = found.get('kinds') if isinstance(found.get('kinds'), dict) else {}
                messages.append('the miners follow %d newly seen tiles of ore and gems (%s)' % (
                    found['marked'], ', '.join(sorted(k.lower().replace('_', ' ') for k in kinds)[:5])))
            memory['veins'] = found
        except Exception as exc:
            controller.loop.event('prospect_failed', error=str(exc))
    if quartered == 'full' and records.get('deep_hall'):
        try:    # 0.100.455: whatever the council says of veins: what the smelters lack is dug, and the rest only if it wants it
            said = old_walls(controller, snapshot, memory, plan, quarry_plan)
            if said:
                messages.append(said)
        except Exception as exc:
            controller.loop.event('prospect_failed', error=str(exc)[:300])
    try:  # The grand city: its style after the leader, its site once the mine has found one.
        from fortress_city import step as city_step
        said = city_step(controller, snapshot)
        if said:
            messages.append(said[0].lower() + said[1:] if not said.startswith('City') else said)
    except Exception as exc:
        controller.loop.event('city_failed', error=str(exc))
    try:  # Rooms polished one at a time: walls of blocks, engraved (0.100.166).
        from fortress_polish import step as polish_step
        said = polish_step(controller, snapshot, plan, records)
        if said:
            messages.append(said)
    except Exception as exc:
        controller.loop.event('polish_failed', error=str(exc)[:300])
    try:  # Repairs of levels dug before the owner's wall rules (0.100.74).
        from fortress_repairs import step as repairs_step
        said = repairs_step(controller, snapshot)
        if said:
            messages.append(said)
    except Exception as exc:
        controller.loop.event('repair_failed', error=str(exc)[:300])
    memory['wanted'] = want
    memory['gate'] = plan['gate']['furniture'][0]
    hall = next((n for n in ('drill1', 'drill2', 'drill3') if (records.get(n) or {}).get('status') == 'done' and plan.get(n)), None)
    barracks = (plan.get(hall) or plan.get('barracks_hall') or plan['barracks'])['zones'][0]
    from fortress_drill import barracks as training_room  # The drill hall once it stands (0.99.0).
    memory['barracks'] = training_room(skills, records, {k: barracks[k] for k in ('x', 'y', 'z')})
    controller.loop.save()
    return ('Rooms: ' + '; '.join(messages) + '.') if messages else None


def furniture_needed(controller):
    """Furniture the planned rooms still wait for, by stock name, for the stock table."""
    records = ((controller.a.get('skills') or {}).get('rooms') or {}).get('rooms') or {}
    stock = {'Bed': 'bed', 'Table': 'table', 'Chair': 'chair', 'Door': 'door', 'Box': 'chest',
             'Cabinet': 'cabinet', 'Coffin': 'coffin', 'Hatch': 'hatch',
             'Statue': 'statue', 'Slab': 'slab', 'Weaponrack': 'weaponrack', 'Armorstand': 'armorstand',
             'Chain': 'chain', 'Bookcase': 'bookcase'}
    need = {}
    for name, record in records.items():
        if record.get('status') != 'furnishing':
            continue
        missing = record.get('missing')
        if name == 'farmwork' and isinstance(missing, dict) and missing.get('Workshop'):
            need['quern'] = 1  # The quern is built from a quern, which the stoneworker makes.
        for kind, count in (missing.items() if isinstance(missing, dict) else []):
            if kind in stock:
                need[stock[kind]] = need.get(stock[kind], 0) + count
    return need
