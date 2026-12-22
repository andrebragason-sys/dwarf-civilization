"""The first quarters given up (0.100.416; the owner, 2026-12-22 21:15: "we should also make sure to disband the initial
dormitory and offices when we've built replacements in the main fort").

A new fort sleeps in a dormitory and keeps its books in a shallow office. Once the main fortress has a private bedroom for
everyone and SPARE_NOW standing empty, the dormitories above it lose their zone and their beds are taken down for use
elsewhere (lua/retire.lua). Officers move to offices of the main fortress as these are furnished; when every officer sits
there, the shallow offices go too. What is given up is remembered, so no rule lays it out again.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'retire.lua').read_text(encoding='utf-8')
DAY = 1200
SPARE_NOW = 10        # Empty private bedrooms before the dormitory goes; the next twenty are on their way (fortress_rooms.SPARE_BEDROOMS).
DORMS = ('dorm2', 'dorm3')


def run(steward, snapshot, top, dorm, offices, act):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'top': top, 'dorm': dorm, 'offices': offices, 'act': act}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'RETIRE_RESULT:' not in output:
        raise RuntimeError('No retire receipt')
    return json.JSONDecoder().raw_decode(output.split('RETIRE_RESULT:', 1)[1].lstrip())[0]


def dorm_ready(skills):
    """Everyone has a bedroom of their own, and there are some to spare."""
    last = (skills.get('housing') or {}).get('last') or {}
    return bool(last) and not last.get('without') and (last.get('free') or 0) >= SPARE_NOW


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('retire', {})
    rooms = skills.setdefault('rooms', {})
    now = game_now(snapshot)
    if idle(controller) or rooms.get('quarter_top') is None or memory.get('finished') or not due(memory, now, DAY):
        return None
    given_up = rooms.setdefault('given_up', [])
    dorm = 'dorm' in given_up or dorm_ready(skills)
    offices = 'offices' in given_up
    act = not getattr(controller, 'dry_run', False)
    got = run(controller.steward, snapshot, rooms['quarter_top'], dorm, offices, act)
    if not offices and got.get('officers') and got.get('below', 0) >= got['officers'] and act:   # every officer sits below now
        offices = True
        got = dict(run(controller.steward, snapshot, rooms['quarter_top'], dorm, True, act), moved=got.get('moved') or [])
    memory['last'] = got
    said = []
    if got.get('moved'):
        controller.loop.event('officers_moved_below', officers=got['moved'])
        said.append('%s moved to an office in the main fortress' % ', '.join(n.split(',')[0] for n in got['moved']))
    for name, on, text in (('dorm', dorm, 'the first dormitory is given up: everyone has a bedroom in the main fortress'),
                           ('offices', offices, 'the first offices are given up: every officer sits in the main fortress')):
        if on and name not in given_up:
            given_up.append(name)
            controller.loop.event('first_quarters_given_up', what=name, taken_down=got.get('taken_down'))
            said.append(text)
    if dorm and offices and not got.get('old_dorms') and not got.get('old_offices'):
        memory['finished'] = True
    controller.loop.save()
    return 'Housing: %s.' % '; '.join(said) if said else None
