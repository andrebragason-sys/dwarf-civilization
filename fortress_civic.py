"""The civic floor: the fort's institutions that need a place (0.70.0).

One level above the great works (two above the grand city's public floor), in
the city's own wing pattern, around the same stair:

  wing 1  the jail: a Dungeon zone (quickfort `j`) with six iron chains, where
          the sheriff and the captain of the guard hold the convicted;
  wing 2  the refuse stockpile (quickfort `y`), deep and far from the halls,
          so rotting refuse and bodies trouble nobody (miasma and "saw a dead
          body" were among the fort's commonest bad thoughts); dug first;
  wings 3-4 kept for the guildhalls the petitions ask for (0.71.0); more
          guildhalls on a guild floor of their own above the burial floor (0.77.0).

The refuse stockpile is wanted first, then the jail, once the fort is safe (the city's survival
check without beds) and there is stone to work.
"""

JAIL_CHAINS = [(a, b) for a in (-4, 0, 4) for b in (4, 10)]


def floor_z(skills):
    site = ((skills.get('city') or {}).get('site') or {})
    return __import__('fortress_city').stack_z(skills, 2)  # 0.100.157: above the city, or below it.


# Guildhalls (0.77.0): a hall for every guild that has asked for one. The first
# two in the civic floor's spare wings; the next four on a guild floor of their
# own, four levels above the city's public floor (above the burial floor).
MAX_GUILDS = 5  # The guild floor's last wing is a second refuse pile (0.94.0).
HALL = [(t, a + d, b) for b in (4, 9) for a in (-3, 3) for t, d in (('Table', 0), ('Chair', 1))] + \
       [('Statue', a, b) for a, b in ((-5, 2), (5, 2), (-5, 12), (5, 12))] + [('Box', 0, 12), ('Cabinet', 0, 2)]
# What each craft shows in its hall, beyond the tables, chairs and statues.
CRAFT = {'METALSMITH': [('Weaponrack', -5, 7), ('Armorstand', 5, 7)], 'WEAPONSMITH': [('Weaponrack', -5, 7), ('Weaponrack', 5, 7)],
         'ARMORER': [('Armorstand', -5, 7), ('Armorstand', 5, 7)], 'BLACKSMITH': [('Weaponrack', -5, 7), ('Armorstand', 5, 7)],
         'STONEWORKER': [('Statue', -5, 7), ('Statue', 5, 7)], 'MASON': [('Statue', -5, 7), ('Statue', 5, 7)],
         'ENGRAVER': [('Slab', -5, 7), ('Slab', 5, 7)], 'STONECRAFTER': [('Cabinet', -5, 7), ('Cabinet', 5, 7)],
         'CRAFTSMAN': [('Cabinet', -5, 7), ('Cabinet', 5, 7)], 'JEWELER': [('Cabinet', -5, 7), ('Cabinet', 5, 7)],
         'GEM_CUTTER': [('Cabinet', -5, 7), ('Cabinet', 5, 7)], 'WOODWORKER': [('Table', -5, 7), ('Table', 5, 7)],
         'CARPENTER': [('Table', -5, 7), ('Table', 5, 7)], 'BOWYER': [('Weaponrack', -5, 7), ('Weaponrack', 5, 7)]}


def guild_z(skills):
    site = ((skills.get('city') or {}).get('site') or {})
    return __import__('fortress_city').stack_z(skills, 4)  # 0.100.157


def guilds(skills):
    """The guilds the civic floor builds a guildhall for (0.100.224): those granted a hall that found no finished hall
    free (fortress_petitions keeps them in 'civic_guilds', in order, never removed, so a wing keeps its guild). Before,
    every guild that had ever asked was listed, refused ones too, and four of the five already had halls."""
    p = skills.get('petitions') or {}
    if 'civic_guilds' in p:
        return list(dict.fromkeys(p['civic_guilds']))[:MAX_GUILDS]
    return list(dict.fromkeys(p.get('guilds') or []))[:MAX_GUILDS]


