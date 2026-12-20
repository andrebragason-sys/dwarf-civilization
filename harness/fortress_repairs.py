"""Repairs of levels dug before the owner's wall rules (0.100.74).

Owner, 2026-12-10, on the layout page: the repair of level 137 approved ("yes but make sure the
bedrooms are reachable by new corridors if necessary"). The Cinnamon Petal hospital and the White
Face tavern stood on one open floor with the corridor: stone-block walls now close them, with one
door each onto the corridor. repair_walls.lua builds only on free floor and refuses if any bed that
could be reached before would be cut off.
"""
import json

from fortress_ai import ROOT

SOURCE = (ROOT / 'lua' / 'repair_walls.lua').read_text(encoding='utf-8')

# Level 137: the corridor is rows 84-86; hospital x123-127 and tavern x129-133, rows 88-91; row 92 is rock.
REPAIRS = {
    'level137': {'z': 137, 'site': 2190, 'fort': 'Phantomstandard', 'label': 'the hospital and the tavern on level 137',
                 'walls': [[x, 87] for x in range(122, 135) if x not in (125, 131)] +
                          [[x, y] for x in (122, 128, 134) for y in range(88, 92)],
                 'doors': [[125, 87], [131, 87]],
                 'start': [[130, 85]], 'x1': 104, 'y1': 66, 'x2': 152, 'y2': 104},
}


STREETS = ('deep_hall', 'hall2', 'hall3', 'cross', 'prospect_a', 'prospect_b', 'prospect_c', 'prospect_d')


def stone_quarter_repair(skills):
    """0.100.90 (owner 2026-12-13: the main fort level "has not used any of the new approved layouts and
    looks bad"): the rooms the old stone quarter built open straight onto its hall. Each gets a wall
    along the side it shares with the hall, with one door in the middle of it (rules 1-2), built only on
    free floor and only if every bed stays reachable (repair_walls.lua). Bedroom cells already have
    their doors and are left as they are."""
    rooms_memory = skills.get('rooms') or {}
    if rooms_memory.get('quarter_kind') != 'below':
        return None
    quarry_plan = (skills.get('quarry') or {}).get('plan') or {}
    if not quarry_plan.get('quarry_z') or not quarry_plan.get('start'):
        return None
    from fortress_rooms import BEGUN, box, deep_layout
    records = rooms_memory.get('rooms') or {}
    old = deep_layout(quarry_plan)
    begun = [n for n in old if (records.get(n) or {}).get('status') in BEGUN]
    street = {(t['x'], t['y']) for n in begun if n in STREETS for t in old[n].get('tiles', [])}
    walls, doors = [], []
    for name in begun:
        room = old[name]
        if name in STREETS or room.get('cells') or room.get('mine') or name.startswith(('homes', 'lower')):
            continue
        inside = {(t['x'], t['y']) for t in room.get('tiles', [])} - street
        edge = sorted(t for t in inside if any((t[0] + dx, t[1] + dy) in street for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))))
        if len(edge) < 2:
            continue
        door = edge[len(edge) // 2]
        doors.append(list(door))
        walls += [list(t) for t in edge if t != door]
    if not walls:
        return None
    b, s = box(quarry_plan), quarry_plan['start']
    return {'z': quarry_plan['quarry_z'], 'label': 'the rooms of the stone quarter on %s' % __import__('fortress_rules').level_name(quarry_plan['quarry_z'], None),
            'walls': walls, 'doors': doors, 'start': [[s['x'], s['y']]],
            'x1': b['x1'], 'y1': b['y1'], 'x2': b['x2'], 'y2': b['y2']}


def run(steward, snapshot, repair, act):
    from fortress_autonomy import lua_string
    payload = dict({k: v for k, v in repair.items() if k not in ('site', 'label', 'fort')}, save=snapshot['save'], site=snapshot['site'], act=bool(act))
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'REPAIR_RESULT:' not in output:
        raise RuntimeError('No repair receipt')
    return json.JSONDecoder().raw_decode(output.split('REPAIR_RESULT:', 1)[1].lstrip())[0]


def step(controller, snapshot):
    """Each approved repair once: planned when the checks pass, told either way."""
    memory = controller.a.setdefault('skills', {}).setdefault('repairs', {})
    messages = []
    repairs = dict(REPAIRS)
    # stone_quarter_repair is not run yet: on Raptorpicks' level 123 its walls would cut a bed off and
    # meet furniture (refused in a dry run, 2026-12-13); that level needs a repair drawn by hand.
    for name, repair in repairs.items():
        if repair.get('site') is not None and snapshot.get('site') != repair['site']:
            continue  # A repair of one fort's map only (level 137: Phantomstandard's).
        if repair.get('fort') and __import__('fortress_rules').fort_name() != repair['fort']:
            continue  # 0.100.98: a later fort on the same site (Safetytrumpets on 2190) is not that fort.
        if (memory.get(name) or {}).get('status') == 'planned':
            continue
        tries = (memory.get(name) or {}).get('tries', 0)
        if tries >= 3:
            continue
        try:
            result = run(controller.steward, snapshot, repair, act=True)
        except Exception as exc:
            controller.loop.event('repair_failed', repair=name, error=str(exc)[:300])
            memory[name] = {'status': 'failed', 'tries': tries + 1}
            continue
        result['tries'] = tries + 1
        memory[name] = result
        controller.loop.event('repair', repair=name, **result)
        if result.get('status') == 'planned':
            messages.append('Repair: stone-block walls planned round %s (%d walls, %d doors), every bed still reachable.' % (
                repair['label'], result.get('walls', 0), result.get('doors', 0)))
        else:
            messages.append('Repair of %s held back: %s.' % (repair['label'], result.get('status')))
    return ' '.join(messages) or None
