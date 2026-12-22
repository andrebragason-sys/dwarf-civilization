"""The shallow fort's underground core: workshop hall and manager's office.

Every workshop of the starting fort goes below ground, in a hall one level
down. The manager gets an office behind a wooden door, with a wooden table and
chair, because work orders only start once a manager handles them there.

Fallbacks: a site that floods while digging is abandoned and another chosen
(three tries). If no underground site can be found at all, surface workshops
are allowed again, and that is reported, never silent."""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'aquifer_seal.lua').read_text(encoding='utf-8') + '\n' + (ROOT / 'lua' / 'core.lua').read_text(encoding='utf-8')  # 0.100.107
# Placed as soon as the hall is dug. The still waits until the well works, or
# until drink is low (the brewing fallback).
FIRST_WORKSHOPS = ['carpenter', 'mason', 'mechanic']
MAX_SITES = 3
MESSAGES = {
    'digging': 'Core: digging the underground workshop hall and the manager\'s office.',
    'dug': 'Core: the underground hall and office are dug.',
    'ready': 'Core: the manager\'s office is furnished: wooden door, table and chair.',
    'no_site': 'Core: no underground site for the workshop hall near the wagon; workshops may go on the surface for now.',
}


def core(steward, snapshot, mode, plan=None, designate=False, workshops=(), manager=None, avoid=(), dorm=False, farm=False,
         wood_furnaces=0, no_office=False):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'mode': mode, 'plan': plan,
               'designate': designate, 'workshops': list(workshops), 'manager': manager, 'avoid': list(avoid),
               'dorm': dorm, 'farm': farm, 'wood_furnaces': wood_furnaces, 'no_office': no_office}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'CORE_RESULT:' not in output:
        raise RuntimeError('No core receipt')
    return json.JSONDecoder().raw_decode(output.split('CORE_RESULT:', 1)[1].lstrip())[0]


def wanted_workshops(controller, snapshot):
    skills = controller.a.get('skills', {})
    wanted = list(FIRST_WORKSHOPS)
    # No rope or chain for the well: a clothier's makes rope from embark cloth.
    supply = skills.get('supply', {}).get('last') or {}
    if supply.get('chains') == 0 and skills.get('well', {}).get('status') != 'working':
        wanted.append('clothier')
    # 0.100.100: the still from the start. Latesmith waited for drink to fall below two a dwarf before asking for
    # one, then never got it, and its 60 embark drinks were the only drink it ever had (its brook froze, it had no
    # aquifer): nineteen died of thirst with 65 brewable growths in store. Brewing is the one drink that needs no water.
    wanted.insert(0, 'still')
    # 0.100.114: a butcher's shop in a famine, or when the herd has animals marked for slaughter: Brassvessels' only
    # butcher's shop was in the kitchens quarter, which never came, so marked animals could never be eaten.
    from fortress_forage import famine
    herd = (skills.get('herd') or {}).get('kinds') or {}
    if famine(skills, snapshot.get('citizens')) or any((k or {}).get('marked') for k in herd.values()):
        wanted.append('butcher')
    # A craftsdwarf's workshop for trade goods, once the depot is placed.
    if skills.get('trade', {}).get('depot'):
        wanted.append('craftsdwarf')
    return wanted


def layout_wet(controller, plan):
    """Tiles of the first layout from this core plan (core, shallow wing, officers' offices) that lie beneath or beside
    natural surface water or standing water."""
    from fortress_rooms import layout_v2, office_layout_v2
    from fortress_wellhouse import tiles_wet
    tiles = [dict(t) for t in plan.get('dig') or []]
    try:
        records = dict(layout_v2(plan))
        records.update(office_layout_v2(plan, {}))
    except Exception:
        records = {}
    for rec in records.values():
        tiles += [t for t in rec.get('tiles') or [] if isinstance(t, dict)]
        for cell in rec.get('cells') or []:
            tiles += [t for t in cell.get('tiles') or [] if isinstance(t, dict)]
    return tiles_wet(controller.steward, [t for t in tiles if all(k in t for k in 'xyz')])


