"""Refuse and the dead (owner's request, 2026-12-07 19:31): the dwarves may take
away the refuse, bones and gear left lying, and have somewhere to take it.

`refuse.lua`, every quarter of a game day: standing orders no longer forbid the
dropped gear of invaders or used ammunition; refuse outside is gathered unless
a threat is in sight; forbidden items the dwarves can reach are unforbidden
(never on hidden ground, outside under threat, or beyond a sealed cavern).
The refuse goes to the refuse stockpile in the civic floor's second wing
(fortress_civic), dug first on that floor.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'refuse.lua').read_text(encoding='utf-8')
PACE = 300
BATCH = 150       # Remains marked for the dump at a time (0.100.0).
RETRY = 3600      # Seconds between tries at laying out the dump.


def run(steward, snapshot, act, threat, gate=None, make_dump=False, clean=False, pit_zone=None, stores=(), turn=None):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'threat': threat,
               'gate': gate, 'make_dump': make_dump, 'batch': BATCH, 'clean': clean,
               'stores': [{k: h[k] for k in ('x', 'y', 'z', 'w', 'h')} for h in stores or ()]}
    if turn:
        payload['turn'] = turn   # 0.100.426: the dumps are the stones' and the refuse's by turns (fortress_stonestore).
    if pit_zone:
        payload['pit_zone'] = pit_zone   # 0.100.332: the refuse pit works: it is the only dump.
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'REFUSE_RESULT:' not in output:
        raise RuntimeError('No refuse receipt')
    result = json.JSONDecoder().raw_decode(output.split('REFUSE_RESULT:', 1)[1].lstrip())[0]
    for key in ('orders', 'kinds', 'kept', 'dump'):
        if result.get(key) == []:
            result[key] = {}
    return result


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('refuse', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), PACE):
        return None
    threat = (skills.get('defence') or {}).get('status') == 'under_threat'
    import time
    gate = ((skills.get('rooms') or {}).get('gate'))
    gate = {k: gate[k] for k in ('x', 'y', 'z')} if isinstance(gate, dict) and 'z' in gate else None
    make = time.time() - memory.get('dump_tried_at', 0) >= RETRY
    try:
        clean = due(memory, game_now(snapshot), 7 * 1200, key='cleaned_at')  # Floors wiped once a game week (0.100.20).
        pit = skills.get('refusepit') or {}
        pit_zone = (pit.get('last') or {}).get('zone') if pit.get('phase') == 'ready' and not (pit.get('unused_told') and not pit.get('used')) else None
        result = run(controller.steward, snapshot, True, threat, gate, make, clean, pit_zone,
                     (skills.get('rooms') or {}).get('stonestores') or (), __import__('fortress_stonestore').turn_of(skills))
    except Exception as exc:
        controller.loop.event('refuse_failed', error=str(exc))
        return None
    memory.update(last=result, total=memory.get('total', 0) + result.get('unforbidden', 0))
    dump = result.get('dump') if isinstance(result.get('dump'), dict) else {}
    if make and not dump.get('zones'):
        memory['dump_tried_at'] = time.time()
    controller.loop.save()
    messages = []
    if result.get('orders'):
        controller.loop.event('refuse_orders', orders=result['orders'])
        messages.append('Refuse: standing orders changed (%s).' % ', '.join(
            '%s %s' % (k.replace('_', ' '), v) for k, v in sorted(result['orders'].items())))
    if result.get('unforbidden', 0) >= 10:
        kinds = sorted((result.get('kinds') or {}).items(), key=lambda kv: -kv[1])[:4]
        controller.loop.event('refuse_unforbidden', count=result['unforbidden'], kinds=dict(kinds))
        messages.append('Refuse: %d forbidden items may be carried away now (%s).' % (
            result['unforbidden'], ', '.join('%d %s' % (v, k.lower().replace('_', ' ')) for k, v in kinds)))
    if dump.get('made'):
        controller.loop.event('garbage_dump_made', at=dump['made'])
        messages.append('Refuse: a garbage dump laid out in the open by the gate; the bones and remains of beasts '
                        'are carried out to it, where nothing rotting fouls the halls.')
    elif dump.get('error') and make:
        controller.loop.event('garbage_dump_failed', error=dump['error'])
    if dump.get('marked', 0) >= 20:
        controller.loop.event('refuse_dumped', marked=dump['marked'], waiting=dump.get('waiting'))
        if not memory.get('dump_told'):
            memory['dump_told'] = True
            messages.append('Refuse: %d bones and remains marked for the dump.' % dump['marked'])
    memory['dumped'] = memory.get('dumped', 0) + dump.get('marked', 0)
    # Clothes thrown down and what the dump has taken (0.100.20), told every thousand gone.
    memory['clothes'] = memory.get('clothes', 0) + dump.get('clothes', 0)
    before = memory.get('removed', 0)
    memory['removed'] = before + dump.get('removed', 0)
    if memory['removed'] // 1000 > before // 1000:
        controller.loop.event('dump_cleared', removed=memory['removed'], clothes=memory['clothes'])
        messages.append('Refuse: the dump has taken %d things so far (old clothes, bones and remains), and the '
                        'halls are the lighter for it.' % memory['removed'])
    goods = result.get('goods') if isinstance(result.get('goods'), dict) else {}
    if goods:  # For the storeroom rule (fortress_rooms.goods_homeless, 0.100.35).
        memory['goods'] = {k: goods.get(k) for k in ('has', 'loose', 'free')}
    if goods.get('pile'):  # Finished goods given a stockpile (0.100.33).
        controller.loop.event('finished_goods_pile', pile=goods['pile'], free=goods.get('free'))
        messages.append('Storage: crafts and trinkets now have a stockpile (%s, %s tiles free); the dwarves carry '
                        'them there, and the carrying is what their wish to acquire things asks for.' % (
                            goods['pile'], goods.get('free')))
    elif goods.get('error') and not memory.get('goods_told'):
        memory['goods_told'] = True
        controller.loop.event('finished_goods_pile_failed', error=goods['error'])
    return ' '.join(messages) or None
