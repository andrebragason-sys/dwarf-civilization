"""The road to a dwarven civilization: 22 steps, scored from what the rules record.

Each step has checks. A check is True (seen done), False (not yet) or None
(the overseer cannot build or measure it yet: an honest gap, shown as such).
A step is 'done' when every check is True, 'under way' when at least one is,
'not started' when its checks are all False, and 'not built yet' when the
overseer has no rule for any of it. Nothing here is claimed from intentions:
only from the game facts the rule services have recorded.
"""
STEPS = [
    ('survey', 'Survey the embark and choose a site'),
    ('starter', 'A compact shelter below ground'),
    ('entrance', 'An entrance that can be closed'),
    ('food', 'Food, drink and seeds that last'),
    ('workshops', 'Workshops, management and trade'),
    ('care', 'Water, healing, burial and worship'),
    ('migrants', 'Room for migrants and early threats'),
    ('deep_survey', 'Survey the deep for the permanent city'),
    ('aquifer', 'Through the aquifer, sealed and dry'),
    ('city_core', 'Broad halls and a defensive core'),
    ('militia', 'A militia, armed and training'),
    ('well', 'Protected water inside the fortress'),
    ('neighborhood', 'The first permanent neighbourhood'),
    ('production', 'Industry moved to the deep city'),
    ('dining', 'A grand dining hall'),
    ('mist', 'A waterfall and mist promenade'),
    ('culture', 'Tavern, temples and guildhalls'),
    ('library', 'A library and scholars'),
    ('institutions', 'Hospital, administration and memorials'),
    ('defense', 'Layered defences, tested'),
    ('expansion', 'New districts as the city grows'),
    ('stable_city', 'A full year running by itself'),
]


