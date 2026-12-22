"""Things that clear away with time (0.100.78; owner 2026-12-11 08:13: "fix dead units and deteriorate
(for non dwarf corpses) on a regular interval, if we can run whatever cleanups help based on how long
they've been there so things don't pile up too much that would be good ... it's kind of like they are
clearing naturally over time"; and "can we clear smoke based on its age?").

After an elf siege the game ran at 1-5 frames a second: 825 of the 1,069 units it walks every tick were
dead, 596 corpses and 978 body parts lay about, and 24,128 flows sat in its list. Once a game day
`cleanup.lua` lets the dead flows go, lets smoke that has hung in one place for a week go, wears down
the bodies of anything but dwarves outside coffins until they crumble after about a month, and once a
game month runs DFHack's fix/dead-units.

0.100.82 (owner 2026-12-12: "lets make sure not to use the 'this worker is specialized...' tag, as that
makes so many dwarves not pick up random tasks they could be doing"): the same daily pass lifts the
specialist lock (unit.flags4.only_do_assigned_jobs) from every citizen; 104 of 123 had it.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'cleanup.lua').read_text(encoding='utf-8')
DAY = 1200
MONTH = 28 * DAY
# 0.100.351 (owner 2026-12-21 22:28: "can we do something about clearing these things up when they become unmanageable"):
# harmless clouds that linger three days are let go (one day once the flow list passes FLOW_CAP), and dead creatures are
# struck from the rolls daily, not monthly, while more than UNIT_CAP units are in the list the game walks every tick.
FLOW_CAP, LINGER_DAYS, UNIT_CAP = 20000, 3, 600
# 0.100.352: at 22:43 51,854 of Brassvessels' 51,876 flows were already marked dead and still in the list; waking their
# pools does not make the game drop them, and only a reload clears the list. Above DEAD_FLOWS_RELOAD dead flows the
# cleanup says once that a save and reload is wanted (the owner decides whether the harness may do that itself).
DEAD_FLOWS_RELOAD = 20000
ORDERS_STUCK_DAYS = 5   # the timer cycles within seconds; five equal daily readings by chance is all but impossible


def run(steward, snapshot, act, months):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'months': months,
               'flow_cap': FLOW_CAP, 'linger_days': LINGER_DAYS, 'unit_cap': UNIT_CAP}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'CLEANUP_RESULT:' not in output:
        raise RuntimeError('No cleanup receipt')
    return json.JSONDecoder().raw_decode(output.split('CLEANUP_RESULT:', 1)[1].lstrip())[0]


def orders_stuck(memory, result):
    """0.100.362: True once the game's work-order check (plotinfo.manager_timer) has shown the same value at
    ORDERS_STUCK_DAYS daily passes in a row while there are orders. At Brassvessels it stood at 2 with 0 of 51 orders
    active until a reload on 2026-12-22 set it going again. Call once per pass: it counts the pass."""
    timer = result.get('manager_timer')
    if timer is None or not result.get('orders'):
        memory.pop('timer_days', None)
        return False
    if memory.get('timer') == timer:
        memory['timer_days'] = memory.get('timer_days', 0) + 1
    else:
        memory['timer'], memory['timer_days'] = timer, 0
    return memory.get('timer_days', 0) >= ORDERS_STUCK_DAYS


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('cleanup', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, DAY):
        return None
    months = (now - memory['units_at']) // MONTH if memory.get('units_at') is not None else 1
    try:
        result = run(controller.steward, snapshot, True, months)
    except Exception as exc:
        controller.loop.event('cleanup_failed', error=str(exc)[:300])
        return None
    if result.get('dead_units') is not None:
        memory['units_at'] = now
    dead = result.get('flows_dead') or 0
    stuck = orders_stuck(memory, result)
    if dead > DEAD_FLOWS_RELOAD and not memory.get('reload_told'):
        memory['reload_told'] = True
        controller.loop.event('reload_wanted', flows=result.get('flows'), flows_dead=dead, active_units=result.get('active_units'),
                              flow_where=result.get('flow_where'))
    elif stuck and not memory.get('reload_told'):
        memory['reload_told'] = True
        controller.loop.event('reload_wanted', reason='work orders stuck', manager_timer=result.get('manager_timer'),
                              orders=result.get('orders'), days=memory.get('timer_days'))
    elif dead <= DEAD_FLOWS_RELOAD and not stuck:
        memory.pop('reload_told', None)
    memory['last'] = result
    controller.loop.save()
    told = []
    if result.get('bodies_gone'):
        told.append('%d bodies of beasts and enemies crumbled to dust' % result['bodies_gone'])
    if result.get('dead_units'):
        told.append('%d long-dead creatures struck from the rolls' % result['dead_units'])
    if result.get('specialists'):
        told.append('%d dwarves no longer keep only to their own trade' % result['specialists'])
    if result.get('smoke_aged'):
        told.append('%d wisps of old smoke cleared' % result['smoke_aged'])
    aged = (result.get('flows_aged') or 0) - (result.get('smoke_aged') or 0)
    if aged > 0:
        told.append('%d lingering clouds of mist, miasma and dust cleared' % aged)
    if told:
        controller.loop.event('cleanup', **{k: result.get(k) for k in ('bodies_gone', 'dead_units', 'smoke_aged', 'flows_aged', 'flows_dead',
                                                                        'flows_crowded', 'flow_types', 'flow_where', 'specialists',
                                                                        'active_units', 'flows')})
        return 'Time: %s.' % '; '.join(told)
    return None
