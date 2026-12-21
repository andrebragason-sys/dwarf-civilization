"""The herds (0.100.51; production chains, owner 2026-12-09 23:49: butchery, and fat for tallow and
soap). Once a game day `herd.lua` counts the fort's livestock and marks the surplus of a kind for
slaughter, keeping six adults of each (males go first while more than one is left), at most two a
day, as a player does on an animal's sheet; the game's auto-butcher standing order does the rest:
meat, fat (rendered to tallow for soap), hides for the tannery and bones for the crafts. Pets, dogs,
cats, trained war and hunting animals, the young, and caged or chained animals are never marked.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'herd.lua').read_text(encoding='utf-8')
DAY = 1200
KEEP, MOST = 6, 2
UNIT_CAP, KEEP_CROWDED, MOST_CROWDED = 600, 4, 8   # 0.100.351: a crowded map culls harder (herd.lua)
CAPS = {'DOG': 50}  # 0.100.144 (owner 2026-12-15 19:20: "cap the kennel at 50"): adult dogs above it go to the butcher.


def run(steward, snapshot, act, famine=False):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'keep': KEEP, 'most': MOST, 'act': act,
               'famine': famine, 'caps': CAPS, 'unit_cap': UNIT_CAP, 'keep_crowded': KEEP_CROWDED, 'most_crowded': MOST_CROWDED}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'HERD_RESULT:' not in output:
        raise RuntimeError('No herd receipt')
    result = json.JSONDecoder().raw_decode(output.split('HERD_RESULT:', 1)[1].lstrip())[0]
    if result.get('marked') == {}:
        result['marked'] = []
    return result


def words(marked):
    kinds = {}
    for m in marked:
        name = str(m.get('kind', '')).replace('BIRD_', '').replace('_', ' ').lower()
        kinds[name] = kinds.get(name, 0) + 1
    return ', '.join('%d %s' % (n, k) for k, n in sorted(kinds.items()))


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('herd', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, DAY):
        return None
    try:
        from fortress_forage import famine
        hungry = famine(controller.a.get('skills', {}), max(snapshot.get('citizens') or 0, snapshot.get('dwellers') or 0)) \
            or bool(memory.get('famine_forced'))  # A way round asked for the kennel (0.100.121).
        result = run(controller.steward, snapshot, True, hungry)
    except Exception as exc:
        controller.loop.event('herd_failed', error=str(exc)[:300])
        return None
    memory['kinds'] = result.get('kinds') or {}
    marked = result.get('marked') or []
    gelding = result.get('gelding') if isinstance(result.get('gelding'), dict) else {}
    controller.loop.save()
    note = None
    if gelding:  # 0.100.286: male dogs and cats marked for gelding, one of each kept whole
        controller.loop.event('herd_gelding', marked=gelding)
        note = 'Herds: %s marked for gelding (one male of each kind is kept whole).' % ', '.join(
            '%d %s%s' % (n, kind.lower(), 's' if n != 1 else '') for kind, n in sorted(gelding.items()))
    if marked:
        memory['marked'] = (memory.get('marked') or []) + [m.get('id') for m in marked]
        controller.loop.event('herd_culled', marked=marked)
        kept = KEEP_CROWDED if result.get('crowded') else KEEP
        crowd = (' The map is crowded (%s creatures), so fewer are kept.' % result.get('units')) if result.get('crowded') else ''
        return 'Herds: %s from the surplus marked for the butcher (%s adults of each kind are kept, and no more than %d dogs).' % (
            words(marked), {4: 'four', 6: 'six'}.get(kept, kept), CAPS['DOG']) + crowd + ((' ' + note) if note else '')
    return note
