"""The well house (0.100.87; owner 2026-12-13: "ollama seems stuck on making a well, teach how to make one
so that it is successful, use the plan we were working on, but make sure the staircase is on the opposite
side from the entrance, this has to created starting from the well room being at least one level above
the aquifer, and make sure to build a tunnel/hallways with stairs if needed that lead to the inside of the
fort (it should not be starting from outside)").

The plan of 2026-12-10 22:31 (the west well house, claude/layout-plan.md), laid out from any fort's own
core and aquifer:
- The way in starts inside: from the main level's far office corridor (corridor D, behind the officers'
  offices) a passage to a stair down to the well level, then a hallway to the well room's door.
- The well room: three by three, on the level just above the aquifer's top (never in it).
- The dig stair: outside the room, on the side opposite the door.
- Below the room, three floors (the aquifer's levels and the one beneath), each dug a line at a time:
  the line furthest from the stair, then the middle, then the nearest. The first floor is dug from the
  stair; the next two are channelled from the floor above, the stair going down a floor before each.
- Then the well shaft under the far line's middle, the well, and once it works the room is smoothed,
  then engraved.
wellhouse.lua carries out one phase at a time and says when the game shows it done.
"""
import json
import re

from fortress_ai import ROOT
from fortress_rules import due, game_now, idle

SOURCE = (ROOT / 'lua' / 'wellhouse.lua').read_text(encoding='utf-8')
PACE = 400
PLAN_VERSION = 3
# 0.100.91 (owner 2026-12-13 11:51): "make note of the currently dug layout of the bottom layer of the well, it
# is the way it is so that we maximise the amount of water seeping into the room from wet wall tiles, make
# this what the harness tries to create when making a well, also make sure to add a well object to the
# open space above in the well room, and fill in the rest of the holes in the floor with flooring".
# The template (well_template.json): on the aquifer's top level a comb of tunnels round the well, a wet
# wall beside every open tile; on the level beneath, a sump under the well's line. The room stands one
# level above the aquifer; the well over the open shaft; any other hole in the room's floor is floored.
PHASES = ['access', 'room', 'comb', 'sump_stair', 'sump', 'shaft', 'well', 'floor', 'smooth', 'engrave', 'done']
TEMPLATE = json.loads((ROOT / 'well_template.json').read_text(encoding='utf-8'))
LINE = ('far', 'middle', 'near')


def words(phase, plan):
    from fortress_rules import level_name
    lv = lambda z: level_name(z, plan.get('surface'))
    return {'access': 'the way in from the fort', 'room': 'the well room and its stair',
            'comb': 'the comb of tunnels on %s, the aquifer' % lv(plan['W'] - 1),
            'sump_stair': 'the stair down to %s' % lv(plan['W'] - 2),
            'sump': 'the sump under the well on %s' % lv(plan['W'] - 2), 'shaft': 'the well shaft',
            'well': 'the well', 'floor': 'flooring the rest of the room', 'smooth': 'smoothing the well room',
            'engrave': 'engraving the well room', 'done': 'nothing'}[phase]


def aquifer_top(quarry_plan, rooms=None):
    """The highest aquifer level the diggers have met: on the quarry's shaft, or (0.100.388) on a mine level below it."""
    sealed = quarry_plan.get('sealed') or []
    found = [int(n) for n in re.findall(r'aquifer at level (\d+)', ' '.join(quarry_plan.get('log') or []))]
    levels = list(sealed) + found
    if not levels and rooms:
        from fortress_rooms import MINES, mine_z
        base = mine_z(quarry_plan)
        met = [base - n for n, name in enumerate(MINES, 1) if base and ((rooms.get('rooms') or {}).get(name) or {}).get('aquifer_level')]
        levels = met
    return max(levels) if levels else None


# Places for the well house round the core (0.100.108): (row R, column c0), nearest first. Reached by the core's own stair
# carried down to the well level and a hallway on that level, which nothing else uses.
SPOTS = [(-12, 4), (12, 4), (-12, -16), (12, -16), (-18, 6), (18, 6), (-18, -18), (18, -18), (-26, 4), (26, 4),
         (-26, -16), (26, -16)]


