"""The hospital's work (0.80.0; owner, 2026-12-07 22:52: "there are 97 injured
dwarves and no working hospital").

Two hospitals stood, with beds, four doctors posted and a chief medical dwarf,
but not one dwarf had the diagnosis, surgery or bone-setting labors: 95 wounded
waited to be diagnosed, and 48 for a crutch the fort did not have. Every game
day `medical.lua`:

  - lets every doctor posted to a hospital, and the chief medical dwarf, do all
    the hospital's work (diagnosis, surgery, bone-setting, suturing, dressing
    wounds), joining any work detail that keeps those labors to its members;
  - lets more dwarves diagnose (the most skilled; not soldiers, nobles or
    miners) until one in fifteen citizens can, at least four;
  - reports who needs what, and the hospitals' supplies.

Crutches and splints are made at the carpenter's for those who wait for them
(and five of each kept for every hospital).
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'medical.lua').read_text(encoding='utf-8')
TRACTION = (ROOT / 'lua' / 'traction.lua').read_text(encoding='utf-8')
DAY = 1200
PER_HOSPITAL = 5


def diagnosers_wanted(citizens, waiting=0):
    """One in fifteen citizens, at least four; more while many wait (one for every four
    waiting, up to one in six citizens): after the elf siege of 261, 77 waited."""
    base = max(4, (citizens or 0) // 15)
    return max(base, min((waiting or 0) // 4, max(4, (citizens or 0) // 6)))


DISPATCH = 20      # Medical jobs handed out at most, a day.


def run(steward, snapshot, act, want, emergency=False):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'want': want, 'emergency': emergency}
    payload['dispatch'] = DISPATCH  # Free medical jobs handed to hale, idle dwarves (0.99.6).
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'MEDICAL_RESULT:' not in output:
        raise RuntimeError('No medical receipt')
    result = json.JSONDecoder().raw_decode(output.split('MEDICAL_RESULT:', 1)[1].lstrip())[0]
    for key in ('added', 'hospitals'):
        if result.get(key) == {}:
            result[key] = []
    if result.get('needs') == []:
        result['needs'] = {}
    return result


def traction(controller, snapshot):
    """0.100.215: a traction bench planned in every hospital without one, and the mechanic asked for the benches the
    plans wait for (the stock table's demand, for two game weeks, renewed each day it is still short)."""
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': True}
    output = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + TRACTION)
    if 'TRACTION_RESULT:' not in output:
        raise RuntimeError('No traction receipt')
    result = json.JSONDecoder().raw_decode(output.split('TRACTION_RESULT:', 1)[1].lstrip())[0]
    from fortress_stocks import ask
    now = game_now(snapshot)
    ask(controller, 'traction_bench', max(0, (result.get('waiting') or 0) - (result.get('items_free') or 0)),
        now + 14 * DAY, now, replace=True)
    return result


