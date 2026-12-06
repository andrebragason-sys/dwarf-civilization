"""Skills that reuse DFHack's own tools instead of custom services.

Only one skill exists so far: switching on DFHack's standard fortress
automation once. It runs only when the loop was started with --automation.
"""
from fortress_ai import ROOT, clean

AUTOMATION = (('orders', 'import', 'library/basic'), ('enable', 'seedwatch'),
              ('enable', 'autofarm'), ('enable', 'autochop'))


def automation_step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('automation', {'status': 'pending'})
    if memory['status'] != 'pending' or controller.dry_run:
        return None  # Orders are validated by the manager, or by the supply skill when there is none.
    if (ROOT / 'autonomy-runtime' / 'stop').exists():
        return None
    # Record intent first so a lost response is never followed by a second import.
    memory.update(status='intent', orders_before=len(snapshot.get('orders', [])), outputs=[])
    controller.loop.save()
    for command in AUTOMATION:
        memory['outputs'].append({'command': ' '.join(command),
                                  'output': clean(controller.steward._run(*command))[:400]})
        controller.loop.save()
    after = controller.observation()
    added = len(after.get('orders', [])) - memory['orders_before']
    memory.update(status='orders_verified' if added > 0 else 'applied_unverified', orders_added=added)
    controller.loop.save()
    controller.loop.event('dfhack_automation_applied', orders_added=added, status=memory['status'])
    return 'DFHack automation applied: %d standing orders added; seedwatch, autofarm and autochop requested.' % added


WATER_SOURCE = (ROOT / 'water_access.lua').read_text(encoding='utf-8')


def water_access(steward, snapshot, mode):
    import json
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'mode': mode}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + WATER_SOURCE)
    if 'WATER_RESULT:' not in output:
        raise RuntimeError('No water access receipt')
    return json.JSONDecoder().raw_decode(output.split('WATER_RESULT:', 1)[1].lstrip())[0]


def water_step(controller, snapshot):
    """When drink runs short, make sure every dwarf can walk to fresh water.

    Rivers often run in a channel below the surface. One channel dug above the
    bank turns the bank into a ramp down to the water's edge.
    """
    supplies = snapshot.get('supplies') or {}
    memory = controller.a.setdefault('skills', {}).setdefault('water', {'status': 'unchecked'})
    if memory['status'] == 'reachable' or supplies.get('DRINK', 0) >= 2 * max(1, snapshot.get('citizens', 0)):
        return None
    if controller.dry_run or (ROOT / 'autonomy-runtime' / 'stop').exists():
        return None
    result = water_access(controller.steward, snapshot, 'inspect')
    if result['status'] == 'candidate':
        result = water_access(controller.steward, snapshot, 'designate')
        controller.loop.event('water_access_designated', result=result)
    previous = memory['status']
    memory.update(status=result['status'], result=result)
    controller.loop.save()
    if result['status'] != previous:
        if result['status'] == 'reachable':
            controller.loop.event('water_access_verified', result=result)
            return 'Fresh water is reachable at the riverbank; dwarves can drink when the barrels run dry.'
        if result['status'] == 'designated':
            return 'Drink is short: designated a channel above the riverbank to open a ramp down to the water.'
        if result['status'] == 'no_site':
            return 'Drink is short and no route down to fresh water was found nearby.'
    return None


HARVEST_SOURCE = (ROOT / 'harvest.lua').read_text(encoding='utf-8')
SEASON = 403200 // 4
# A dwarf drinks roughly five times a season and one brewed plant makes five
# drinks, so one plant per dwarf per season is the bare minimum. Aim for eight:
# drinks for a growing population, failed gathering, and the winter with no shrubs.
PLANTS_PER_DWARF = 8
MIN_TARGET, MAX_TARGET = 50, 200


def harvest_target(citizens):
    return max(MIN_TARGET, min(MAX_TARGET, PLANTS_PER_DWARF * citizens))


def harvest(steward, snapshot, mode, count=0):
    import json
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'mode': mode, 'count': count}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + HARVEST_SOURCE)
    if 'HARVEST_RESULT:' not in output:
        raise RuntimeError('No harvest receipt')
    return json.JSONDecoder().raw_decode(output.split('HARVEST_RESULT:', 1)[1].lstrip())[0]