def plan_for(skills, side=1, spot=None):
    """The well house in map coordinates, or None (no core plan yet, or no aquifer found). side=-1: the mirror
    image across the core's axis (0.100.102), tried when the first place lies under or beside surface water.
    spot=(R, c0): the house at that place, its way in down the core's own stair and along a hallway on the well's
    level (0.100.108; the owner 2026-12-14: "future wells must be dug with larger rooms underneath that fill with
    water": the house's comb is that room, and it is no longer tied to one place)."""
    core = (skills.get('core') or {}).get('plan') or {}
    quarry = (skills.get('quarry') or {}).get('plan') or {}
    if not core.get('start') or not core.get('dir'):
        return None
    top = aquifer_top(quarry, skills.get('rooms'))
    if top is None:
        return None
    s, (fx, fy) = core['start'], core['dir']
    sx, sy = fy * side, fx * side
    main = core.get('z') or s['z'] - 1
    W = top + 1  # One level above the aquifer (the owner's first rule for the well, 2026-12-13).
    if W > main:
        return None

    def at(row, col, z, **more):
        return dict({'x': s['x'] + fx * row + sx * col, 'y': s['y'] + fy * row + sy * col, 'z': z}, **more)

    def tiles(r1, r2, c1, c2, z):
        return [at(r, c, z) for r in range(min(r1, r2), max(r1, r2) + 1) for c in range(min(c1, c2), max(c1, c2) + 1)]

    # The main level's way to corridor D (as the officers' offices lay it out), then on to the house.
    if spot is not None:
        R, c0 = spot
        way = []
        if main > W:  # The core's stair, carried down (its foot on the main level is an up stair: a down stair is cut into it).
            way += [at(0, 0, main, dig='DownStair')] + [at(0, 0, z, dig='UpDownStair') for z in range(main - 1, W, -1)] + \
                [at(0, 0, W, dig='UpStair')]
        way += tiles(1 if R > 0 else -1, R, 0, 0, W) if R else []
        way += tiles(R, R, 1 if c0 >= 0 else -1, c0, W)
        hall = tiles(R, R, c0 + 1, c0 + 4, W)
        door = at(R, c0 + 5, W)
        room = tiles(R - 1, R + 1, c0 + 6, c0 + 8, W)
        stair = at(R, c0 + 9, W)
        return _house(skills, s, at, tiles, W, main, top, R, c0, way, hall, door, room, stair, side, spot)
    if ((skills.get('rooms') or {}).get('wing') or 1) == 2:  # The wing by the owner's rules (0.100.90).
        R, c0 = -26, 15
        way = tiles(-3, -1, -29, 29, main) + tiles(-16, -4, 11, 13, main) + tiles(-11, -9, -29, 29, main) + \
            tiles(-19, -17, -13, 19, main) + tiles(-24, -20, 11, 13, main) + tiles(-27, -25, -13, 13, main) + \
            tiles(-26, -26, 14, 14, main)
    else:
        R, c0 = -16, 11
        way = tiles(-1, -1, -9, 9, main) + tiles(-4, -2, 0, 0, main) + tiles(-5, -5, -9, 9, main) + \
            tiles(-9, -6, 0, 0, main) + tiles(-10, -10, -9, 9, main) + tiles(-15, -11, 0, 0, main) + \
            tiles(-16, -16, -9, 10, main)
    if main > W:
        way += [at(R, c0, main, dig='DownStair')] + \
            [at(R, c0, z, dig='UpDownStair') for z in range(main - 1, W, -1)] + [at(R, c0, W, dig='UpStair')]
    else:
        way.append(at(R, c0, main))
    hall = tiles(R, R, c0 + 1, c0 + 4, W)
    door = at(R, c0 + 5, W)
    room = tiles(R - 1, R + 1, c0 + 6, c0 + 8, W)  # Two clear of the kitchen's corner: no way through diagonally.
    stair = at(R, c0 + 9, W)  # Opposite the door.
    return _house(skills, s, at, tiles, W, main, top, R, c0, way, hall, door, room, stair, side, None)


def _house(skills, s, at, tiles, W, main, top, R, c0, way, hall, door, room, stair, side, spot):
    lines = [[at(r, c, 0) for r in (R - 1, R, R + 1)] for c in (c0 + 6, c0 + 7, c0 + 8)]  # Far (from the stair), middle, near.
    well_rc = (R, c0 + 6)
    comb = [at(well_rc[0] + r, well_rc[1] + c, W - 1) for r, c in TEMPLATE['aquifer']]
    sump = [at(well_rc[0] + r, well_rc[1] + c, W - 2) for r, c in TEMPLATE['sump']]
    stair_xy = {'x': stair['x'], 'y': stair['y']}
    comb.sort(key=lambda t: abs(t['x'] - stair_xy['x']) + abs(t['y'] - stair_xy['y']))  # Nearest the stair first.
    return {'v': PLAN_VERSION, 'W': W, 'main': main, 'surface': s['z'], 'aquifer_top': top, 'comb': comb, 'sump': sump,
            'access': way + hall + [door], 'door': door, 'room': room,
            'stair': {'x': stair['x'], 'y': stair['y']}, 'lines': [[{'x': t['x'], 'y': t['y']} for t in l] for l in lines],
            'well': {'x': lines[0][1]['x'], 'y': lines[0][1]['y']}, 'ring': tiles(R - 2, R + 2, c0 + 5, c0 + 9, W),
            'side': side, 'spot': list(spot) if spot else None}


