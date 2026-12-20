"""Hunters (0.100.65; production chain 4, owner 2026-12-09 23:49: every chain built and put to use).
The fort made crossbows and bolts but nobody used them: no hunters, no marksdwarves. Once a game day
`hunters.lua` gives the hunting labour to the best civilians for it (never soldiers, nobles, miners or
the unhappy), one for every thirty dwarves and at least one (owner, 2026-12-10 14:42: the numbers doing
each kind of work follow the fort's size); a hunter takes a crossbow and bolts from the stockpiles and
brings game to the butcher: meat, fat for tallow and soap, hides for the tannery, bones for crafts.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'hunters.lua').read_text(encoding='utf-8')
DAY = 1200


def wanted(citizens, crossbows):
    """One hunter for every thirty dwarves, at least one, never more than the crossbows at hand."""
    if (citizens or 0) < 10 or not crossbows:
        return 0
    return max(1, min(crossbows, citizens // 30))


def run(steward, snapshot, want, act):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'want': want, 'act': act}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'HUNTERS_RESULT:' not in output:
        raise RuntimeError('No hunters receipt')
    result = json.JSONDecoder().raw_decode(output.split('HUNTERS_RESULT:', 1)[1].lstrip())[0]
    for key in ('hunters', 'started', 'stopped'):
        if result.get(key) == {}:
            result[key] = []
    return result


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('hunt', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, DAY):
        return None
    ranged = ((controller.a.get('skills') or {}).get('supply') or {}).get('ranged') or {}
    want = wanted(snapshot.get('citizens'), ranged.get('crossbows') or 0)
    # 0.100.284: no hunting while a great beast is about, even one shut out in the cavern (year 278: hunter Reg
    # Crestink was killed by the forgotten beast Soakedwaved on cavern ground at 136,116 on level -29, and the
    # hammerer was out there hunting small creatures with it). The labour comes back the day after it is gone.
    last = (((controller.a.get('skills') or {}).get('defence') or {}).get('last') or {})
    if want and last.get('beast_about'):
        want = 0
        memory['held'] = 'a great beast is about'
    else:
        memory.pop('held', None)
    try:
        result = run(controller.steward, snapshot, want, True)
    except Exception as exc:
        controller.loop.event('hunt_failed', error=str(exc)[:300])
        return None
    memory.update(want=want, hunters=result.get('hunters'))
    controller.loop.save()
    if result.get('started') or result.get('stopped'):
        controller.loop.event('hunters', started=result.get('started'), stopped=result.get('stopped'), want=want)
        parts = []
        if result.get('started'):
            parts.append('%s take%s up crossbow and bolts to hunt' % (
                ', '.join(n.split(',')[0] for n in result['started']), 's' if len(result['started']) == 1 else ''))
        if result.get('stopped'):
            parts.append('%s stop%s hunting' % (', '.join(n.split(',')[0] for n in result['stopped']),
                                                 's' if len(result['stopped']) == 1 else ''))
        return 'Hunters: %s (%d wanted for a fort of %d).' % ('; '.join(parts), want, snapshot.get('citizens') or 0)
    return None
