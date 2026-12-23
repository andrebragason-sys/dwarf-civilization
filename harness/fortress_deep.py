"""Deeper past the cavern (owner, 2026-12-07 20:16): "when the dwarves hit a cave,
they must dig down around it to continue downwards, and ideally make one
entrance to the ground floor of the cave so that those who have moved to the
fort to eradicate monsters can access it."

The mine (mine1..mine30) stops for good at the first level that meets a
cavern, and a locked hatch seals its stair one level above (mine_seal). From
then on a second shaft goes down beside the cavern instead of through it:

  - an attempt starts from an origin (first the last sound mine level, at the
    mine stair), digs a tunnel along its level to a column some way off, and
    from that column a stair goes down a level at a time (`deep<L><k>`), each
    with a small cross of tunnels to see the rock (and the veins) around it;
  - every level is checked like a mine level: open ground nobody dug, water,
    magma or hot rock beside it stops that attempt (status 'breached');
  - the next attempt starts from the deepest sound level of the one before,
    and tries the next column in turn, further from the cavern's edge.

The entrance: the existing seal over the old mine stair is that one way into
the cavern. It stays locked, and is opened only while monster slayers live in
the fort (residents who came to slay monsters, or anyone holding the monster
slayer occupation) and no threat is in sight.
"""
# Columns beyond the old mine's cross gallery (it reached 30 tiles along y and 8 along x).
OFFSETS = [(0, 40), (0, -40), (24, 0), (-24, 0), (0, 56), (0, -56), (40, 0), (-40, 0)]
# 0.100.231: twenty-six attempts, not eight. Brassvessels spent its eight by year 273 (the last, H, began inside the
# cavern's open levels and met open ground on every level), and the fort dug no deeper for a year though shaft D stood
# sound twenty levels below the cavern.
LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
DEPTH = 30  # Levels a shaft may go down.
REACH = 4   # The cross of tunnels around each level's stair.


def is_shaft(name):
    return name.startswith('deep') and name[4:5] in LETTERS and name[5:].isdigit()


def wet_way(records):
    """0.100.438: the tunnel to a new shaft that met the aquifer and was dropped, or None. Hallcages' first cavern has wet rock all over
    its roof: three tunnels ended in it, each counted as done, and the shafts beyond them were marked, found out of reach, cleared
    and marked again for a season. No shaft is sunk beyond such a tunnel, and no further one tried on that level."""
    return next((n for n, r in records.items() if is_shaft(n) and n.endswith('0') and len(n) == 6 and ((r or {}).get('gallery_dropped') or 0) >= 3), None)


def attempts(skills):
    return ((skills.get('rooms') or {}).get('deep') or {}).get('attempts') or []


def start(skills, records, quarry_plan, met):
    """The first attempt: from the last sound mine level, at the mine stair."""
    s = __import__('fortress_rooms').deep_start(skills) or quarry_plan['start']   # 0.100.162: the stair in use.
    z = (quarry_plan.get('mine_z') or quarry_plan['quarry_z']) - (met - 1)
    x = s['x'] if quarry_plan.get('mine_z') else s['x'] + 52  # 0.100.90: the mine is on the quarter's stair.
    return {'letter': 'A', 'origin': {'x': x, 'y': s['y'], 'z': z}, 'offset': 0}


def column(attempt):
    dx, dy = OFFSETS[attempt['offset'] % len(OFFSETS)]
    o = attempt['origin']
    return {'x': o['x'] + dx, 'y': o['y'] + dy}


