"""Repairs of levels dug before the owner's wall rules (0.100.74).

Owner, 2026-12-10, on the layout page: the repair of level 137 approved ("yes but make sure the
bedrooms are reachable by new corridors if necessary"). The Cinnamon Petal hospital and the White
Face tavern stood on one open floor with the corridor: stone-block walls now close them, with one
door each onto the corridor. repair_walls.lua builds only on free floor and refuses if any bed that
could be reached before would be cut off.
"""
import json

from fortress_ai import ROOT

SOURCE = (ROOT / 'repair_walls.lua').read_text(encoding='utf-8')

# Level 137: the corridor is rows 84-86; hospital x123-127 and tavern x129-133, rows 88-91; row 92 is rock.
REPAIRS = {
    'level137': {'z': 137, 'label': 'the hospital and the tavern on level 137',
                 'walls': [[x, 87] for x in range(122, 135) if x not in (125, 131)] +
                          [[x, y] for x in (122, 128, 134) for y in range(88, 92)],
                 'doors': [[125, 87], [131, 87]],
                 'start': [[130, 85]], 'x1': 104, 'y1': 66, 'x2': 152, 'y2': 104},
}


def run(steward, snapshot, repair, act):
    from fortress_autonomy import lua_string
    payload = dict(repair, save=snapshot['save'], site=snapshot['site'], act=bool(act))
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'REPAIR_RESULT:' not in output:
        raise RuntimeError('No repair receipt')
    return json.JSONDecoder().raw_decode(output.split('REPAIR_RESULT:', 1)[1].lstrip())[0]


def step(controller, snapshot):
    """Each approved repair once: planned when the checks pass, told either way."""
    memory = controller.a.setdefault('skills', {}).setdefault('repairs', {})
    messages = []
    for name, repair in REPAIRS.items():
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
