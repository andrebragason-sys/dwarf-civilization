"""The civic floor: the fort's institutions that need a place (0.70.0).

One level above the great works (two above the grand city's public floor), in
the city's own wing pattern, around the same stair:

  wing 1  the jail: a Dungeon zone (quickfort `j`) with six iron chains, where
          the sheriff and the captain of the guard hold the convicted;
  wing 2  the refuse stockpile (quickfort `y`), deep and far from the halls,
          so rotting refuse and bodies trouble nobody (miasma and "saw a dead
          body" were among the fort's commonest bad thoughts); dug first;
  wings 3-4 kept for the guildhalls the petitions ask for (0.71.0).

The refuse stockpile is wanted first, then the jail, once the fort is safe (the city's survival
check without beds) and there is stone to work.
"""

JAIL_CHAINS = [(a, b) for a in (-4, 0, 4) for b in (4, 10)]


def floor_z(skills):
    site = ((skills.get('city') or {}).get('site') or {})
    return site.get('top_z') + 2 if site.get('top_z') else None


def layout(skills):
    city = skills.get('city') or {}
    style = city.get('style') or {}
    start = ((skills.get('quarry') or {}).get('plan') or {}).get('start')
    z = floor_z(skills)
    if not (z and style.get('plan') and start):
        return {}
    from fortress_city import slots
    entries, street = slots(style['plan'])
    cx, cy = start['x'] + 52, start['y']
    world = lambda u, v: {'x': cx + u, 'y': cy + v, 'z': z}
    tiles = [world(u, v) for (u, v) in sorted(street) if (u, v) != (0, 0)]
    for eu, ev, ou, ov in entries:
        su, sv = (1, 0) if ou == 0 else (0, 1)
        tiles += [world(eu + a * su, ev + a * sv) for a in (-1, 0, 1) if (eu + a * su, ev + a * sv) not in street]
    rooms = {'civic_streets': {'name': 'civic_streets', 'tiles': [dict(world(0, 0), dig='UpDownStair')] + tiles,
                               'civic': True, 'finish': True, 'label': 'the streets of the civic floor'}}

    def wing(slot, name, label, zone, furniture, pile=None):
        eu, ev, ou, ov = entries[slot]
        su, sv = (1, 0) if ou == 0 else (0, 1)
        at = lambda a, b: world(eu + a * su + b * ou, ev + a * sv + b * ov)
        cells = [at(a, b) for b in range(1, 14) for a in range(-6, 7)]
        xs, ys = [c['x'] for c in cells], [c['y'] for c in cells]
        area = {'x': min(xs), 'y': min(ys), 'z': z, 'w': max(xs) - min(xs) + 1, 'h': max(ys) - min(ys) + 1}
        rooms[name] = {'name': name, 'tiles': cells, 'civic': True, 'finish': True, 'label': label,
                       'zones': [dict(area, code=zone[0], type=zone[1])] if zone else [],
                       'furniture': [dict(at(a, b), type=t) for t, a, b in furniture]}
        if pile:
            rooms[name]['stockpiles'] = [dict(area, code=pile)]

    wing(0, 'civic_jail', 'the jail', ('j', 'Dungeon'), [('Chain', a, b) for a, b in JAIL_CHAINS])
    # Refuse (0.71.0): a refuse stockpile (quickfort `y`: refuse, bodies, bones), not a dump
    # zone: a dump only takes what is marked for dumping, and the fort had no refuse pile at all.
    wing(1, 'civic_dump', 'the refuse stockpile', None, [], pile='y')
    # Guildhalls (0.74.0) for the guilds whose petitions were accepted, in the last two wings.
    hall = [(t, a + d, b) for b in (4, 9) for a in (-3, 3) for t, d in (('Table', 0), ('Chair', 1))] + \
           [('Statue', a, b) for a, b in ((-5, 2), (5, 2), (-5, 12), (5, 12))] + [('Box', 0, 12), ('Cabinet', 0, 2)]
    for n, profession in enumerate(((skills.get('petitions') or {}).get('guilds') or [])[:2]):
        wing(2 + n, 'civic_guild%d' % (n + 1), 'the guildhall of the %s' % profession.lower().replace('_', ' '),
             ('m{location=guildhall profession=%s}' % profession, 'MeetingHall'), hall)
    return rooms


def wanted_order(skills):
    """The civic rooms: the refuse stockpile first (the owner asked for the refuse
    to be cleared, 2026-12-07 19:31), then the jail."""
    return ['civic_streets', 'civic_dump', 'civic_jail', 'civic_guild1', 'civic_guild2']
