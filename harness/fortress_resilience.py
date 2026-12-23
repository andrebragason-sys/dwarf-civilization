"""Resilience: find another way when the first one fails (0.100.96; owner 2026-12-14: "go through all the errors
and stalls Raptorpicks went through during its collapse, and make the harness more adaptable and resilient
against the problems it encountered, so that it will find a way to accomplish what it needs to do").

What Raptorpicks met, and what is done about it here:
  * Drink at nothing for eight game hours while the old well rule stood stuck (274 times: "a mechanism needs
    hard stone and the fort has none above the aquifer"); 18 died of thirst. The drink ladder: brewing (the
    steward), the well house (fortress_wellhouse), and when drink is short with no working well, a Water Source
    zone on open water a dwarf can walk to.
  * Food for 38 citizens while 90 people ate (fixed in 0.100.95); 64 starved. The food ladder adds a Fishing zone
    on reachable water when food runs short.
  * The mayor was openly a necromancer ("Tirist Langgudushrir, mayor necromancer", appointed sheriff by the
    harness) and raised the dead 117 times in the last fight. Anyone the game names a necromancer is recorded as
    found out (revelations.json), kept out of every office (fortress_skills.choose_officers) and expelled by the
    council's proclamation (fortress_tribunal).
  * Stalls reported again and again without anything changing (the stuck ledger, escalate()): a stuck well rule
    gives up for the well house; rooms whose ground nobody can reach are left (fortress_rooms); idle digging
    brings more miners each time; any other stall that comes back is told once as needing a change.
"""
import json

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'resilience.lua').read_text(encoding='utf-8')
DAY = 1200
DRINK_PER_HEAD = 2      # Below this many drinks a head, with no working well, the dwarves need open water.
FOOD_PER_HEAD = 2       # Below this much food a head the food ladder's next rung is taken.


def run(steward, snapshot, **rungs):
    from fortress_autonomy import lua_string
    payload = dict({'site': snapshot['site'], 'act': bool(rungs)}, **rungs)
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'RESILIENCE_RESULT:' not in output:
        raise RuntimeError('No resilience receipt')
    result = json.JSONDecoder().raw_decode(output.split('RESILIENCE_RESULT:', 1)[1].lstrip())[0]
    if result.get('threats') == {}:
        result['threats'] = []
    return result


def rungs(state):
    """Which emergency rungs the hold needs now, from what the game shows."""
    heads = max(state.get('dwellers') or 0, state.get('citizens') or 0, 1)
    want = {}
    if state.get('working_wells', 0) == 0 and (state.get('drink') or 0) < DRINK_PER_HEAD * heads \
            and (state.get('zones') or {}).get('water') == 0:
        want['water_zone'] = True
    if (state.get('food') or 0) < FOOD_PER_HEAD * heads and (state.get('zones') or {}).get('fishing') == 0:
        want['fishing'] = True
    return want


def reveal_open(directory, threats, year=None, tick=None):
    """Record the hold's openly named necromancers as found out, as fortress_masks records the unmasked."""
    from fortress_masks import game_date, read_json
    import time
    path = directory / 'revelations.json'
    data = read_json(path, {}) or {}
    revealed = data.setdefault('revealed', {})
    fresh = []
    for t in threats:
        key = str(t['id'])
        if key in revealed:
            continue
        revealed[key] = {'own': t['name'].split(',')[0], 'shown': t['name'].split(',')[0], 'citizen': t.get('citizen'),
                         'role': t.get('role', 'necromancer'), 'role_words': 'a ' + t.get('role', 'necromancer'),
                         'how': 'the game names them a ' + t.get('role', 'necromancer'), 'year': year, 'tick': tick,
                         'date': game_date(year, tick) if year is not None else None, 'at': time.time()}
        fresh.append(key)
    if fresh:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    return fresh