def rooms_of(attempt):
    """The tunnel and the shaft's levels for one attempt, in digging order."""
    o, c, letter = attempt['origin'], column(attempt), attempt['letter']
    z = o['z']
    tunnel = []
    step = 1 if c['y'] >= o['y'] else -1
    for y in range(o['y'], c['y'] + step, step):
        tunnel.append({'x': o['x'], 'y': y, 'z': z})
    step = 1 if c['x'] >= o['x'] else -1
    for x in range(o['x'], c['x'] + step, step):
        tunnel.append({'x': x, 'y': c['y'], 'z': z})
    seen, path = set(), []
    for t in tunnel:
        k = (t['x'], t['y'])
        if k not in seen and k != (o['x'], o['y']):  # The origin is the old stair: never re-dug.
            seen.add(k)
            path.append(t)
    rooms = {'deep%s0' % letter: {'name': 'deep%s0' % letter, 'tiles': path, 'mine': True, 'finish': False,
                                  'label': 'a tunnel to a new shaft beside the cavern'}}
    for k in range(1, DEPTH + 1):
        zz = z - k
        stairs = [{'x': c['x'], 'y': c['y'], 'z': z - j, 'dig': 'DownStair' if j == 0 else 'UpDownStair'} for j in range(k + 1)]
        cross = [{'x': c['x'] + d, 'y': c['y'], 'z': zz} for d in range(-REACH, REACH + 1) if d] + \
                [{'x': c['x'], 'y': c['y'] + d, 'z': zz} for d in range(-REACH, REACH + 1) if d]
        rooms['deep%s%d' % (letter, k)] = {'name': 'deep%s%d' % (letter, k), 'tiles': stairs + cross, 'mine': True,
                                           'finish': False,
                                           'label': 'the shaft beside the cavern, %d levels down' % (
                                               attempt.get('depth_before', 0) + k)}
    return rooms


def refresh(skills, records, quarry_plan, met):
    """0.100.162: the shafts follow the mine. Brassvessels' first attempts were begun when the old stair's lake level
    (z131) counted as the breach, from the quarry's first stair (95,86); after the mine went down a new stair (119,35) to
    the real cavern (z123), shafts B1 and B3 still dug at z132-129 beside the old lake. When the breach's level or the
    stair in use changes, the attempts and their records are dropped and begin again from the new last sound level.
    Returns the names dropped (their marks are taken back by the caller), or []."""
    memory = skills.setdefault('rooms', {}).setdefault('deep', {})
    if not met or not quarry_plan.get('start'):
        return []
    s = __import__('fortress_rooms').deep_start(skills) or quarry_plan['start']
    basis = [met, s['x'], s['y']]
    if memory.get('basis') == basis:
        return []
    old = memory.get('basis')
    if old and old[1:] == basis[1:] and deepest_point(skills, records):
        # 0.100.232: the same stair, only the breach's level judged again (Brassvessels: 16, then 8 after 0.100.172):
        # shafts already dug sound below it are kept; dropping them would forget shaft D's twenty levels.
        memory['basis'] = basis
        return []
    dropped = []
    if memory.get('attempts') or any(n.startswith('deep') and n != 'deep_hall' for n in records):
        for n in [n for n in records if n.startswith('deep') and n != 'deep_hall' and n[4:5] in LETTERS]:
            records.pop(n, None)
            dropped.append(n)
        memory['attempts'] = []
    memory['basis'] = basis
    return dropped


def layout(skills, records, quarry_plan, met):
    """Every attempt's rooms (old ones keep their records), and the search grids; empty before a cavern is met."""
    if not met or not quarry_plan.get('start'):
        return {}
    out = {}
    for attempt in attempts(skills) or [start(skills, records, quarry_plan, met)]:
        out.update(rooms_of(attempt))
    out.update(grids(skills, records))
    return out


# The search grid (0.100.240; the owner, 2026-12-19 08:27: "once you are past the first cavern the dwarves should dig in
# a grid like manner searching for valuables, tunnel grid should be 2 tiles between so they can see all valuables").
# Below the first cavern, around each sound shaft level, tunnels run every third tile both ways (a tunnel, two tiles of
# rock, a tunnel): every rock tile there lies beside a tunnel, so every vein and gem in it is seen, and the veins rule
# follows what they show. Two grids at a time, the shallowest first, so the shaft goes on down.
GRID_REACH = 9      # Tiles out from the stair each way: a grid of 19 by 19.
GRID_STEP = 3       # A tunnel, then two tiles of rock.
GRID_AT_ONCE = 2
GRID_BELOW = 2      # Levels below the cavern's lowest floor before the first grid.


