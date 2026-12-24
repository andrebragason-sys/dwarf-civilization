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

SOURCE = (ROOT / 'lua' / 'rawparts.lua').read_text(encoding='utf-8') + '\n' + (ROOT / 'lua' / 'herd.lua').read_text(encoding='utf-8')
DAY = 1200
KEEP, MOST = 6, 2
BONES = 5           # 0.100.485: heaps of loose bones kept for strange moods; below that one animal a day goes to the butcher
UNIT_CAP, KEEP_CROWDED, MOST_CROWDED = 600, 4, 8   # 0.100.351: a crowded map culls harder (herd.lua)
CAPS = {'DOG': 50}  # 0.100.144 (owner 2026-12-15 19:20: "cap the kennel at 50"): adult dogs above it go to the butcher.


def run(steward, snapshot, act, famine=False, bone_mood=False):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'keep': KEEP, 'most': MOST, 'act': act,
               'bones_want': BONES, 'bone_mood': bone_mood, 'famine': famine, 'caps': CAPS, 'unit_cap': UNIT_CAP, 'keep_crowded': KEEP_CROWDED, 'most_crowded': MOST_CROWDED}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'HERD_RESULT:' not in output:
        raise RuntimeError('No herd receipt')
    result = json.JSONDecoder().raw_decode(output.split('HERD_RESULT:', 1)[1].lstrip())[0]
    if result.get('marked') == {}:
        result['marked'] = []
    return result


PASTURE = (ROOT / 'lua' / 'pasture.lua').read_text(encoding='utf-8')


def pasture(controller, snapshot):
    """Grazing animals are given grass (pasture.lua). Returns a message or None."""
    from fortress_autonomy import lua_string
    skills = controller.a.get('skills') or {}
    gate = (skills.get('rooms') or {}).get('gate') or ((skills.get('core') or {}).get('plan') or {}).get('start')
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': True,
               'gate': {k: gate[k] for k in 'xyz'} if gate else None}
    out = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + PASTURE)
    got = json.JSONDecoder().raw_decode(out.split('PASTURE_RESULT:', 1)[1].lstrip())[0]
    memory = skills.setdefault('herd', {})
    memory['pasture'] = got
    if got.get('made') or got.get('assigned'):
        controller.loop.event('pastured', **got)
        return 'Herds: %d grazing animals led out to grass%s.' % (got['assigned'], ', a new pasture laid by the gate' if got.get('made') else '')
    if got.get('no_grass') and got.get('unpenned') and not memory.get('no_grass_told'):
        memory['no_grass_told'] = True   # Nothing grows here: better eaten than starved (the famine rule takes them).
        memory['famine_forced'] = True
        controller.loop.event('no_grass', grazers=got['grazers'])
        return 'Herds: %d grazing animals and no meadow within reach; they go to the butcher before they starve.' % got['unpenned']
    return None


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
        moods = ((controller.a['skills'].get('strangemood') or {}).get('seen') or {}).values()
        bone_mood = any('bone' in str(w) for m in moods for w in m.get('short') or [])
        result = run(controller.steward, snapshot, True, hungry, bone_mood)
    except Exception as exc:
        controller.loop.event('herd_failed', error=str(exc)[:300])
        return None
    memory['kinds'] = result.get('kinds') or {}
    marked = result.get('marked') or []
    memory['bones'] = result.get('bones')
    if result.get('for_bones'):
        controller.loop.event('butchered_for_bones', animal=result['for_bones'], bones=result.get('bones'), mood=bone_mood)
    gelding = result.get('gelding') if isinstance(result.get('gelding'), dict) else {}
    controller.loop.save()
    note = None
    if gelding:  # 0.100.286: male dogs and cats marked for gelding, one of each kept whole
        controller.loop.event('herd_gelding', marked=gelding)
        note = 'Herds: %s marked for gelding (one male of each kind is kept whole).' % ', '.join(
            '%d %s%s' % (n, kind.lower(), 's' if n != 1 else '') for kind, n in sorted(gelding.items()))
    led = None
    try:
        led = pasture(controller, snapshot)
    except Exception as exc:
        controller.loop.event('pasture_failed', error=str(exc)[:300])
    if marked:
        memory['marked'] = (memory.get('marked') or []) + [m.get('id') for m in marked]
        controller.loop.event('herd_culled', marked=marked)
        kept = KEEP_CROWDED if result.get('crowded') else KEEP
        crowd = (' The map is crowded (%s creatures), so fewer are kept.' % result.get('units')) if result.get('crowded') else ''
        return 'Herds: %s from the surplus marked for the butcher (%s adults of each kind are kept, and no more than %d dogs).' % (
            words(marked), {4: 'four', 6: 'six'}.get(kept, kept), CAPS['DOG']) + crowd + ((' ' + note) if note else '') + ((' ' + led) if led else '')
    return ' '.join(x for x in (note, led) if x) or None