def layout(skills):
    city = skills.get('city') or {}
    style = city.get('style') or {}
    start = __import__('fortress_rooms').deep_start(skills)  # 0.100.156: the stair in use.
    z = floor_z(skills)
    if not (z and style.get('plan') and start):
        return {}
    from fortress_floorplans import version, civic_v2
    if version(skills, 'civic') == 2:  # 0.100.97: the civic and guild floors on approved plans.
        return civic_v2(skills)
    from fortress_city import slots
    entries, street = slots(style['plan'])
    cx, cy = __import__('fortress_rooms').mine_x(skills, start), start['y']
    rooms = {}

    def streets(name, zz, label):
        world = lambda u, v: {'x': cx + u, 'y': cy + v, 'z': zz}
        tiles = [world(u, v) for (u, v) in sorted(street) if (u, v) != (0, 0)]
        for eu, ev, ou, ov in entries:
            su, sv = (1, 0) if ou == 0 else (0, 1)
            tiles += [world(eu + a * su, ev + a * sv) for a in (-1, 0, 1) if (eu + a * su, ev + a * sv) not in street]
        rooms[name] = {'name': name, 'tiles': [dict(world(0, 0), dig='UpDownStair')] + tiles,
                       'civic': True, 'finish': True, 'label': label}

    def wing(slot, name, label, zone, furniture, pile=None, zz=z):
        world = lambda u, v: {'x': cx + u, 'y': cy + v, 'z': zz}
        eu, ev, ou, ov = entries[slot]
        su, sv = (1, 0) if ou == 0 else (0, 1)
        at = lambda a, b: world(eu + a * su + b * ou, ev + a * sv + b * ov)
        cells = [at(a, b) for b in range(1, 14) for a in range(-6, 7)]
        xs, ys = [c['x'] for c in cells], [c['y'] for c in cells]
        area = {'x': min(xs), 'y': min(ys), 'z': zz, 'w': max(xs) - min(xs) + 1, 'h': max(ys) - min(ys) + 1}
        rooms[name] = {'name': name, 'tiles': cells, 'civic': True, 'finish': True, 'label': label,
                       'zones': [dict(area, code=zone[0], type=zone[1])] if zone else [],
                       'furniture': [dict(at(a, b), type=t) for t, a, b in furniture]}
        if pile:
            rooms[name]['stockpiles'] = [dict(area, code=pile)]

    streets('civic_streets', z, 'the streets of the civic floor')
    # The jail on a floor of its own (0.100.2; the owner: "the dungeon is always on its own
    # floor"): once fortress_justice has chosen its level, the civic floor keeps no jail.
    if not (skills.get('justice') or {}).get('jail_z'):
        wing(0, 'civic_jail', 'the jail', ('j', 'Dungeon'), [('Chain', a, b) for a, b in JAIL_CHAINS])
    # Refuse (0.71.0): a refuse stockpile (quickfort `y`: refuse, bodies, bones), not a dump
    # zone: a dump only takes what is marked for dumping, and the fort had no refuse pile at all.
    wing(1, 'civic_dump', 'the refuse stockpile', None, [], pile='y')
    # Guildhalls (0.74.0; 0.77.0 for every guild that asks, up to six).
    asked = guilds(skills)
    gz = guild_z(skills)
    if gz:
        streets('guild_streets', gz, 'the streets of the guild floor')
        # A second refuse pile (0.94.0): the first was full (169 of 169 tiles), and
        # some 250 bodies and pieces lay rotting on the stone quarter's floor.
        wing(3, 'civic_dump2', 'a second refuse stockpile', None, [], pile='y', zz=gz)
        # Dug first (0.94.1): the first pile is full and bodies lie on the working floors.
        rooms['guild_streets']['urgent'] = rooms['civic_dump2']['urgent'] = True
    for n, profession in enumerate(asked):
        slot, zz = (2 + n, z) if n < 2 else (n - 2, gz)
        wing(slot, 'civic_guild%d' % (n + 1), 'the guildhall of the %s' % profession.lower().replace('_', ' '),
             ('m{location=guildhall profession=%s}' % profession, 'MeetingHall'), HALL + CRAFT.get(profession, []), zz=zz)
    return rooms


def wanted_order(skills):
    """The civic rooms: the refuse stockpile first (the owner asked for the refuse
    to be cleared, 2026-12-07 19:31), then the jail."""
    return ['civic_streets', 'civic_dump', 'civic_jail', 'guild_streets', 'civic_dump2', 'civic_guild1', 'civic_guild2'] + \
        ['civic_guild%d' % n for n in range(3, MAX_GUILDS + 1)]


# 0.100.213: the civic halls' furniture is edited in layouts/editor.html (type "civichalls" in layouts/layouts.js): the
# jail ("jail": its chains), what every guildhall holds ("guildhall") and what each craft adds (keyed by profession).
# The lists are changed in place, since the floor plans import them by name. A hall whose pieces fall outside it or
# on top of each other (a craft's extras checked together with the guildhall's own) keeps the built-in furniture.
BUILTIN_JAIL = list(JAIL_CHAINS)
BUILTIN_HALL = list(HALL)
BUILTIN_CRAFT = {k: list(v) for k, v in CRAFT.items()}


def from_files(path=None):
    from fortress_layout_bundle import entries, hall_problems
    JAIL_CHAINS[:] = BUILTIN_JAIL
    HALL[:] = BUILTIN_HALL
    CRAFT.clear()
    CRAFT.update({k: list(v) for k, v in BUILTIN_CRAFT.items()})
    found = entries('civichalls', path)
    if found is None:
        return
    by = {str(e.get('key')): [tuple(f) for f in e.get('furniture') or []] for e in found}
    if 'jail' in by and not hall_problems(by['jail']):
        JAIL_CHAINS[:] = [(f[1], f[2]) for f in by['jail'] if f[0] == 'Chain']
    if 'guildhall' in by and not hall_problems(by['guildhall']):
        HALL[:] = by['guildhall']
    crafts = {}
    for k, furniture in by.items():
        if k in ('jail', 'guildhall'):
            continue
        crafts[k.upper()] = furniture if not hall_problems(list(HALL) + furniture) else BUILTIN_CRAFT.get(k.upper(), [])
    if crafts:
        CRAFT.clear()
        CRAFT.update(crafts)


from_files()