def is_grid(name):
    return name.startswith('grid') and name[4:5] in LETTERS and name[5:].isdigit()


def grid_top(skills):
    """The highest level a grid may be dug on: below the first cavern's lowest level as the dwarves have seen it (its
    lake bed too: the ground floor the passage uses is the lowest dry level, 0.100.242)."""
    cav = (skills.get('delve') or {}).get('cavern') or {}
    seen = [int(z) for z in (cav.get('levels') or {})]
    lowest = min(seen + ([cav['floor_z']] if cav.get('floor_z') is not None else [])) if (seen or cav.get('floor_z') is not None) else None
    return None if lowest is None else lowest - GRID_BELOW


def grid_tiles(cx, cy, z, reach=GRID_REACH, step=GRID_STEP, size=None):
    import fortress_rules
    size = size or fortress_rules.MAP_W
    seen, tiles = set(), []
    for off in range(-reach, reach + 1, step):
        for d in range(-reach, reach + 1):
            for x, y in ((cx + d, cy + off), (cx + off, cy + d)):
                if (x, y) == (cx, cy) or (x, y) in seen or not (1 <= x < size - 1 and 1 <= y < size - 1):
                    continue
                seen.add((x, y))
                tiles.append({'x': x, 'y': y, 'z': z})
    return tiles


def grids(skills, records):
    """A search grid for each sound shaft level below the first cavern, shallowest first: {name: room}."""
    top = grid_top(skills)
    if top is None:
        return {}
    found = []
    for att in attempts(skills):
        c = column(att)
        for k in range(1, DEPTH + 1):
            z = att['origin']['z'] - k
            if z > top or (records.get('deep%s%d' % (att['letter'], k)) or {}).get('status') not in ('done', 'furnishing'):
                continue
            name = 'grid%s%d' % (att['letter'], k)
            found.append((-z, name, {'name': name, 'tiles': grid_tiles(c['x'], c['y'], z), 'mine': True, 'finish': False,
                                     'label': 'a search grid of tunnels at %s, two tiles apart, for veins and gems' % __import__('fortress_rules').level_name(z, None)}))
    found.sort(key=lambda t: t[0])
    return {name: room for _, name, room in found}


def current(skills, quarry_plan, met):
    return (attempts(skills) or [start(skills, {}, quarry_plan, met)])[-1]


def deepest_point(skills, records):
    """0.100.231: the deepest dug, sound level of any shaft: {'x','y','z','depth','letter'}, or None. A shaft that met
    something on one level and went on sound below it (Brassvessels' D: hot rock beside D1-D3, sound D4-D20) counts by
    its deepest sound level: the level's floor is reached down its own stair, or it would not be 'done'."""
    best = None
    for att in attempts(skills):
        c = column(att)
        for k in range(DEPTH, 0, -1):
            if (records.get('deep%s%d' % (att['letter'], k)) or {}).get('status') in ('done', 'furnishing'):
                z = att['origin']['z'] - k
                if best is None or z < best['z']:
                    best = {'x': c['x'], 'y': c['y'], 'z': z, 'depth': att.get('depth_before', 0) + k,
                            'letter': att['letter']}
                break
    return best


def _begin(memory, att, origin, before, records=None, skills=None):
    """The next attempt from `origin`, at the next column; from the deepest sound level of any shaft when that is
    deeper (0.100.231: a new shaft never begins above ground already won)."""
    if len(memory['attempts']) >= len(LETTERS):
        return None
    if records is not None and skills is not None:
        best = deepest_point(skills, records)
        if best and best['z'] < origin['z']:
            origin, before = {'x': best['x'], 'y': best['y'], 'z': best['z']}, best['depth']
    new = {'letter': LETTERS[len(memory['attempts'])], 'origin': origin, 'offset': att['offset'] + 1,
           'depth_before': before}
    memory['attempts'].append(new)
    return new