def wants(controller):
    """Crutches and splints for the carpenter, from the last reading."""
    last = ((controller.a.get('skills') or {}).get('medical') or {}).get('last') or {}
    if not last:
        return {}
    hospitals = len(last.get('hospitals') or [])
    needs = last.get('needs') or {}
    want = {}
    crutches = needs.get('rq_crutch', 0) + PER_HOSPITAL * hospitals - (last.get('crutches') or 0)
    splints = needs.get('rq_immobilize', 0) + PER_HOSPITAL * hospitals - (last.get('splints') or 0)
    if crutches > 0:
        want['crutch'] = min(crutches, 6)
    if splints > 0:
        want['splint'] = min(splints, 6)
    return want


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('medical', {})
    if idle(controller):
        return None
    if not due(memory, game_now(snapshot), DAY):
        return None
    try:
        waiting = ((memory.get('last') or {}).get('needs') or {}).get('rq_diagnosis', 0)
        # A quarter of the fort waiting to be seen: soldiers and miners may be taught too (0.99.2).
        emergency = waiting > (snapshot.get('citizens') or 0) // 4
        result = run(controller.steward, snapshot, True, diagnosers_wanted(snapshot.get('citizens'), waiting), emergency)
    except Exception as exc:
        controller.loop.event('medical_failed', error=str(exc))
        return None
    memory['last'] = {k: result.get(k) for k in ('needs', 'labors', 'hospitals', 'crutches', 'splints',
                                                 'traction_benches', 'wounded', 'patient_diagnosers')}
    controller.loop.save()
    messages = []
    if result.get('hospitals'):
        try:
            bench = traction(controller, snapshot)
            memory['traction'] = bench
            if bench.get('placed'):
                controller.loop.event('traction_bench_planned', placed=bench['placed'], hospitals=bench.get('hospitals'))
                messages.append('Hospital: %d traction bench(es) planned in the hospitals; the mechanic makes them from a '
                                'table, a mechanism and a chain or rope.' % bench['placed'])
            if bench.get('no_room') and not memory.get('traction_no_room_told'):
                memory['traction_no_room_told'] = True
                messages.append('Hospital: no free tile against a wall for a traction bench in %s.' % ', '.join(bench['no_room']))
        except Exception as exc:
            controller.loop.event('traction_failed', error=str(exc)[:300])
    if result.get('added'):
        controller.loop.event('medical_staff', added=result['added'])
        doctors = [a['name'].split(',')[0].split(' "')[0] for a in result['added'] if a.get('role') == 'doctor']
        helpers = [a['name'].split(',')[0].split(' "')[0] for a in result['added'] if a.get('role') != 'doctor']
        if doctors:
            messages.append('Hospital: %s may now diagnose, operate and set bones.' % ', '.join(doctors[:5]))
        if helpers:
            messages.append('Hospital: %s may now diagnose and dress wounds.' % ', '.join(helpers[:5]))
    given = result.get('dispatched') if isinstance(result.get('dispatched'), list) else []
    if given:
        memory['dispatched'] = memory.get('dispatched', 0) + len(given)
        controller.loop.event('medical_dispatched', jobs=given[:12])
        if not memory.get('dispatch_told'):
            memory['dispatch_told'] = True
            messages.append('Hospital: the doctors lie wounded themselves, so the waiting patients are seen by any hale dwarf '
                            'who can: %s.' % ', '.join('%s to %s' % (g['doctor'].split(',')[0].split(' "')[0],
                                                                       g['patient'].split(',')[0].split(' "')[0]) for g in given[:4]))
    # 0.100.143: wounded and no hospital. Brassvessels' hospital room stood furnished for a year with no
    # zone ('M' is no quickfort code); after a human raider struck, three wounded dwarves died of thirst
    # where they lay, nobody carrying them to a bed or bringing them water. The hospital room goes first.
    rooms = controller.a.setdefault('skills', {}).setdefault('rooms', {})
    if result.get('wounded') and not result.get('hospitals'):
        if 'hospital' not in (rooms.get('urgent_rooms') or []):
            rooms['urgent_rooms'] = sorted(set(rooms.get('urgent_rooms') or []) | {'hospital'})
            controller.loop.event('no_hospital', wounded=result.get('wounded'))
            messages.append('Hospital: %d dwarves are wounded and the fort has no hospital; it is built first.' % result['wounded'])
    elif result.get('hospitals') and 'hospital' in (rooms.get('urgent_rooms') or []):
        rooms['urgent_rooms'] = [n for n in rooms['urgent_rooms'] if n != 'hospital']
    needs = result.get('needs') or {}
    waiting = needs.get('rq_diagnosis', 0)
    before = memory.get('waiting')
    memory['waiting'] = waiting
    if before is None or (waiting and abs(waiting - before) >= 10) or (before and not waiting):
        controller.loop.event('medical_waiting', needs=needs)
        if waiting or before:
            messages.append('Hospital: %d dwarves wait to be diagnosed, %d for a crutch (%d crutches, %d splints in the fort).' % (
                waiting, needs.get('rq_crutch', 0), result.get('crutches', 0), result.get('splints', 0)))
    return ' '.join(messages) or None