def harvest_step(controller, snapshot):
    """Keep a season's worth of brewable plants: gather at each new season, top up when low."""
    memory = controller.a.setdefault('skills', {}).setdefault('harvest', {})
    if controller.dry_run or (ROOT / 'autonomy-runtime' / 'stop').exists():
        return None
    season = [snapshot['year'], snapshot['tick'] // SEASON]
    now = snapshot['year'] * 403200 + snapshot['tick']
    if memory.get('checked_at') is not None and 0 <= now - memory['checked_at'] < 1200 and memory.get('season') == season:
        return None  # Look again after a game day.
    state = harvest(controller.steward, snapshot, 'inspect')
    if state.get('status') != 'observed':
        return None  # No citizens: nothing to gather for.
    target = harvest_target(state.get('citizens', snapshot.get('citizens', 0)))
    expected = state['plants'] + state['designated']
    new_season = memory.get('season') != season
    low = expected < target // 3
    memory.update(checked_at=now, target=target, plants=state['plants'], designated=state['designated'])
    if not (new_season or low) or expected >= target:
        memory['season'] = season
        controller.loop.save()
        return None
    receipt = harvest(controller.steward, snapshot, 'designate', target - expected)
    memory.update(season=season, plants=receipt['plants'], designated=receipt['designated'], last_marked=receipt['marked'])
    controller.loop.save()
    controller.loop.event('harvest_designated', target=target, receipt=receipt)
    if not receipt['marked']:
        return 'Brewable plants %d of %d wanted; no reachable shrubs left to gather.' % (receipt['plants'], target)
    return 'Gathering: marked %d shrubs toward %d brewable plants for %d dwarves (%d in stock).' % (
        receipt['marked'], target, receipt.get('citizens', 0), receipt['plants'])


WELL_SOURCE = (ROOT / 'well.lua').read_text(encoding='utf-8')
WELL_MESSAGES = {
    'site': 'Chose a site for an underground well: a shaft {aquifer_depth} levels down to the aquifer.',
    'digging': 'Well: the shaft to the aquifer is designated; waiting for miners.',
    'waiting_for_water': 'Well: the shaft is open but no water has seeped in yet.',
    'planned': 'Well: shaft reached water; the well is placed and waits for a block or stone, a bucket and a chain or rope.',
    'working': 'A working underground well: the fortress has water that cannot run out.',
    'built_dry': 'Well: built, but the water below it is gone; check the shaft.',
    'no_site': 'No site for an underground well: no aquifer found within six levels under the fort.',
    'build_failed': 'Well: placing the well failed; will try again.',
}


def well(steward, snapshot, mode, plan=None):
    import json
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'mode': mode, 'plan': plan}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + WELL_SOURCE)
    if 'WELL_RESULT:' not in output:
        raise RuntimeError('No well receipt')
    return json.JSONDecoder().raw_decode(output.split('WELL_RESULT:', 1)[1].lstrip())[0]


def well_step(controller, snapshot):
    """One of the first goals: a working well underground, over a shaft into the aquifer."""
    memory = controller.a.setdefault('skills', {}).setdefault('well', {'status': 'unplanned'})
    if memory['status'] == 'working' or controller.dry_run or (ROOT / 'autonomy-runtime' / 'stop').exists():
        return None
    now = snapshot['year'] * 403200 + snapshot['tick']
    if memory.get('checked_at') is not None and 0 <= now - memory['checked_at'] < 600:
        return None  # Half a game day between checks.
    memory['checked_at'] = now
    previous = memory['status']
    if not memory.get('plan'):
        found = well(controller.steward, snapshot, 'inspect')
        if any(w.get('complete') and w.get('reachable') for w in found.get('wells', [])):
            memory['status'] = 'working'  # A well the player or the game already built.
        elif found['status'] == 'site':
            memory.update(plan=found['plan'], status='site')
            controller.loop.event('well_site_chosen', plan=found['plan'])
        else:
            memory['status'] = found['status']
    else:
        state = well(controller.steward, snapshot, 'inspect', memory['plan'])
        if state['status'] == 'needs_designation':
            state = well(controller.steward, snapshot, 'dig', memory['plan'])
        elif state['status'] == 'ready_to_build':
            state = well(controller.steward, snapshot, 'build', memory['plan'])
        memory.update(status=state['status'], last=state)
        if state.get('needs') is not None:
            memory['needs'] = [n['item'] for n in state['needs']]
    controller.loop.save()
    if memory['status'] != previous:
        controller.loop.event('well_progress', status=memory['status'], detail=memory.get('last') or memory.get('plan'))
        template = WELL_MESSAGES.get(memory['status'])
        if template:
            return template.format(**(memory.get('plan') or {}))
    return None


SUPPLY_SOURCE = (ROOT / 'supply.lua').read_text(encoding='utf-8')
# Drink to hold per dwarf: enough for about a season, raised before winter
# because outdoor water freezes and shrubs stop growing.
DRINK_PER_DWARF = 10
WINTER_DRINK_PER_DWARF = 20


def supply(steward, snapshot, orders=(), validate=False):
    import json
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'orders': list(orders), 'validate': validate}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SUPPLY_SOURCE)
    if 'SUPPLY_RESULT:' not in output:
        raise RuntimeError('No supply receipt')
    result = json.JSONDecoder().raw_decode(output.split('SUPPLY_RESULT:', 1)[1].lstrip())[0]
    if result.get('pending') == []:
        result['pending'] = {}
    return result


def drink_target(snapshot, citizens):
    autumn_or_winter = snapshot['tick'] >= SEASON * 2
    return citizens * (WINTER_DRINK_PER_DWARF if autumn_or_winter else DRINK_PER_DWARF)


