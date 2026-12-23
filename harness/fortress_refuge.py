"""The refuge and the surface hatches (0.100.177): steps 1 and 2 of the defence plan (claude/defence-plan.md), approved
by the owner 2026-12-16 22:25.

Once a game day `refuge.lua`:

  - keeps a burrow "Refuge" over the grand city's finished rooms and its stair, and points the civilian alert at it
    (at it alone while it holds food and drink for two days and beds for a third of the fort; with "Inside" until then);
  - puts a hatch on every way down from the gate's level that has none, so the gate's hatch is not the only lock, and
    hands the list to the defence pass and the watcher's reflex, which lock and open them with the gate.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'chokepoint.lua').read_text(encoding='utf-8') + '\n' + (ROOT / 'lua' / 'refuge.lua').read_text(encoding='utf-8')
DAY = 1200


def tiles(skills):
    """The Refuge: every tile of the grand city's finished rooms (streets, homes, tavern, hospital, temple ...) and the
    stair that serves them."""
    from fortress_rooms import city_rooms
    records = ((skills.get('rooms') or {}).get('rooms') or {})
    seen, out = set(), []
    for name, rec in city_rooms(skills).items():
        if (records.get(name) or {}).get('status') not in ('done', 'furnishing'):
            continue
        for t in (rec.get('tiles') or []) + [c for cell in rec.get('cells') or [] for c in cell.get('tiles') or []]:
            k = (t['x'], t['y'], t['z'])
            if None not in k and k not in seen:
                seen.add(k)
                out.append({'x': t['x'], 'y': t['y'], 'z': t['z']})
    return out


def run(steward, snapshot, act, refuge, gate, keep=()):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'tiles': refuge, 'gate': gate, 'keep': [k for k in keep if k],
               'citizens': snapshot.get('citizens', 0)}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'REFUGE_RESULT:' not in output:
        raise RuntimeError('No refuge receipt')
    result = json.JSONDecoder().raw_decode(output.split('REFUGE_RESULT:', 1)[1].lstrip())[0]
    for key in ('hatches', 'removed'):
        if result.get(key) == {}:
            result[key] = []
    return result


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('refuge', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), DAY):
        return None
    gate = (skills.get('rooms') or {}).get('gate')
    try:
        well = (((skills.get('well') or {}).get('plan') or {}).get('hatch'))
        result = run(controller.steward, snapshot, True, tiles(skills), gate, [(skills.get('rooms') or {}).get('mine_seal_at'), well,
                      __import__('fortress_quarryway').hatch_of(skills.get('quarryway') or {})] + [c for c in (skills.get('quarryway') or {}).get('closed') or [] if 'x' in c])
        if result.get('removed'):
            controller.loop.event('hatches_removed', hatches=result['removed'])
    except Exception as exc:
        controller.loop.event('refuge_failed', error=str(exc)[:300])
        return None
    before = memory.get('last') or {}
    memory['last'] = {k: result.get(k) for k in ('refuge', 'tiles', 'food', 'drink', 'beds', 'ready', 'alert', 'hatches')}
    controller.loop.save()
    messages = []
    if result.get('created') or result.get('alert_changed'):
        controller.loop.event('refuge_set', tiles=result.get('tiles'), ready=result.get('ready'), food=result.get('food'),
                              drink=result.get('drink'), beds=result.get('beds'))
        messages.append('Defence: the civilian alert now sends the citizens to the Refuge on the grand city floors '
                        '(%d food, %d drink, %d beds there)%s.' % (
                            result.get('food') or 0, result.get('drink') or 0, result.get('beds') or 0,
                            '' if result.get('ready') else ', and to the old shelter too until the Refuge is stocked'))
    if result.get('placed'):
        controller.loop.event('surface_hatches_placed', count=result['placed'], hatches=result.get('hatches'))
        messages.append('Defence: %d more way%s down from the surface %s a hatch, locked with the gate in danger.' % (
            result['placed'], '' if result['placed'] == 1 else 's', 'gets' if result['placed'] == 1 else 'get'))
    return ' '.join(messages) or None
