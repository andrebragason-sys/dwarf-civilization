"""The fort's character at work: the variety system, parts 2 to 5.

The profile (fortress_character, part 1) is read here and turned into small,
bounded nudges. Every nudge has a fixed range, so no character can starve the
fort, empty its squads or stop a survival step, and the owner's rules stand
(one squad per 33 dwarves, ten spare iron pieces at least, the food floor,
the population cap).

  materials    statues and memorial slabs of the leaders' favourite stone
               when the fort has it (direct_jobs.lua, `favourite_stone`);
  decoration   a room begun under a character of splendour 65 or more is
               engraved all over, not only along its walls; a fort of thrift
               (35 or less) leaves its working rooms rough (the grand city is
               always finished, as the owner asked);
  stocks       crafts, furniture and goblets scaled 0.75 to 1.5;
  military     spare iron kit 10 to 15 pieces of each kind;
  depth        a mine level every 14 to 42 days (28 at the middle);
  build order  the institution projects and the great works lean towards
               the character (fortress_institutions, fortress_greatworks).

The owner's rule on change: a new character shapes what is begun from then on;
a room keeps the character it was begun under (`skills.rooms.styled`).
"""


def profile(skills):
    return ((skills or {}).get('character') or {}).get('profile') or {}


def lean(skills, name):
    """A leaning as -1 (its low pole) .. 0 (middle, or unknown) .. 1 (its high pole)."""
    value = (profile(skills).get('leanings') or {}).get(name)
    if value is None:
        return 0.0
    return max(-1.0, min(1.0, (value - 50) / 50.0))


def favourite(skills, kind):
    return (profile(skills).get('favourites') or {}).get(kind)


STOCK_LEANING = {'crafts': 'splendour', 'table': 'company', 'chair': 'company', 'goblet': 'company',
                 'cabinet': 'splendour', 'chest': 'splendour'}


def stock_scale(skills, key):
    """0.75 .. 1.5 for the stocks a leaning cares about, 1.0 for the rest."""
    leaning = STOCK_LEANING.get(key)
    if not leaning:
        return 1.0
    x = lean(skills, leaning)
    base = 1.0 + (0.5 * x if x > 0 else 0.25 * x)
    from fortress_seasoncouncil import choice  # The season's council's scale for this kind of goods (0.75.0).
    group = {'crafts': 'trade_goods', 'goblet': 'drinkware'}.get(key, 'furniture')
    # 0.100.266: the world council's export choice (fortress_world) raises the crafts a quarter when it is crafts.
    world = ((skills.get('world') or {}).get('choices') or {}).get('exports')
    bonus = 1.25 if (key == 'crafts' and world == 'crafts') else 1.0
    return round(max(0.5, min(2.0, base * bonus * float(choice(skills, group, 1) or 1))), 3)


def reserve(skills, base=10):
    """Spare iron pieces of each kind: never under the owner's ten; up to fifteen for a martial fort
    or a season the council set to military (0.75.0)."""
    from fortress_seasoncouncil import choice
    extra = 3 if choice(skills, 'focus') == 'military' else 0
    return base + min(5, max(0, int(round(5 * lean(skills, 'arms')))) + extra)


def mine_pace(skills, base):
    """Ticks between mine levels: a delver's fort digs faster, a builder's slower (half to one and a half);
    the season's council may hurry or slow it by a quarter (0.75.0)."""
    from fortress_seasoncouncil import choice
    factor = {'faster': 0.75, 'slower': 1.25}.get(choice(skills, 'mine_pace'), 1.0)
    return int(base * (1.0 - 0.5 * lean(skills, 'depth')) * factor)


def institution_bias(skills, order):
    """The council's default order of institution projects, leaning to the character.
    Each project gets a pull from the leanings that care about it; ties keep the old order."""
    pull = {'justice': lean(skills, 'ways') + lean(skills, 'arms'),
            'hall_staff': lean(skills, 'company') + lean(skills, 'learning') + lean(skills, 'faith'),
            'petitions': lean(skills, 'company'),
            'refuse': 0.0, 'hospital_supplies': 0.0,
            'nobles': lean(skills, 'splendour') + lean(skills, 'ways'),
            'guildhalls': lean(skills, 'splendour') + lean(skills, 'learning'),
            'pastures': -lean(skills, 'depth')}
    return sorted(order, key=lambda k: (-round(pull.get(k, 0.0), 2), order.index(k)))


def dress(skills, specs, records, memory, now):
    """The rooms about to be worked on (`specs`): a room not yet begun is stamped
    with the character it is begun under, and every room is decorated by its
    own stamp. Rooms begun before 0.69.0 have no stamp and keep what they had."""
    styled = memory.setdefault('styled', {})
    prof = profile(skills)
    history = (skills.get('character') or {}).get('history') or [{}]
    current = {'since': history[-1].get('since'), 'splendour': (prof.get('leanings') or {}).get('splendour', 50)}
    out = []
    for room in specs:
        name = room.get('name')
        stamp = styled.get(name)
        if stamp is None and prof and (records.get(name) or {}).get('status') is None:
            stamp = styled[name] = dict(current, at=now)
        room = dict(room)
        from fortress_seasoncouncil import choice  # The season's council may set the decoration (0.75.0).
        decoration = choice(skills, 'decoration', 'character')
        if stamp is not None and stamp.get('at') == now and decoration in ('everywhere', 'walls'):
            stamp['splendour'] = 80 if decoration == 'everywhere' else 50
        if stamp and not room.get('mine'):
            if stamp.get('splendour', 50) >= 65:
                room['engrave_all'] = True
            elif stamp.get('splendour', 50) <= 35 and not room.get('city') and not room.get('great'):
                room['finish'] = False
        out.append(room)
    return out