def unfit(skills, directory):
    """Who may hold no office: the found out (vampires, necromancers, werebeasts) and the openly named."""
    from fortress_masks import revealed
    out = {int(k) for k, v in (revealed(directory) or {}).items()
           if v.get('role') in ('vampire', 'necromancer', 'werebeast') and str(k).isdigit()}
    out |= {t['id'] for t in ((skills.get('resilience') or {}).get('threats') or [])}
    return out


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('resilience', {})
    if idle(controller):
        return None
    now = game_now(snapshot)
    emergency = memory.get('emergency')
    if not due(memory, now, DAY // 2 if emergency else DAY):
        return None
    state = run(controller.steward, snapshot)
    skills['_site'] = snapshot.get('site')  # For the sealing script's guard (0.100.101).
    messages = flood_watch(controller, skills, memory, state)
    memory.update(threats=state.get('threats') or [], last={k: state.get(k) for k in
                  ('drink', 'food', 'dwellers', 'citizens', 'wells', 'working_wells', 'zones')})
    fresh = reveal_open(controller.loop.directory, memory['threats'], snapshot.get('year'), snapshot.get('tick'))
    for key in fresh:
        who = next(t for t in memory['threats'] if str(t['id']) == key)
        controller.loop.event('threat_found_out', unit=who['id'], name=who['name'], role=who['role'])
        messages.append('Danger: the game names %s a %s. No office is theirs, and the council\'s proclamation '
                        'sends them away.' % (who['name'].split(',')[0], who.get('role', 'necromancer')))
    want = rungs(state)
    for rung in memory.get('force') or []:  # Asked for by a way round (fortress_workaround, 0.100.121).
        if (state.get('zones') or {}).get('fishing' if rung == 'fishing' else 'water') == 0:
            want[rung] = True
    # 0.100.99: a water zone is not a drink. Safetytrumpets had one (on water seven deep, which the dwarves would not
    # drink from), so the emergency was thought met while drink stood at nothing and all seven died of thirst.
    thirsty = not state.get('working_wells') and (state.get('drink') or 0) < DRINK_PER_HEAD * max(
        state.get('dwellers') or 0, state.get('citizens') or 0, 1)
    memory['emergency'] = bool(want) or thirsty
    messages += drink_guard(controller, skills, memory, state, thirsty)
    well = skills.get('well') or {}
    if thirsty and well.get('status') not in ('working', 'planned', 'ready_to_build') and well.get('approach') not in ('over_water', 'lake') \
            and memory.get('thirst_survey') != now // DAY:
        memory['thirst_survey'] = now // DAY   # Once a day: survey again, so water that stands below a floor is used.
        well.pop('plan', None)
        well.pop('checked_at', None)
        well['status'] = 'unplanned'
        controller.loop.event('thirst_well_resurvey', drink=state.get('drink'), dwellers=state.get('dwellers'))
    if want:
        result = run(controller.steward, snapshot, **want)
        for rung, label, words in (('water_zone', 'water_zone', 'a water source on open water, so the dwarves can drink'),
                                   ('fishing', 'fishing_zone', 'a fishing zone on open water')):
            if rung not in want:
                continue
            got = result.get(label) or {}
            told = memory.setdefault('told', {})
            controller.loop.event('resilience_rung', rung=rung, result=got, drink=state.get('drink'), food=state.get('food'),
                                  dwellers=state.get('dwellers'))
            if got.get('status') == 'made':
                messages.append('Survival: %s (drink %s, food %s for %s mouths).' % (
                    words, state.get('drink'), state.get('food'), state.get('dwellers')))
            elif told.get(rung) != got.get('status'):
                messages.append('Survival: %s was wanted but %s.' % (words, got.get('why') or got.get('status')))
            told[rung] = got.get('status')
    controller.loop.save()
    return ' '.join(messages) or None


def escalate(controller, key, count, text):
    """The stuck ledger: a stall reported again means the way tried is not working; change something."""
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('resilience', {})
    ledger = memory.setdefault('escalated', {})
    if count < 2:
        return None
    if key == 'service:well':
        well = skills.setdefault('well', {})
        from fortress_wellhouse import plan_for
        if plan_for(skills) is not None:  # The well house can be dug: it takes over (the old rule stands down for it).
            if ledger.get(key):
                return None
            ledger[key] = count
            controller.loop.event('stall_escalated', stall=key, count=count, action='well house takes over')
            return 'Escalated: the old well rule has stood still %d times; the well house takes over.' % count
        if well.get('status') != 'exhausted':
            well['status'] = 'exhausted'
            well['exhausted_by'] = 'stuck ledger: %s' % text[:120]
            controller.loop.event('stall_escalated', stall=key, count=count, action='old well rule gives up; well house')
            return ('Escalated: the old well rule has stood still %d times; it gives up, and the well house and the '
                    'water ladder take over.' % count)
        return None
    if key == 'digging':
        memory['extra_miners'] = min(10, memory.get('extra_miners', 0) + 2)
        controller.loop.event('stall_escalated', stall=key, count=count, action='more miners', extra=memory['extra_miners'])
        return 'Escalated: digging stood idle again; %d more miners are wanted.' % memory['extra_miners']
    if key.startswith('unreachable:'):
        return None  # fortress_rooms leaves the rooms whose ground nobody reaches.
    try:  # 0.100.121: the playbook's ways round any stall seen again.
        from fortress_workaround import encounter
        said = encounter(controller, 'stall', key, {'text': text[:200], 'times': count})
        if said:
            return said
        if 'stall:' + key in ((skills.get('workaround') or {}).get('open') or {}):
            return None   # A way round it is being tried.
    except Exception as exc:
        controller.loop.event('workaround_failed_to_run', stall=key, error=str(exc)[:200])
    if ledger.get(key):
        return None
    ledger[key] = count
    controller.loop.event('stall_escalated', stall=key, count=count, action='told')
    return 'Escalated: "%s" has come back %d times and needs another way.' % (text[:140], count)


FLOOD_ROOMS = 2     # Rooms found flooded since the last check that make a flood worth telling.


def flood_watch(controller, skills, memory, state):
    """0.100.99 (Safetytrumpets drowned, year 252): the water watch kept running, its takings told; rooms that
    flood are told as a flood, with where water stands now; and the well rule is sent to put a well over it."""
    messages = []
    if not state.get('water_watch'):
        try:
            from fortress_management import install_water_watch
            install_water_watch(controller.steward)
            controller.loop.event('water_watch_installed')
        except Exception as exc:
            controller.loop.event('water_watch_failed', error=str(exc)[:200])
    ww = state.get('water_watch') or {}
    cleared = ww.get('cleared') or 0
    if cleared > (memory.get('watch_cleared') or 0):
        recent = ww.get('recent') or []
        controller.loop.event('water_watch_cleared', count=cleared - (memory.get('watch_cleared') or 0), recent=recent)
        messages.append('Water: %d tiles marked for digging beneath or beside surface water were taken back, so no brook '
                        'or river can drain into the fort.' % (cleared - (memory.get('watch_cleared') or 0)))
    memory['watch_cleared'] = cleared
    records = (skills.get('rooms') or {}).get('rooms') or {}
    flooded = sorted(n for n, r in records.items() if (r or {}).get('status') == 'flooded')
    new = [n for n in flooded if n not in (memory.get('flooded') or [])]
    if len(new) >= FLOOD_ROOMS or (new and not memory.get('flooded')):
        controller.loop.event('fort_flooded', rooms=new)
        messages.append('Flood: water stands in %s. Nothing more is dug there; a well is put over the standing water so the '
                        'dwarves can drink from it, since they will not drink from water that deep.' % ', '.join(new))
        well = skills.get('well') or {}
        if well.get('status') != 'working' and well.get('approach') not in ('over_water', 'lake'):
            well.pop('plan', None)          # Survey again: the flood is a cistern now.
            well.pop('checked_at', None)
            well['status'] = 'unplanned'
    memory['flooded'] = flooded
    if flooded:
        messages += seal(controller, skills, memory)
    return messages


SEAL_SOURCE = None


def seal(controller, skills, memory):
    """0.100.101 (Brassvessels: its corridors of level -1 broke into two murky pools): while rooms stand flooded,
    every opening of the fort onto brook, river or pool ground gets a wall planned on it, so no more water comes in
    and what is inside can dry. Run at most once a game day."""
    global SEAL_SOURCE
    import json
    from fortress_ai import ROOT
    from fortress_autonomy import lua_string
    start = ((skills.get('core') or {}).get('plan') or {}).get('start')
    snapshot = getattr(controller, 'snapshot', None) or {}
    site = memory.get('site_for_seal')
    if not start:
        return []
    try:
        SEAL_SOURCE = SEAL_SOURCE or (ROOT / 'lua' / 'seal_breaches.lua').read_text(encoding='utf-8')
        payload = {'site': skills.get('_site') or site, 'x': start['x'], 'y': start['y'], 'z': start['z'], 'act': True}
        if payload['site'] is None:
            return []
        out = controller.steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SEAL_SOURCE)
        result = json.JSONDecoder().raw_decode(out.split('SEAL_RESULT:', 1)[1].lstrip())[0]
    except Exception as exc:
        controller.loop.event('seal_failed', error=str(exc)[:200])
        return []
    if result.get('planned'):
        controller.loop.event('breaches_sealed', planned=result['planned'], failed=result.get('failed'), tiles=result.get('tiles'))
        return ['Flood: %d openings onto natural water are walled up%s; the water inside can dry now.' % (
            result['planned'], ' (%d could not be walled yet)' % result['failed'] if result.get('failed') else '')]
    return []


