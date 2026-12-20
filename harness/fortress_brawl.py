"""Brawls among our own (0.100.26; owner, 2026-12-09 17:17: "A lot of dwarves died of
suffocation, read up on what we can do about it and improve"; 17:26: no cheating, the
underlying causes in an in-game way).

Since 263, 51 of the fort's dwarves suffocated, 41 of them at the hands of fellow dwarves,
their children or their pets: fist fights that grew as bystanders joined, with blows and
grips to the neck. The DF wiki's advice is to keep the stress down (burials, rooms, food,
friends; the catacomb and the mood council answer that), and players keep a melee from
spreading by locking the doors around it. Here `brawl.lua` looks every 100 game ticks for a
fight that involves our citizens and no enemy, and locks the doors within twelve tiles while
it lasts; they are opened again once it is over. Told once per fight, with who and where.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'brawl.lua').read_text(encoding='utf-8')
PACE = 100


def condemned(skills):
    """Units the Moot sentenced to death whose sentence is not yet done (fortress_tribunal)."""
    cases = ((skills or {}).get('tribunal') or {}).get('cases') or {}
    return sorted(int(k) for k, c in cases.items() if c.get('sentence') == 'execute' and c.get('carried') != 'dead')


def run(steward, snapshot, act, locked, exempt=()):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'locked': locked, 'condemned': list(exempt)}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'BRAWL_RESULT:' not in output:
        raise RuntimeError('No brawl receipt')
    result = json.JSONDecoder().raw_decode(output.split('BRAWL_RESULT:', 1)[1].lstrip())[0]
    for key in ('brawls', 'locked', 'unlocked', 'skipped'):
        if result.get(key) == {}:
            result[key] = []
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
    try:
        result = run(controller.steward, snapshot, True, memory.get('locked') or [], condemned(controller.a.get('skills')))
    except Exception as exc:
        controller.loop.event('brawl_failed', error=str(exc)[:300])
        return None
    brawls = result.get('brawls') or []
    memory['locked'] = list(result.get('locked') or [])
    memory['last'] = {'fights': result.get('fights'), 'brawls': len(brawls), 'locked': len(memory['locked'])}
    seen = memory.setdefault('skipped_seen', [])
    for f in result.get('skipped') or []:
        if f.get('id') not in seen:
            seen.append(f.get('id'))
            controller.loop.event('brawl_skipped', fight=f)
    memory['skipped_seen'] = seen[-200:]
    told = memory.setdefault('told', [])
    lines = tell(brawls, told)
    memory['told'] = told[-200:]
    controller.loop.save()
    if not lines:
        return None
    controller.loop.event('brawl_doors_locked', brawls=brawls[:6], doors=len(memory['locked']))
    return 'Brawl: %s; %s.' % ('; '.join(lines[:4]), '%d doors nearby are locked while it lasts, so no one else joins in' % len(
        memory['locked']) if memory['locked'] else 'no door nearby to shut')
