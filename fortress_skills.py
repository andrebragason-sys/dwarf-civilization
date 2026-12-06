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
