"""A screw pump for a drowned stair foot (0.100.145; owner 2026-12-15 19:20: "use a screw pump, and read up on how to
use it properly").

Brassvessels' mine stair (the bypass at 95,70) went down through the deep aquifer, its faces walled on every wet level,
and met an underground lake at z131: the gallery there is drowned (7/7) and walled off, and the stair's foot on z130
holds seven sevenths of water, too deep to dig or walk. A light aquifer's dug and walled faces stop seeping (fortress_sealed),
so that water is a trapped pocket: one pump run empties it for good.

How a screw pump works (DF wiki, Screw pump and Pump; read 2026-12-15): it is two tiles long; the intake end is
walkable and draws from the tile directly below it, so it stands over open space above the water; the solid output
end pours onto the tile beyond, on the pump's own level, never higher; water cannot flow back through it; it needs
a block, an enormous corkscrew and a pipe section, and 10 power or a dwarf working it by hand; it stops when the
output side is full, and it cannot lift the last seventh.

pump.lua chooses the stair's dry side and does the work in order: the sealing wall beside the stair taken down, its
floor channelled (which digs the tile below into a ramp beside the foot: the sump), a small cistern dug beyond, the
pump placed (quickfort; buildingplan brings the parts) and worked by hand until the foot is dry. This module orders the
parts (a wooden corkscrew at the carpenter's, an iron pipe at the forge), keeps the hatch over the stair open while
the work goes on, and when the foot is dry tells the rooms that the mine may go on below the lake's level.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'pump.lua').read_text(encoding='utf-8')
PACE = 600          # Ticks between passes: half a game day.
MESSAGES = {
    'preparing': 'Mine: the stair at {x},{y} is drowned at its foot (z{foot}); a screw pump will empty it. The wall beside '
                 'the stair comes down and a sump and a cistern are dug.',
    'placing': 'Mine: the screw pump is being placed beside the drowned stair (a wooden corkscrew and an iron pipe are made for it).',
    'pumping': 'Mine: the screw pump is built; a dwarf works it by hand, pouring the water from the stair foot into the cistern.',
    'dry': 'Mine: the stair foot at z{foot} is dry; the mine goes on below the lake.',
    'no_dry_side': 'Mine: the drowned stair at {x},{y} has no dry side for a pump; it waits.',
}


def _mem(controller):
    return controller.a.setdefault('skills', {}).setdefault('pump', {})


def _rooms(controller):
    return controller.a.setdefault('skills', {}).setdefault('rooms', {})


def wanted(controller):
    """The drowned stair a pump is for, or None: the mine's bypass stair, once its level below has met a lake."""
    rooms = _rooms(controller)
    bp = rooms.get('mine_bypass')
    if not bp or rooms.get('pumped_dry'):
        return None
    # 0.100.151 (owner 2026-12-16: "try nr1, then nr2"): no single pump by itself any more. Its cistern, dug under the
    # aquifer, drowned in the drip from the rock above; a new stair away from the lake goes first, then a pump stack.
    if rooms.get('deep_route') != 'pump':
        return None
    records = rooms.get('rooms') or {}
    if not any((r or {}).get('status') in ('breached', 'flooded') and (r or {}).get('breach', 'water') != 'a cavern'
               for r in records.values()):
        return None
    top = rooms.get('quarter_top')
    if not top:
        return None
    # The bypass starts on mine level bp['level'] (mine1 lies one level under the quarter's bottom).
    from fortress_quarter import LEVELS
    return {'x': bp['x'], 'y': bp['y'], 'top': top - LEVELS - bp['level']}


def run(steward, snapshot, spot, act):
    from fortress_autonomy import lua_string
    payload = dict(spot, save=snapshot['save'], site=snapshot['site'], act=act)
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'PUMP_RESULT:' not in output:
        raise RuntimeError('No pump receipt')
    return json.JSONDecoder().raw_decode(output.split('PUMP_RESULT:', 1)[1].lstrip())[0]


def wants(controller):
    """Parts for the pump from the last reading: one corkscrew and one pipe section, until it is built."""
    m = _mem(controller)
    last = m.get('last') or {}
    if m.get('status') not in ('preparing', 'placing', 'building'):
        return {}
    want = {}
    if not last.get('corkscrews'):
        want['corkscrew'] = 1
    if not last.get('pipes'):
        want['iron_pipe'] = 1
    return want


def active(skills):
    """Work is going on at the pump: the hatch over the stair stays open for the miners and builders."""
    return ((skills or {}).get('pump') or {}).get('status') in ('preparing', 'placing', 'building', 'pumping')


def step(controller, snapshot):
    m = _mem(controller)
    if idle(controller):
        return None
    spot = wanted(controller)
    if not spot:
        return None
    if not due(m, game_now(snapshot), PACE):
        return None
    try:
        if m.get('side'):   # 0.100.147: the side chosen when the work began is kept.
            spot = dict(spot, side=m['side'])
        result = run(controller.steward, snapshot, spot, True)
    except Exception as exc:
        controller.loop.event('pump_failed', error=str(exc)[:300])
        return None
    m['last'] = {k: result.get(k) for k in ('foot', 'water', 'pipes', 'corkscrews', 'todo', 'side', 'built')}
    if result.get('side') and result.get('status') not in ('dry', 'no_dry_side'):
        m['side'] = result['side']
    before, now = m.get('status'), result.get('status')
    m['status'] = now
    message = None
    if now != before:
        controller.loop.event('pump_' + str(now), spot=spot, result=result)
        if now in MESSAGES:
            message = MESSAGES[now].format(x=spot['x'], y=spot['y'], foot=result.get('foot'))
    if now == 'dry' and result.get('foot'):
        rooms = _rooms(controller)
        rooms['pumped_dry'] = {'x': spot['x'], 'y': spot['y'], 'z': result['foot']}
        records = rooms.get('rooms') or {}
        for name, rec in list(records.items()):  # Levels given up to the water below the lake are judged again.
            if name.startswith('mine') and (rec or {}).get('status') in ('skipped', 'flooded') and \
                    (rec or {}).get('why') in ('wet gallery', 'bypass drowned'):
                records.pop(name, None)
    controller.loop.save()
    return message
