"""Brawls among our own (0.100.26; owner, 2026-12-09 17:17: "A lot of dwarves died of
suffocation, read up on what we can do about it and improve").

Since 263, 51 of the fort's dwarves suffocated, 41 of them at the hands of fellow dwarves,
their children or their pets: fist fights that grew as bystanders joined, with blows and
grips to the neck. The DF wiki's advice is to keep the stress down (burials, rooms, food,
friends), and players halt a melee of their own by separating it. Here `brawl.lua` looks
every 100 game ticks for a fight that involves our citizens and no enemy; one is stopped at
once with DFHack's fix/loyaltycascade, which also mends a dwarf who has turned against his
own civilisation. Once a game day the fix is also run with no fight seen, for a cascade not
yet come to blows. Told once per fight, with who was in it and where.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'brawl.lua').read_text(encoding='utf-8')
PACE = 100
DAY = 1200


def run(steward, snapshot, act, sweep):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'sweep': sweep}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'BRAWL_RESULT:' not in output:
        raise RuntimeError('No brawl receipt')
    result = json.JSONDecoder().raw_decode(output.split('BRAWL_RESULT:', 1)[1].lstrip())[0]
    if result.get('brawls') == {}:
        result['brawls'] = []
    return result


def tell(brawls, told):
    """Lines for the fights not told before (by activity id)."""
    lines = []
    for b in brawls:
        if b.get('id') in told:
            continue
        told.append(b.get('id'))
        people = [n.split(',')[0] for n in b.get('people') or []]
        where = b.get('where') or {}
        lines.append('a fight among %d of ours%s%s' % (
            b.get('citizens') or 0, (' (%s)' % ', '.join(people[:5])) if people else '',
            (' on level %s' % where.get('z')) if where.get('z') is not None else ''))
    return lines


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('brawl', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, PACE):
        return None
    sweep = due(memory, now, DAY, key='swept_at')
    try:
        result = run(controller.steward, snapshot, True, sweep)
    except Exception as exc:
        controller.loop.event('brawl_failed', error=str(exc)[:300])
        return None
    brawls = result.get('brawls') or []
    memory['last'] = {'fights': result.get('fights'), 'brawls': len(brawls), 'stopped': result.get('stopped')}
    told = memory.setdefault('told', [])
    lines = tell(brawls, told)
    memory['told'] = told[-200:]
    if brawls:
        memory['stopped'] = memory.get('stopped', 0) + (1 if result.get('stopped') else 0)
    controller.loop.save()
    if not lines:
        return None
    controller.loop.event('brawl_stopped', brawls=brawls[:6], stopped=result.get('stopped'))
    return 'Brawl: %s; %s.' % ('; '.join(lines[:4]), 'stopped before anyone was choked' if result.get('stopped')
                                else 'it could not be stopped')
