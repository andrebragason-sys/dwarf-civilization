"""The refuse pit (0.100.325; owner 2026-12-21 10:07: "we probably need some kind of pit to throw these things into (look
up what players might do and implement a solution, that keeps the fort tidy)").

What players build (dwarffortresswiki.org: Garbage disposal, Atom smasher): a garbage chute with an atom smasher at its
foot. lua/refusepit.lua finds the site beside a garbage dump (a hole in a corridor wall, a sealed cell one level below
it, a short tunnel to the cell) and builds it a step at a time, each step waiting for the last to be done in the game:

  dig     the cell and its tunnel (dug blind where the dwarves cannot see)
  chute   the mouth: a channel through the corridor wall into the cell
  build   a one-tile raising drawbridge on the cell floor, a door in the tunnel, a lever outside it
  link    the lever to the bridge (a dwarf with two mechanisms)
  raise   the bridge raised: what falls in lands on the ground beneath it
  zone    a garbage dump zone over the mouth: the dwarves throw refuse in
  lock    the tunnel door locked, so nobody walks into the cell
  ready   the lever lowers the bridge to crush what lies under it (never with anyone in the cell), then raises it again:
          at spring cleaning, and whenever ten or more things lie in the cell

The refuse pass keeps taking away what reaches the other dumps (the 0.100.20 rule) until the pit works.
"""
import json

from fortress_ai import ROOT
from fortress_rules import game_now, idle, shown

SOURCE = (ROOT / 'lua' / 'refusepit.lua').read_text(encoding='utf-8')
EVERY = 1200          # One game day between passes.
SEARCH_REST = 100800  # A season, after a search found no site.
FULL = 10             # Things in the cell that call for a crush between spring cleanings.
FORM = 3              # A two-tile bridge that rises at its far end, and the zone beside the hole.
UNUSED = 14 * 1200    # A pit that has swallowed nothing for a fortnight does not work.
ORDER = ('dig', 'chute', 'build', 'link', 'raise', 'zone', 'lock', 'ready')


def run(steward, snapshot, step, pit=None, act=True, raise_=None, turn=None):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'step': step, 'act': act}
    if pit:
        payload['pit'] = pit
    if turn:
        payload['turn'] = turn
    if raise_ is not None:
        payload['raise'] = raise_
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'REFUSEPIT_RESULT:' not in output:
        raise RuntimeError('No refuse pit receipt')
    return json.JSONDecoder().raw_decode(output.split('REFUSEPIT_RESULT:', 1)[1].lstrip())[0]


def phase_done(phase, r):
    """Has the game finished this step?"""
    return {
        'dig': r.get('cell_dug') and r.get('tunnel_dug') and not r.get('old_bridge'),
        'chute': r.get('mouth_open'),
        'build': r.get('bridge') == 'built' and r.get('door') == 'built' and r.get('lever') == 'built',
        'link': r.get('linked'),
        'raise': r.get('raised') is True,
        'zone': bool(r.get('zone')),
        'lock': r.get('locked'),
    }.get(phase, False)


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('refusepit', {})
    now = game_now(snapshot)
    if idle(controller) or now is None or now - (memory.get('at') or -EVERY) < EVERY:
        return None
    act = not getattr(controller, 'dry_run', False)
    memory['at'] = now
    try:
        if not memory.get('pit'):
            if now - (memory.get('searched') or -SEARCH_REST) < SEARCH_REST:
                return None
            memory['searched'] = now
            found = run(controller.steward, snapshot, 'site', act=False).get('pit')
            if not found:
                controller.loop.event('refuse_pit_no_site')
                return None
            memory.update(pit=found, phase='dig', form=FORM)
            controller.loop.event('refuse_pit_site', pit=found)
            controller.loop.save()
            return ('Refuse pit: a garbage chute will be dug through the corridor wall at %d,%d (Elevation %d), its crushing '
                    'cell one level below.') % (found['x'], found['y'], shown(found['z0']))
        if memory.get('form') != FORM:   # 0.100.419: a pit of the first kind never swallowed a thing: it is rebuilt
            if memory.get('phase') not in (None, 'dig'):
                controller.loop.event('refuse_pit_rebuilt', was=memory.get('phase'))
            memory.update(form=FORM, phase='dig')
        pit, phase = memory['pit'], memory.get('phase', 'dig')
        turn = (skills.get('stonestore') or {}).get('turn')
        if phase == 'ready':
            return crush(controller, snapshot, memory, act)
        result = run(controller.steward, snapshot, phase, pit, act, turn=turn)
        memory['last'] = {k: result.get(k) for k in ('cell_dug', 'tunnel_dug', 'mouth_open', 'bridge', 'door', 'lever',
                                                     'linked', 'raised', 'zone', 'locked', 'items', 'units')}
        if phase_done(phase, result):
            memory['phase'] = ORDER[ORDER.index(phase) + 1]
            controller.loop.event('refuse_pit_step', done=phase, next=memory['phase'])
            controller.loop.save()
            if memory['phase'] == 'ready':
                memory.update(ready_at=now, used=False, unused_told=False)
                return 'Refuse pit: the garbage chute and its crushing bridge are ready; the dwarves throw refuse in.'
        return None
    except Exception as exc:
        controller.loop.event('refuse_pit_failed', error=str(exc)[:300])
        return None


def crush(controller, snapshot, memory, act):
    """Lower the bridge on what lies in the cell, then raise it again on the next pass."""
    pit = memory['pit']
    turn = (controller.a['skills'].get('stonestore') or {}).get('turn')
    status = run(controller.steward, snapshot, 'status', pit, act=False)
    memory['last'] = {k: status.get(k) for k in ('raised', 'items', 'units', 'locked', 'zone', 'useful')}
    if status.get('items'):
        memory['used'] = True
    now = memory.get('at') or 0
    if not memory.get('used') and memory.get('ready_at') is not None and now - memory['ready_at'] >= UNUSED and not memory.get('unused_told'):
        memory['unused_told'] = True   # What is finished is not yet what works: the other dumps are opened again (fortress_refuse).
        controller.loop.event('refuse_pit_unused', days=(now - memory['ready_at']) // 1200)
    spring = (skills_year(controller) or 0) > (memory.get('crushed_year') or 0)
    if status.get('raised') is False:
        run(controller.steward, snapshot, 'crush', pit, act, raise_=True, turn=turn)
        return None
    if status.get('raised') and (status.get('items') or 0) > 0 and (spring or (status.get('items') or 0) >= FULL) \
            and not status.get('units') and not status.get('useful'):   # never stone that can still be cut into blocks
        result = run(controller.steward, snapshot, 'crush', pit, act, raise_=False, turn=turn)
        if result.get('pull') == 'lower':
            memory['crushed_year'] = skills_year(controller)
            controller.loop.event('refuse_pit_crush', items=status.get('items'))
            controller.loop.save()
            return 'Refuse pit: the bridge comes down on %d things in the cell; they are gone.' % status.get('items')
    return None


def skills_year(controller):
    """The year spring cleaning last ran: a crush follows each one."""
    return (controller.a.get('skills', {}).get('springclean') or {}).get('year')