def drink_guard(controller, skills, memory, state, thirsty):
    """0.100.100 (Latesmith, year 253: nineteen dead of thirst; its brook froze, it had no aquifer, and it never had a
    still). While thirsty: the still is asked for at once and told if missing; migrants wait at the gate until drink
    is back (the owner's population cap returns then)."""
    messages = []
    supply = (skills.get('supply') or {}).get('last') or {}
    heads = max(state.get('dwellers') or 0, state.get('citizens') or 0, 1)
    if thirsty and not supply.get('still', True):
        core = skills.get('core') or {}
        core.pop('checked_at', None)            # The core rule runs at once and places the still.
        if memory.get('told_still') != 'missing':
            controller.loop.event('thirst_no_still', drink=state.get('drink'), dwellers=heads)
            messages.append('Survival: no still stands and drink is short; one is placed now. With no well, brewing is '
                            'the drink that needs no water.')
        memory['told_still'] = 'missing'
    elif supply.get('still'):
        memory['told_still'] = 'built'
    dry = thirsty and (state.get('drink') or 0) < heads
    if dry and not memory.get('migrant_hold'):
        memory['migrant_hold'] = heads
        controller.loop.event('migrant_hold', dwellers=heads, drink=state.get('drink'))
        messages.append('Survival: with %s drinks for %d mouths and no water, migrants are held at the gate until drink is '
                        'back.' % (state.get('drink'), heads))
    elif memory.get('migrant_hold') and (state.get('working_wells') or (state.get('drink') or 0) >= 2 * heads):
        memory.pop('migrant_hold')
        controller.loop.event('migrant_hold_lifted', dwellers=heads, drink=state.get('drink'))
        messages.append('Survival: drink is back; migrants are welcome again.')
    return messages
