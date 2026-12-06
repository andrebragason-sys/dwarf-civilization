"""Skills that reuse DFHack's own tools instead of custom services.

Only one skill exists so far: switching on DFHack's standard fortress
automation once. It runs only when the loop was started with --automation.
"""
from fortress_ai import ROOT, clean

AUTOMATION = (('orders', 'import', 'library/basic'), ('enable', 'seedwatch'),
              ('enable', 'autofarm'), ('enable', 'autochop'))


def automation_step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('automation', {'status': 'pending'})
    if memory['status'] != 'pending' or controller.dry_run or not snapshot.get('manager_count'):
        return None  # Standing orders need a manager to validate them.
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
