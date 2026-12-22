"""A layout of several floors dug on the real map, step by step (0.100.382; owner 2026-12-22 10:09: "so that things can be dug in
the right order without dwarves dying or the fort getting flooded").

It is SWITCHED OFF until the owner has said yes to a place: `skills.worksdig.site` holds the place (from
fortress_works3d.sites) and `approved` his word; without both nothing is marked.

`plan` turns the work and its place into steps on the map: the passage three wide, the work's own steps in their order, and
right after the gold stair the drain's way down to the cavern. A step is marked only when every tile of the one before is
done. On top of the numbers it keeps four rules of its own, checked against the map each time:
  - the wet stone is cut only when the drain's foot really meets a cavern's open ground; until then the drain goes on down;
  - before the wall that shuts the crew's way, everybody must be out of the water system;
  - water in it before the wet stone is cut, or ever in the well room or the passages, stops the work and tells the owner;
  - a step that does not move for a season's third is told, not left standing.
"""
import json

from fortress_ai import ROOT
from fortress_rules import DAY, due, game_now, idle

SOURCE = (ROOT / 'lua' / 'aquifer_seal.lua').read_text(encoding='utf-8') + '\n' + (ROOT / 'lua' / 'worksdig.lua').read_text(encoding='utf-8')
PACE = DAY // 4
SLOW = 28 * DAY
DEEPER = 14          # how many levels further down the drain may look for the cavern's open ground


def stairs(column):
    """{z: down, updown or up} for a column of stair levels."""
    top, foot = max(column), min(column)
    return {z: 'down' if z == top else 'up' if z == foot else 'updown' for z in column}


_PLANS = {}


def plan(site):
    """The plan of a place, worked out once; a fresh copy each time."""
    key = json.dumps(site, sort_keys=True)
    if key not in _PLANS:
        _PLANS.clear()
        _PLANS[key] = laid_out(site)
    return dict(_PLANS[key])


def laid_out(site):
    """[{n, name, tiles: [[x, y, z, want]], seep, shut}], own, dry, drain: everything in the map's own places."""
    import fortress_works3d as w3
    comb, level = site['comb'], site['level']
    shaft = comb - level - 2                       # levels between the wet stone and the corner
    entry = w3.aquifer_work(shaft)
    w = w3.Work(entry)
    turn = w3.turned(entry, len(entry['floors']) - 3)[site['turn'] - 1]
    place = {}
    for t, (x, y, f) in zip(sorted(w.tiles), turn['tiles']):
        place[t] = (site['ox'] + x, site['oy'] + y, comb - t[0])
    columns = {}
    for t, c in w.tiles.items():
        if c in 'XG':
            x, y, z = place[t]
            columns.setdefault((x, y), set()).add(z)
    route = site['drain']['route']
    gold = next(t for t, c in w.tiles.items() if c == 'G')
    gx, gy, gz = place[gold]
    turn_z, sx, sy, foot = route['turn']['z'], route['shaft']['x'], route['shaft']['y'], route['bottom']['z']
    columns[(gx, gy)] = set(range(turn_z, gz + 1))
    columns[(sx, sy)] = set(range(foot, turn_z + 1))
    kind = {(x, y, z): k for (x, y), zs in columns.items() for z, k in stairs(zs).items()}
    kind[(sx, sy, foot)] = 'updown'                # it may have to go on down until it meets the cavern
    out = []
    hx, hy = site['hall']
    dx, dy = site['door']
    steps_away = max(abs(dx - hx), abs(dy - hy))
    vx, vy = (dx > hx) - (dx < hx), (dy > hy) - (dy < hy)
    passage = [[hx + vx * k + vy * s, hy + vy * k + vx * s, level, 'dig'] for k in range(1, steps_away + 1) for s in (-1, 0, 1)]
    if passage:
        out.append({'name': 'the passage', 'tiles': passage})
    build = {'+': 'Door', 'W': 'Well', 'g': 'GrateWall', 'B': 'Wall'}
    for step in w3.steps(entry):
        tiles, later = [], []
        name = step['tiles'][0]['kind']
        for t in step['tiles']:
            key = (-t['dz'], t['x'], t['y'])
            c, (x, y, z) = w.tiles[key], place[key]
            if t['do'] == 'build':
                later.append([x, y, z, build[c]])
            elif t['do'] == 'channel':
                (later if c == 'W' else tiles).append([x, y, z, 'channel'])
            else:
                tiles.append([x, y, z, kind[(x, y, z)] if c in 'XG' else 'dig'])
                if c == '+':
                    later.append([x, y, z, 'Door'])
        first = {'name': name, 'tiles': tiles}
        if tiles:
            out.append(first)
        for want in ('channel', 'Door', 'GrateWall', 'Well', 'Wall'):
            part = [t for t in later if t[3] == want]
            if part:
                out.append({'name': name, 'tiles': part, 'shut': want == 'Wall'})
        if any(w.tiles[(-t['dz'], t['x'], t['y'])] == 'G' for t in step['tiles']):
            down = [[gx, gy, z, kind[(gx, gy, z)]] for z in range(gz - 1, turn_z - 1, -1)]
            across, x, y = [], gx, gy
            while (x, y) != (sx, sy):
                x, y = (x + (sx > x) - (sx < x), y) if x != sx else (x, y + (sy > y) - (sy < y))
                if (x, y) != (sx, sy):
                    across.append([x, y, turn_z, 'dig'])
            last = [[sx, sy, z, kind[(sx, sy, z)]] for z in range(turn_z, foot - 1, -1)]
            out += [{'name': 'the drain down', 'tiles': [t]} for t in down]
            if across:
                out.append({'name': 'the drain across', 'tiles': across})
            out += [{'name': 'the drain down', 'tiles': [t], 'foot': t is last[-1]} for t in last]
    for n, s in enumerate(out, 1):
        s['n'] = n
        # What lies in the wet stone, or right under it (its ceiling drips), is only cut with the drain open.
        s['seep'] = any(t[2] >= comb - 1 for t in s['tiles'])
    well = {place[t] for t, c in w.tiles.items() if place[t][2] == level and c in '.+WE'}
    dry = sorted(well) + [tuple(t[:3]) for t in passage]
    own = sorted({tuple(t[:3]) for s in out for t in s['tiles']} - set(dry)
                 - {tuple(t[:3]) for s in out for t in s['tiles'] if t[3] in ('Wall', 'Door')})
    return {'steps': out, 'own': own, 'dry': dry, 'drain': [[sx, sy, foot]], 'foot': [sx, sy, foot]}