def brew_step(controller, snapshot):
    """Turn gathered plants into drink whenever drink is below target, and
    order wooden blocks for the well. No model turn: these are fixed rules."""
    memory = controller.a.setdefault('skills', {}).setdefault('supply', {})
    if controller.dry_run or (ROOT / 'autonomy-runtime' / 'stop').exists():
        return None
    now = snapshot['year'] * 403200 + snapshot['tick']
    if memory.get('checked_at') is not None and 0 <= now - memory['checked_at'] < 600:
        return None
    # The nobles skill appoints a manager; until one exists, approve work
    # orders directly so the fortress keeps producing.
    no_manager = not snapshot.get('manager_count')
    state = supply(controller.steward, snapshot, validate=no_manager)
    memory.update(checked_at=now, last=state)
    if state.get('validated'):
        controller.loop.event('orders_validated_without_manager', count=state['validated'])
    target = drink_target(snapshot, state['citizens'])
    pending = state['pending']
    orders = []
    brewing = pending.get('brew_plants', 0) + pending.get('brew_growths', 0)
    if state['still'] and state['drink'] + 5 * brewing < target:
        if state['empty_barrels'] < 2 and state['carpenter'] and not pending.get('barrels'):
            orders.append({'name': 'barrels', 'amount': 5})
        for name, stock in (('brew_plants', state['plants']), ('brew_growths', state['growths'])):
            if stock >= 1 and not pending.get(name):
                orders.append({'name': name, 'amount': min(stock, 10)})
    well = controller.a.get('skills', {}).get('well', {})
    if (well.get('plan') and well.get('status') != 'working' and state['blocks'] < 1
            and state['carpenter'] and not pending.get('wood_blocks')):
        orders.append({'name': 'wood_blocks', 'amount': 1})
    memory['target'] = target
    controller.loop.save()
    if not orders:
        return None
    placed = supply(controller.steward, snapshot, orders)['placed']
    controller.loop.event('supply_orders', orders=placed, drink=state['drink'], target=target)
    return 'Supply orders: ' + ', '.join('%s x%d' % (o['name'].replace('_', ' '), o['amount']) for o in placed) + \
        ' (drink %d of %d wanted).' % (state['drink'], target)


NOBLES_SOURCE = (ROOT / 'nobles.lua').read_text(encoding='utf-8')
# Offices filled in this order, each by a different dwarf where possible, once
# the fortress has this many citizens. The manager validates work orders; the
# broker trades with caravans; the bookkeeper keeps stock counts exact; the
# chief medical dwarf runs the hospital.
OFFICES = (('MANAGER', 1), ('BROKER', 1), ('BOOKKEEPER', 1), ('CHIEF_MEDICAL_DWARF', 10))


def nobles(steward, snapshot, mode, assign=None):
    import json
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'mode': mode, 'assign': assign or {}}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + NOBLES_SOURCE)
    if 'NOBLES_RESULT:' not in output:
        raise RuntimeError('No nobles receipt')
    return json.JSONDecoder().raw_decode(output.split('NOBLES_RESULT:', 1)[1].lstrip())[0]


def choose_officers(state, citizens):
    """Pick a holder for each empty office: the best-skilled dwarf, preferring
    one who holds no office yet. A holder who died leaves the office empty."""
    offices = {o['code']: o for o in state.get('offices', [])}
    codes = {code for code, _ in OFFICES}
    taken = {o['holder']['id'] for o in offices.values() if o['code'] in codes and (o.get('holder') or {}).get('id')}
    picks = {}
    for code, minimum in OFFICES:
        office = offices.get(code)
        if not office or citizens < minimum or (office.get('holder') or {}).get('id'):
            continue
        candidates = office.get('candidates') or []
        free = [c for c in candidates if c['id'] not in taken and not c.get('offices')]
        pool = free or [c for c in candidates if c['id'] not in taken] or candidates
        if pool:
            best = max(pool, key=lambda c: (c['score'], -c['id']))
            picks[code] = best['id']
            taken.add(best['id'])
    return picks


def nobles_step(controller, snapshot):
    """Fill the fortress offices through DFHack: no noble screen, no pause."""
    memory = controller.a.setdefault('skills', {}).setdefault('nobles', {})
    if controller.dry_run or (ROOT / 'autonomy-runtime' / 'stop').exists():
        return None
    now = snapshot['year'] * 403200 + snapshot['tick']
    if memory.get('checked_at') is not None and 0 <= now - memory['checked_at'] < 1200:
        return None  # Once a game day: offices empty when a holder dies.
    memory['checked_at'] = now
    state = nobles(controller.steward, snapshot, 'inspect')
    picks = choose_officers(state, snapshot.get('citizens', 0))
    if not picks:
        controller.loop.save()
        return None
    receipt = nobles(controller.steward, snapshot, 'assign', picks)
    done = [a for a in receipt.get('assigned', []) if a.get('id')]
    memory.setdefault('holders', {}).update({a['code']: {'id': a['id'], 'name': a['name']} for a in done})
    controller.loop.save()
    controller.loop.event('offices_filled', assigned=receipt.get('assigned'))
    if not done:
        return None
    return 'Appointed ' + '; '.join('%s as %s' % (a['name'].split(',')[0], a['code'].replace('_', ' ').lower())
                                     for a in done) + '.'
