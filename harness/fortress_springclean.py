"""Spring cleaning (0.100.310; owner, 2026-12-21 10:07: "There is an obscene amount of corpses/skeletons and trash strewn
about the inside of the fortress, make sure we run a scan once a year (maybe spring cleaning like), to find and address
the issue, we probably need some kind of pit to throw these things into").

Once a year, early in spring (and at once the first time), lua/springclean.lua sweeps the fort as a player does with the
items screen: what lies about under the roof is counted by kind and level; our own dead are let be carried to their
tombs, and the graves still missing (our dead lying, less the coffins standing empty) go to the rooms pass, which lays
round or diamond crypt halls for them (fortress_rooms.memorial_hall, kind 'crypt'); every other body, part, remains and
worn piece of clothing is marked for the garbage dump at once. What the dwarves carry to a dump is taken away there by the
refuse pass (lua/refuse.lua, as a pit would: the 0.100.20 rule), which now takes the bodies of beasts and strangers too.
"""
import json

from fortress_ai import ROOT
from fortress_rules import game_now, idle

SOURCE = (ROOT / 'lua' / 'springclean.lua').read_text(encoding='utf-8')
SPRING = 100800   # The first season of the year, in ticks.


def run(steward, snapshot, act):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'SPRING_RESULT:' not in output:
        raise RuntimeError('No spring cleaning receipt')
    result = json.JSONDecoder().raw_decode(output.split('SPRING_RESULT:', 1)[1].lstrip())[0]
    for key in ('counts', 'levels'):
        if result.get(key) == []:
            result[key] = {}
    return result


def due_now(memory, snapshot):
    """Once a year in spring, and at once if it has never run."""
    year, tick = snapshot.get('year'), snapshot.get('tick') or 0
    if year is None:
        return False
    if memory.get('year') is None:
        return True
    return year > memory['year'] and tick < SPRING


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('springclean', {})
    if idle(controller) or not due_now(memory, snapshot):
        return None
    try:
        result = run(controller.steward, snapshot, not getattr(controller, 'dry_run', False))
    except Exception as exc:
        controller.loop.event('spring_cleaning_failed', error=str(exc)[:300])
        return None
    memory.update(year=snapshot.get('year'), at=game_now(snapshot), graves_needed=result.get('graves_needed') or 0,
                  counts=result.get('counts'), levels=result.get('levels'), marked=result.get('marked'))
    controller.loop.event('spring_cleaning', **{k: result.get(k) for k in
                                                ('counts', 'levels', 'marked', 'unforbidden', 'empty_coffins', 'graves_needed')})
    controller.loop.save()
    counts = result.get('counts') or {}
    found = ', '.join('%d %s' % (v, k) for k, v in sorted(counts.items(), key=lambda kv: -kv[1])) or 'nothing lying about'
    worst = sorted((result.get('levels') or {}).items(), key=lambda kv: -kv[1])[:3]
    where = '; most on %s' % ', '.join('Elevation %s (%d)' % kv for kv in worst) if worst else ''
    more = ' %d graves are still missing for our dead: crypt halls will be dug.' % result['graves_needed'] \
        if result.get('graves_needed') else ''
    return 'Spring cleaning: %s%s. %d marked for the dump.%s' % (found, where, result.get('marked') or 0, more)