def advance(skills, records, quarry_plan, met):
    """After a breach in the current attempt, begin the next one from the deepest
    sound level, at the next column; and after a shaft dug all its DEPTH levels
    sound, the next one goes on down from its foot (0.100.231). Returns the new attempt or None."""
    memory = skills.setdefault('rooms', {}).setdefault('deep', {})
    if not memory.get('attempts'):
        memory['attempts'] = [start(skills, records, quarry_plan, met)]
    att = memory['attempts'][-1]
    letter = att['letter']
    names = ['deep%s%d' % (letter, k) for k in range(0, DEPTH + 1)]
    # Water stops a level as open ground does (0.99.0: E6 met water and the shaft never moved again).
    breached = [n for n in names if (records.get(n) or {}).get('status') in ('breached', 'flooded')]
    if not breached:
        if (records.get(names[-1]) or {}).get('status') in ('done', 'furnishing'):
            c = column(att)   # The whole shaft is sound: the next goes on from its foot.
            return _begin(memory, att, {'x': c['x'], 'y': c['y'], 'z': att['origin']['z'] - DEPTH},
                          att.get('depth_before', 0) + DEPTH, records, skills)
        return None
    level = int(breached[0][len('deep' + letter):])
    if level <= 1:
        # The tunnel or the first level met it: try the next column from the same origin.
        origin, before = att['origin'], att.get('depth_before', 0)
    else:
        c = column(att)
        origin = {'x': c['x'], 'y': c['y'], 'z': att['origin']['z'] - (level - 1)}
        before = att.get('depth_before', 0) + level - 1
    return _begin(memory, att, origin, before, records, skills)


def restart(skills, records, quarry_plan, met):
    """0.100.231 (the owner, 2026-12-18: "fix it so progress towards the bottom is always being made on a yearly
    basis"): a year without a new deepest level begins a new attempt from the deepest sound level, whatever holds the
    current one back (a breach not seen, a level nobody can reach, a shaft stalled). Returns the new attempt or None."""
    memory = skills.setdefault('rooms', {}).setdefault('deep', {})
    if not memory.get('attempts'):
        return None
    att = memory['attempts'][-1]
    return _begin(memory, att, dict(att['origin']), att.get('depth_before', 0), records, skills)


def slayers_present(skills):
    inst = skills.get('institutions') or {}
    residents = ((inst.get('last') or {}).get('residents') or {}).get('by_reason') or {}
    staff = ((skills.get('staff') or {}).get('last') or {}).get('staffed') or {}
    return residents.get('make_a_living_as_a_warrior', 0) + residents.get('eradicate_beasts', 0) > 0 or any(
        k.endswith(':MONSTER_SLAYER') and v for k, v in staff.items())


# 0.100.285: the caverns are no longer sealed (owner, 2026-12-20 10:43: "Maybe just stop sealing caverns?, we should be
# fighting the monsters that come up from below, not hiding from them"). The squads meet what comes up; only a beast of
# dust or gas keeps the cavern doors locked while it is in sight (defence.lua).
CAVERN_SHUT = False


def entrance_open(skills):
    """The seal over the old mine stair is the one way into the cavern: open while
    monster slayers live here and nothing hostile is in sight."""
    # 0.100.259: kept shut. Four forgotten beasts came up from Brassvessels' cavern in years 275-276 and seventeen dwarves
    # died; the seals stay locked whoever lives here.
    if CAVERN_SHUT:
        return False
    from fortress_seasoncouncil import choice  # The season's council may keep it shut (0.75.0).
    shut_out = ((skills.get('defence') or {}).get('last') or {}).get('shut_out') or []
    return (slayers_present(skills) and (skills.get('defence') or {}).get('status') != 'under_threat'
            and not shut_out  # A beast waiting beyond the seal keeps it shut (0.78.0).
            and not ((skills.get('defence') or {}).get('last') or {}).get('beast_about')  # 0.100.198: or one lately announced
            and choice(skills, 'cavern', 'slayers') == 'slayers')