def look(steward, snapshot, step, work, memory, act, seeping):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'act': act, 'step': {'tiles': step['tiles']}, 'own': work['own'],
               'dry': work['dry'], 'drain': work['drain'] + (memory.get('deeper') or []), 'seeping': seeping}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'WORKSDIG_RESULT:' not in output:
        raise RuntimeError('No works receipt: %s' % output.strip()[:160])
    return json.JSONDecoder().raw_decode(output.split('WORKSDIG_RESULT:', 1)[1].lstrip())[0]


def halt(controller, memory, why, got):
    memory['halted'] = why
    controller.loop.event('works_halted', why=why, step=memory.get('step'), seen=got)
    controller.loop.save()
    return 'The well works are stopped: %s.' % why


def step(controller, snapshot):
    memory = controller.a.setdefault('skills', {}).setdefault('worksdig', {})
    site = memory.get('site')
    if not (site and memory.get('approved')) or memory.get('halted') or memory.get('done') or idle(controller):
        return None
    now = game_now(snapshot)
    if not due(memory, now, PACE):
        return None
    work = plan(site)
    i = memory.setdefault('step', 0)
    deeper = memory.setdefault('deeper', [])
    here = work['steps'][i]
    seeping = any(s['seep'] for s in work['steps'][:i + 1])
    work['own'] = work['own'] + [tuple(t[:3]) for t in deeper]
    try:
        got = look(controller.steward, snapshot, here, work, memory, False, seeping)
        if got['wet_dry']:
            return halt(controller, memory, 'water stands in the well room or the passage', got)
        if got['wet'] and not seeping:
            return halt(controller, memory, 'water came into the works before the wet stone was cut', got)
        if here.get('seep') and not got['open']:
            # The drain's foot has not met the cavern: one level further down, before any wet stone is cut.
            x, y, z = (deeper[-1][:3] if deeper else work['foot'])
            if deeper:
                foot = look(controller.steward, snapshot, {'tiles': [deeper[-1]]}, work, memory, True, seeping)
                if foot['left']:
                    return None
            if len(deeper) >= DEEPER:
                return halt(controller, memory, 'no cavern met %d levels below the drain' % DEEPER, got)
            deeper.append([x, y, z - 1, 'updown'])
            look(controller.steward, snapshot, {'tiles': [deeper[-1]]}, work, memory, True, seeping)
            controller.loop.save()
            return None
        if here.get('shut') and got['left'] and got['inside']:
            memory['waiting_for'] = got['inside']
            return None                                     # the wall waits until the last of them is out
        if got['left']:
            got = look(controller.steward, snapshot, here, work, memory, True, seeping)
    except Exception as exc:
        controller.loop.event('worksdig_failed', error=str(exc)[:300])
        return None
    memory['last'] = dict({k: got.get(k) for k in ('done', 'left', 'wet', 'inside', 'open')}, name=here['name'], of=len(work['steps']))
    if got['left']:
        since = memory.setdefault('since', now)
        if now - since > SLOW and not memory.get('told'):
            memory['told'] = True
            controller.loop.event('works_slow', step=here['n'], name=here['name'], waiting=got.get('waiting'))
        controller.loop.save()
        return None
    memory.pop('since', None)
    memory.pop('told', None)
    memory['step'] = i + 1
    controller.loop.event('works_step_done', step=here['n'], of=len(work['steps']), name=here['name'])
    said = None
    if memory['step'] >= len(work['steps']):
        memory['done'] = True
        controller.loop.event('works_done', place=site.get('well'), wet_tiles=got.get('wet'))
        said = 'The new well is finished: water seeps from the wet stone through the cistern and away to the cavern.'
    else:
        memory.pop('checked_at', None)      # the next step is marked at once
    controller.loop.save()
    return said