def run(steward, snapshot, plan, phase, act, started=False):
    from fortress_autonomy import lua_string
    payload = {'save': snapshot['save'], 'site': snapshot['site'], 'phase': phase, 'act': act, 'started': started,
               'plan': plan}
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + SOURCE)
    if 'WELLHOUSE_RESULT:' not in output:
        raise RuntimeError('No well-house receipt')
    return json.JSONDecoder().raw_decode(output.split('WELLHOUSE_RESULT:', 1)[1].lstrip())[0]


def active(skills):
    """True while the well house is being built (the older well rule stands down). Not while it is wet: then the
    older rule's short tunnel to the aquifer goes on (0.100.102)."""
    memory = skills.get('wellhouse') or {}
    return bool(memory.get('plan')) and memory.get('phase') != 'done' and not memory.get('wet')


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('wellhouse', {})
    if memory.get('phase') == 'done' or idle(controller):
        return None
    if (ROOT / 'autonomy-runtime' / 'wellhouse-hold').exists():
        return None  # Held while the owner's dug layout is taken as the template (0.100.91).
    now = game_now(snapshot)
    if not due(memory, now, PACE):
        return None
    if memory.get('plan') and memory['plan'].get('v') != PLAN_VERSION:
        dug = memory['plan'].get('v') == 2 and str(memory.get('phase', '')).startswith(('stair_down', 'deep_', 'shaft', 'well'))
        memory.pop('plan')  # Planned again (what is dug already counts).
        if dug:  # The chamber is dug (Raptorpicks): straight on to the well and the floor over the rest.
            plan = plan_for(skills)
            if plan is not None:
                memory.update(plan=plan, phase='well', started=False)
                controller.loop.event('wellhouse_template', level=plan['W'], phase='well')
                controller.loop.save()
    if memory.get('plan') and memory.get('phase') in ('access', 'room') and not memory.get('site_checked'):
        # 0.100.102: a plan from before the site check (Brassvessels' lay under a murky pool): checked once now.
        wet = footprint_wet(controller.steward, snapshot, memory['plan'])
        memory['site_checked'] = True
        if wet:
            controller.loop.event('wellhouse_site_wet', side=memory['plan'].get('side', 1), tiles=wet)
            memory.pop('plan')
    if not memory.get('plan'):
        plan, why = None, None
        if memory.get('wet') and not due(memory, now, 1200, key='site_tried_at'):
            return None  # No dry place found: looked for again once a game day (0.100.108).
        for side in (1, -1):
            candidate = plan_for(skills, side)
            if candidate is None:
                return None
            wet = footprint_wet(controller.steward, snapshot, candidate)
            if not wet:
                plan = candidate
                break
            why = wet
        for spot in ([] if plan else SPOTS):  # 0.100.108: places round the core, reached down the core's stair.
            for side in (1, -1):
                candidate = plan_for(skills, side, spot)
                if candidate and not footprint_wet(controller.steward, snapshot, candidate, busy=True):
                    plan = candidate
                    break
            if plan:
                break
        if plan is None:
            if not memory.get('wet'):
                memory['wet'] = True
                controller.loop.event('wellhouse_no_dry_site', tiles=why)
                controller.loop.save()
                return ('Well house: both places for it lie under or beside surface water, so it is not built; the '
                        'short tunnel from the core down to the aquifer is dug instead.')
            return None
        memory.pop('wet', None)
        memory['site_checked'] = True
        memory.update(plan=plan, phase=PHASES[0], started=False)
        controller.loop.event('wellhouse_planned', level=plan['W'], aquifer_top=plan['aquifer_top'], main=plan['main'])
        controller.loop.save()
        from fortress_rules import level_name
        return ('Well house: planned from inside the fort, the well room on %s above the aquifer '
                '(its top on %s), with its stair opposite the door.' % (level_name(plan['W'], plan.get('surface')),
                                                                         level_name(plan['aquifer_top'], plan.get('surface'))))
    plan, phase = memory['plan'], memory['phase']
    try:
        result = run(controller.steward, snapshot, plan, phase, not controller.dry_run, bool(memory.get('started')))
    except Exception as exc:
        controller.loop.event('wellhouse_failed', phase=phase, error=str(exc)[:300])
        return None
    memory['water'] = result.get('water')
    memory['waiting'] = result.get('waiting') or []
    if phase == 'engrave' and not memory.get('started'):
        memory['started'] = True
    if not result.get('done'):
        controller.loop.save()
        return None
    nxt = PHASES[PHASES.index(phase) + 1]
    memory['phase'], memory['started'] = nxt, False
    controller.loop.event('wellhouse_phase', done=phase, next=nxt, water=result.get('water'))
    controller.loop.save()
    if nxt == 'done':
        return 'Well house: finished, its well room engraved.'
    return 'Well house: %s done; next, %s.' % (words(phase, plan), words(nxt, plan))