def squads_kitted(autonomy):
    """(full squads with every member in full iron, squads the fort should have):
    the owner's count for the militia step (0.76.0). A squad counts when it has
    all the members it wants (ten once there are several) and each of them wore
    the whole iron kit at the season's count."""
    observation = autonomy.get('observation') or {}
    citizens = observation.get('citizens') or 0
    defence = (autonomy.get('skills') or {}).get('defence') or {}
    last = defence.get('last') or {}
    squads = last.get('squads') if isinstance(last.get('squads'), list) else []
    target = max(len(squads), 0 if citizens < 10 else max(1, min(6, citizens // 33)))
    iron = last.get('squad_iron') or ((defence.get('kit') or {}).get('squad_iron'))
    if isinstance(iron, dict):
        iron = [iron.get(str(i), iron.get(i, 0)) for i in range(1, len(squads) + 1)]
    full = [s for s in squads if s.get('members', 0) > 0 and s.get('members', 0) >= max(s.get('wanted', 0), 10 if len(squads) > 1 else 2)]
    if isinstance(iron, list) and len(iron) >= len(squads):
        kitted = sum(1 for s, worn in zip(squads, iron) if s in full and (worn or 0) >= s.get('members', 0))
    else:  # Before the first squad-by-squad count: whole squads' worth of dwarves in iron.
        kitted = min(len(full), int(last.get('in_iron', 0) or 0) // 10)
    return kitted, target


def checks(autonomy, directory=None):
    skills = autonomy.get('skills', {})
    observation = autonomy.get('observation') or {}
    citizens = observation.get('citizens') or 0
    supplies = observation.get('supplies') or {}
    core = skills.get('core') or {}
    last = core.get('last') or {}
    dorm = core.get('dorm') or {}
    shops = [w for w in (last.get('workshops') or {}).values() if isinstance(w, dict) and w.get('underground') and w.get('complete')]
    trade = skills.get('trade') or {}
    quarry = skills.get('quarry') or {}
    plan = quarry.get('plan') or {}
    defence = skills.get('defence') or {}
    squad = defence.get('squad') or {}
    holders = (skills.get('nobles') or {}).get('holders') or {}
    well = (skills.get('well') or {}).get('status') == 'working'
    rooms = (skills.get('rooms') or {}).get('rooms') or {}
    room_done = lambda name: (rooms.get(name) or {}).get('status') == 'done'
    from fortress_rooms import beds_built
    beds = beds_built(skills)
    room_started = lambda name: (rooms.get(name) or {}).get('status') in ('furnishing', 'done')
    laid_out = bool((skills.get('rooms') or {}).get('wanted') is not None)
    passed_year = False
    if directory is not None:
        try:
            passed_year = '"passed": true' in (directory / 'acceptance.jsonl').read_text(encoding='utf-8')
        except OSError:
            pass
    rooms_done = sum(1 for r in rooms.values() if r.get('status') == 'done')
    from fortress_metal import kit_missing
    metal = (skills.get('supply') or {}).get('metal') or {}
    kit = metal.get('kit') if isinstance(metal.get('kit'), dict) else {}
    members = squad.get('members', 0)
    in_iron = (defence.get('last') or {}).get('in_iron', 0)
    stone_rooms = [r for n, r in rooms.items() if n not in ('gate', 'dorm2', 'pantry', 'dining', 'barracks', 'tombs', 'dorm3')
                   and r.get('status') in ('furnishing', 'done')]
    polished = bool(stone_rooms) and all(r.get('smoothing') == 0 and r.get('engraving') == 0 for r in stone_rooms)
    shops_all = all(room_done(n) for n in ('foundry', 'smithy', 'works', 'kitchens', 'leather', 'cloth', 'farmwork',
                                           'ashery', 'bowyer', 'kilns', 'crafts'))
    from fortress_food import farms_short
    farms_enough = None if (skills.get('food') or {}).get('farm_tiles') is None else not farms_short(skills, citizens)
    city = skills.get('city') or {}
    city_done = lambda names: (all(room_done(n) for n in names) if city.get('site') else False)
    traded = bool(trade.get('traded'))
    if not traded and directory is not None:
        try:
            traded = '"confirmed"' in (directory / 'trade-screens.jsonl').read_text(encoding='utf-8')
        except OSError:
            pass
    furnished = core.get('status') == 'ready'
    books = (skills.get('books') or {}).get('last') or {}
    guild_halls = ['civic_guild%d' % (n + 1) for n in range(len((skills.get('petitions') or {}).get('guilds') or []))][:6]
    return {
        'survey': [('a site chosen for the first halls', bool(core.get('plan'))),
                   ('rooms laid out as a plan before they are dug', laid_out)],
        'starter': [('hall and office dug', core.get('status') in ('dug', 'ready')),
                    ('three workshops below ground', len(shops) >= 3),
                    ('a bed for every dwarf, up to eight', dorm.get('placed', 0) >= min(max(citizens, 1), dorm.get('slots', 8))),
                    ('the manager\'s office furnished', bool(furnished))],
        'entrance': [('a hatch that can shut the entrance', room_done('gate')),
                     ('an alarm that calls everyone inside', (rooms.get('gate') or {}).get('burrow') is not None)],
        'food': [('an underground farm plot', bool((core.get('farm') or {}).get('plot'))),
                 ('five drinks in store per dwarf', supplies.get('DRINK', 0) >= 5 * max(citizens, 1)),
                 ('a still brewing', any(k == 'still' for k in (last.get('workshops') or {}))),
                 ('farm plots enough for every dwarf', farms_enough)],
        'workshops': [('manager and bookkeeper appointed', all(k in holders for k in ('MANAGER', 'BOOKKEEPER'))),
                      ('a trade depot', bool((trade.get('depot') or {}).get('built'))),
                      ('a trade completed with a caravan', traded)],
        'care': [('a working well', well), ('a burial hall with coffins', room_done('tombs')),
                 ('a hospital', room_done('hospital')), ('a temple', room_done('temple'))],
        'migrants': [('a squad to answer early threats', squad.get('members', 0) >= 2),
                     ('beds for everyone', beds >= max(citizens, 1)),
                     ('a food store', room_done('pantry'))],
        'deep_survey': [('stone found below the aquifer', quarry.get('status') in ('quarried', 'done')),
                        ('the stone quarter laid out', bool(plan.get('quarry_z')) and laid_out)],
        'aquifer': [('an aquifer level sealed with walls', bool(plan.get('sealed'))),
                    ('stone reached below it', quarry.get('status') in ('quarrying', 'quarried', 'done'))],
        'city_core': [('a hall three tiles wide in the stone', room_done('deep_hall')),
                      ('the great hall beyond the bedrooms', room_done('hall2')),
                      ('a hatch and an alarm guard the way down', room_done('gate')),
                      ('its walls and floors smoothed and engraved', polished)],
        'militia': [('a militia commander and squad', squad.get('members', 0) >= max(2, squad.get('wanted', 2))),
                    ('a barracks and training in turns', bool((defence.get('last') or {}).get('training'))),
                    ('every member told to carry weapon, shield and armour', (defence.get('last') or {}).get('armed', 0) >= max(2, squad.get('members', 2))),
                    ('an iron kit forged for every member', members > 0 and bool(kit) and not kit_missing(metal, members)),
                    ('every member wearing full iron', members > 0 and in_iron >= members),
                    ('%d of %d squads full, every member in full iron' % squads_kitted(autonomy),
                     squads_kitted(autonomy)[1] > 0 and squads_kitted(autonomy)[0] >= squads_kitted(autonomy)[1])],
        'well': [('a well below ground, fed by the aquifer (it cannot flood or freeze)', well)],
        'neighborhood': [('private bedrooms dug in the stone', room_started('homes1')),
                         ('each with a bed and a door', room_done('homes1')),
                         ('eight more as the fort grows', room_started('homes2'))],
        'production': [('stone workshops below the aquifer', room_done('works')),
                       ('a furnace, smelter, forge and jeweller', room_done('foundry') and room_done('smithy')),
                       ('iron bars smelted from ore the miners found', metal.get('iron_bars', 0) > 0 or any(kit.values())),
                       ('tunnels dug in search of ore and gems', room_done('prospect_a')),
                       ('a mine going down for ore and gems', room_done('mine1')),
                       ('every kind of workshop built', shops_all),
                       ('clothing made in the fortress', None)],
        'dining': [('a first dining hall', room_done('dining')), ('a great hall in the stone quarter', room_done('tavern'))],
        'mist': [('a waterfall and mist walk', None)],
        'culture': [('a tavern', room_done('tavern')), ('a temple', room_done('temple')),
                    ('a guildhall for every guild that asked', bool(guild_halls) and all(room_done(n) for n in guild_halls))],
        'library': [('a library', room_done('library')),
                    ('bookcases in the libraries', (books.get('bookcases') or 0) > 0),
                    ('paper made for the scholars', bool((skills.get('books') or {}).get('firsts', {}).get('sheets'))),
                    ('books and scholars at work', (books.get('scholars') or 0) > 0 and (books.get('works') or 0) > 0)],
        'institutions': [('a hospital', room_done('hospital')), ('offices for bookkeeper and broker', room_done('offices')),
                         ('a burial hall', room_done('tombs')),
                         ('a floor of its own for the dead, shaped by the fort\'s character', room_done('burial_hall')),
                         ('memorials to the dead', None)],
        'defense': [('a threat met and outlasted', defence.get('threats_survived', 0) > 0),
                    ('lockdown used with nobody left outside', None)],
        'expansion': [('ten rooms added as the fort grew', rooms_done >= 10),
                      ('the shallow fort put to new use: more farms', any(room_done(n) for n in ('farm2', 'farm3', 'farm4', 'farm5'))),
                      ('a new level of homes below the stone quarter', room_done('lower1') if citizens > 65 or 'lower1' in rooms else None)],
        'stable_city': [('a full year run without help', passed_year),
                        ('a grand city planned after its leader\'s temperament', bool(city.get('style'))),
                        ('a site found for it: five sound levels, twenty or more below ground', bool(city.get('site'))),
                        ('its public floor: dining hall and tavern, hospital, library', city_done(('city_streets1', 'city_hospital', 'city_library'))),
                        ('its workshop floor, with storage directly beneath', city_done(['city_shops%d' % n for n in (1, 2, 3, 4)] + ['city_store%d' % n for n in (1, 2, 3, 4)])),
                        ('its homes, and fine rooms for the rulers', city_done(['city_homes%d' % n for n in (1, 2, 3, 4)] + ['city_rulers%d' % n for n in (1, 2, 3, 4)]))],
    }


def progress(autonomy, directory=None):
    """The 22 steps with their state and checks."""
    found = checks(autonomy, directory)
    rows = []
    for key, title in STEPS:
        items = found.get(key, [])
        known = [value for _, value in items if value is not None]
        if not items or not known:
            state = 'not built yet'
        elif all(known) and len(known) == len(items):
            state = 'done'
        elif any(known):
            state = 'under way'
        else:
            state = 'not started'
        row = {'key': key, 'title': title, 'state': state, 'checks': items}
        if key == 'militia':
            kitted, target = squads_kitted(autonomy)
            if target:
                row['count'] = '%d/%d full squads kitted out' % (kitted, target)  # The owner's count (0.76.0).
        rows.append(row)
    return rows


def summary(rows):
    count = lambda state: sum(1 for r in rows if r['state'] == state)
    return {'done': count('done'), 'under_way': count('under way'), 'total': len(rows),
            'checks_done': sum(1 for r in rows for _, v in r['checks'] if v is True),
            'checks_known': sum(1 for r in rows for _, v in r['checks'] if v is not None)}