def manager_id(controller):
    holder = controller.a.get('skills', {}).get('nobles', {}).get('holders', {}).get('MANAGER')
    return holder.get('id') if holder else None


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('core', {'status': 'unplanned', 'sites': []})
    # Surface workshops only when there is no way underground.
    snapshot['surface_workshops'] = memory['status'] in ('no_site', 'given_up')
    if idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, 400):
        return None
    previous = memory['status']
    message = None
    if not memory.get('plan'):
        if memory['status'] == 'given_up':
            controller.loop.save()
            return None  # Three sites flooded: the hall stays on the surface for this fort.
        if memory['status'] == 'no_site' and now - memory.get('surveyed_at', now) < 4800:
            controller.loop.save()
            return None  # Look again every few days: digging elsewhere may reveal ground.
        memory['surveyed_at'] = now
        found = core(controller.steward, snapshot, 'survey', avoid=[s['start'] for s in memory['sites']])
        # 0.100.112 (owner: play like a player): the ground under the whole first layout is looked at before the site
        # is taken: the core, the shallow wing and the officers' offices laid from it. Brassvessels' wing ran into two
        # murky pools because only the core's own tiles were looked at. Up to six sites are tried; a wet one is left.
        tries = 0
        while found.get('status') == 'site' and tries < 6:
            wet = layout_wet(controller, found['plan'])
            if not wet:
                break
            memory['sites'].append({'start': found['plan']['start'], 'outcome': 'wet', 'tiles': wet})
            controller.loop.event('core_site_wet', start=found['plan']['start'], tiles=wet)
            tries += 1
            found = core(controller.steward, snapshot, 'survey', avoid=[s['start'] for s in memory['sites']])
        if found['status'] == 'site':
            memory.update(plan=found['plan'], status='planned')
            memory['sites'].append({'start': found['plan']['start'], 'outcome': 'chosen'})
            controller.loop.event('core_site_chosen', start=found['plan']['start'], dir=found['plan']['dir'])
        else:
            memory['status'] = 'no_site'
    if memory.get('plan'):
        # The dormitory follows as soon as the hall and office are dug. What the fort has given up is not laid out again (0.100.416).
        given_up = ((controller.a.get('skills') or {}).get('rooms') or {}).get('given_up') or []
        if 'dorm' in given_up:
            memory.pop('dorm', None)
        state = core(controller.steward, snapshot, 'advance', memory['plan'], designate=True,
                     workshops=wanted_workshops(controller, snapshot), manager=manager_id(controller),
                     wood_furnaces=(((controller.a.get('skills') or {}).get('metal') or {}).get('wood_furnaces', 0)
                                    if 'kit_short:squads' in (((controller.a.get('skills') or {}).get('workaround') or {}).get('open') or {})
                                    else 0),   # Only while the forges' fuel is the trouble (0.100.141).
                     dorm=memory['status'] in ('dug', 'ready') and 'dorm' not in given_up, no_office='offices' in given_up, farm=memory['status'] in ('dug', 'ready'))
        if state['status'] == 'flooded':
            memory['sites'][-1]['outcome'] = 'flooded'
            memory.pop('plan')
            tries = len(memory['sites'])
            controller.loop.event('core_site_flooded', tries=tries)
            memory['status'] = 'given_up' if tries >= MAX_SITES else 'unplanned'
            message = 'Core: digging uncovered water; %s.' % (
                'choosing another site' if tries < MAX_SITES else 'no dry site after three tries, workshops may go on the surface')
        else:
            memory.update(status=state['status'], last=state)
            memory['needs'] = state.get('needs', [])
            if state.get('farm'):
                had = (memory.get('farm') or {}).get('plot')
                memory['farm'] = state['farm']
                if state['farm'].get('plot') and not had:
                    controller.loop.event('farm_plot_placed', farm=state['farm'])
                    message = 'Farm: an underground farm plot is laid out in the core; autofarm chooses the crops.'
            if state.get('dorm'):
                before = (memory.get('dorm') or {}).get('placed', 0)
                memory['dorm'] = state['dorm']
                if state['dorm'].get('placed', 0) > before:
                    controller.loop.event('beds_placed', dorm=state['dorm'])
                    message = 'Dormitory: %d of %d beds placed.' % (state['dorm']['placed'], state['dorm']['slots'])
            if state.get('placed'):
                # 0.100.141: a wood furnace placed again and again without the count rising (46 times at Brassvessels)
                # is given up: the fort keeps the furnaces it has.
                if 'wood_furnace' in state['placed']:
                    metal = controller.a.setdefault('skills', {}).setdefault('metal', {})
                    seen = memory.setdefault('wood_furnace_tries', {'have': state.get('wood_furnaces', 0), 'tries': 0})
                    if (state.get('wood_furnaces') or 0) > seen['have']:
                        seen.update(have=state.get('wood_furnaces') or 0, tries=0)
                    seen['tries'] += 1
                    if seen['tries'] >= 3:
                        metal['wood_furnaces'] = min(metal.get('wood_furnaces', 0), max(1, state.get('wood_furnaces') or 1))
                        controller.loop.event('wood_furnace_given_up', have=state.get('wood_furnaces'), tries=seen['tries'])
                        seen['tries'] = 0
                controller.loop.event('core_workshops_placed', placed=state['placed'])
                message = 'Core: placed underground workshops: %s.' % ', '.join(state['placed'])
            if state.get('unplaced') and memory.get('unplaced') != state['unplaced']:
                controller.loop.event('core_workshops_unplaced', unplaced=state['unplaced'], error=state.get('place_error'))
                message = 'Core: no room yet for %s (%s).' % (', '.join(state['unplaced']), state.get('place_error') or 'no free floor')
            memory['unplaced'] = state.get('unplaced') or []
    snapshot['surface_workshops'] = memory['status'] in ('no_site', 'given_up')
    controller.loop.save()
    if memory['status'] != previous:
        controller.loop.event('core_progress', status=memory['status'])
        if not message:
            message = MESSAGES.get(memory['status'])
    return message