WET_CHECK = """
local WATER={[df.tiletype_material.BROOK]=true,[df.tiletype_material.RIVER]=true,
 [df.tiletype_material.POOL]=true,[df.tiletype_material.FROZEN_LIQUID]=true}
local function natural(x,y,z)
 local t=dfhack.maps.getTileType(x,y,z) if not t then return false end
 local a=df.tiletype.attrs[t]
 local f=dfhack.maps.getTileFlags(x,y,z)
 if not f or f.hidden then return false end  -- Only what the dwarves have seen (fair play).
 if WATER[a.material] then return true end
 return f.flow_size>=1 and (f.liquid_type==false or f.liquid_type==0) and a.shape~=df.tiletype_shape.WALL
end
local bad=0
local OPENS={[df.tiletype_shape.FLOOR]=true,[df.tiletype_shape.EMPTY]=true,[df.tiletype_shape.RAMP]=true,[df.tiletype_shape.RAMP_TOP]=true,
 [df.tiletype_shape.STAIR_UP]=true,[df.tiletype_shape.STAIR_DOWN]=true,[df.tiletype_shape.STAIR_UPDOWN]=true}
for i,t in ipairs(p.tiles) do
 local hit=false
 -- Ground already dug by something else (a quarry, a mine, a tunnel) is not the house's to take (0.100.108).
 if p.busy and not t.own then
  local tt=dfhack.maps.getTileType(t.x,t.y,t.z)
  local f=dfhack.maps.getTileFlags(t.x,t.y,t.z)
  if tt and f and not f.hidden and OPENS[df.tiletype.attrs[tt].shape] then hit=true end
 end
 for dx=-2,2 do for dy=-2,2 do
  if natural(t.x+dx,t.y+dy,t.z+1) or natural(t.x+dx,t.y+dy,t.z+2) then hit=true end
  if math.abs(dx)<=1 and math.abs(dy)<=1 and natural(t.x+dx,t.y+dy,t.z) then hit=true end
 end end
 if hit then bad=bad+1 end
end
print('WET_RESULT:'..bad)
"""


def footprint_tiles(plan):
    """Every tile the well house digs: the way in, its stair column, the room and ring, the comb and the sump."""
    out = [dict(t) for t in plan.get('access') or []] + [dict(t) for t in plan.get('room') or []]
    out += [dict(t) for t in plan.get('ring') or []] + [dict(t) for t in plan.get('comb') or []] + [dict(t) for t in plan.get('sump') or []]
    st = plan.get('stair') or {}
    out += [{'x': st['x'], 'y': st['y'], 'z': z} for z in range(plan['W'] - 2, plan['W'] + 1)] if st else []
    seen, tiles = set(), []
    for t in out:
        k = (t['x'], t['y'], t['z'])
        if k not in seen:
            seen.add(k)
            tiles.append({'x': k[0], 'y': k[1], 'z': k[2]})
    return tiles


def tiles_wet(steward, tiles, busy=False):
    """How many of `tiles` ({x, y, z}) lie beneath or beside natural surface water or standing water (0.100.112; the
    same check the well house uses, for any layout). 0 too when the check cannot run."""
    from fortress_autonomy import lua_string
    seen, clean = set(), []
    for t in tiles:
        k = (t['x'], t['y'], t['z'])
        if k not in seen:
            seen.add(k)
            clean.append({'x': k[0], 'y': k[1], 'z': k[2], **({'own': True} if t.get('own') else {})})
    try:
        out = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps({'tiles': clean, 'busy': busy})) + ');\n' + WET_CHECK)
        return int(out.split('WET_RESULT:', 1)[1].split()[0])
    except Exception:
        return 0


def footprint_wet(steward, snapshot, plan, busy=False):
    """How many of the well house's tiles lie beneath (two levels up, two tiles round) or beside natural surface
    water: brook, river or pool ground, or standing water. 0 when dry; 0 too when the check cannot run."""
    from fortress_autonomy import lua_string
    tiles = footprint_tiles(plan)
    if busy:  # The core's own stair column is the house's way in, dug already: not counted as taken.
        core_xy = {(t['x'], t['y']) for t in plan.get('access') or [] if t.get('dig')}
        for t in tiles:
            t['own'] = (t['x'], t['y']) in core_xy
    payload = {'tiles': tiles, 'busy': busy}
    try:
        out = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + WET_CHECK)
        return int(out.split('WET_RESULT:', 1)[1].split()[0])
    except Exception:
        return 0
