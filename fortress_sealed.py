"""Down through the deep aquifer (0.100.36; owner, 2026-12-09 21:01: "why has the fort not
dug any deeper, it feels like that should have happened by now").

Past the cavern the deep shafts (fortress_deep) try eight columns, A to H. Under this
fort's first cavern lies an aquifer six levels thick (about half the rock at z117-z114
is wet): shaft E went six levels down and met water, and F, G and H, started from E's
deepest sound level, all flooded in their first tunnel. With eight attempts spent the
fort never dug deeper again, though the delving campaigns kept asking.

Water is no dead end for a dwarf: the quarry shaft went down through the surface
aquifer by sealing it (quarry.lua: each wet level's ring around the stair dug at once
and walled with constructed walls, so the stair stays dry). The same is done here: once
the deep shafts are spent and the last of them flooded, one sealed shaft goes down from
the deepest sound level, from a dug floor tile of that level's cross of tunnels away
from the flooded column, through the aquifer, to the delving campaign's floor (or until
it meets open ground: the next cavern). Fair play as in the quarry: only uncovered
tiles are judged; hidden ground is dug into blind.

0.100.46: the first sealed shaft flooded at z115 (7/7 in its cross, too deep to build or dig
in) while its rows waited for walls. The aquifer is light on every level (the game's own tile
description; DFHack `aquifer list`: no heavy tiles), and in a light aquifer "smoothed, mined,
carved staircase, or channeled aquifer tiles no longer produce water" (DF wiki, Aquifer). So a
flooded shaft is given up and a new one starts from another tile of the cross, as a smoothing
shaft: each wet level's four faces beside the stair are smoothed (quarry.lua plan.smooth).
"""
from fortress_rules import due, game_now, idle

PACE, RACING = 400, 150   # Seconds between passes; sealing is a race against the water.
MOST = 24                 # Levels one sealed shaft may go down (quarry.lua stops at 25).
FAR = 40                  # How far along each arm a start is looked for (0.100.50; 40 since 0.100.55: the
                          # first dozen tiles of the north corridor were all spent or beside a spent start).
RESTARTS = 8              # Shafts started afresh after one floods (0.100.49: 3 were spent on a bug; 0.100.55: 2 more).
MESSAGES = {
    'started': 'Delving: the eight shafts beside the cavern are spent and the last flooded in a deep aquifer; '
               'a sealed shaft goes down through it from {z}, the walls beside its stair smoothed on each wet level '
               'so they stop seeping.',
    'sealing': 'Delving: the sealed shaft met the deep aquifer at level {bottom}; the walls beside its stair are being smoothed.',
    'sealed': 'Delving: a wet level of the deep aquifer is sealed; the sealed shaft goes on down.',
    'waiting_material': 'Delving: the sealed shaft waits for building material for a whole floor of walls '
                        '({material} of {need}) before it digs deeper.',
    'done': 'Delving: the sealed shaft is through the deep aquifer, down to {bottom}.',
    'blocked': 'Delving: the sealed shaft cannot go further ({reason}).',
    'restarted': 'Delving: the sealed shaft {reason}; it is given up, and a new shaft goes down beside it, '
                 'smoothing each wet level\'s walls beside the stair so they stop seeping.',
}


def flooded(memory):
    """A shaft given up to the water may be started again elsewhere."""
    plan = memory.get('plan') or {}
    return memory.get('status') == 'blocked' and str(plan.get('reason', '')).startswith('flooded') and \
        len(memory.get('failed_starts') or []) < RESTARTS


def away(tiles, failed, margin=2):
    """Candidate starts more than `margin` tiles from every shaft given up."""
    return [t for t in tiles if all(max(abs(t['x'] - f['x']), abs(t['y'] - f['y'])) > margin for f in failed)]


def memory_of(skills):
    return skills.setdefault('sealed_shaft', {})


def spent(skills, records):
    """The deep shafts are spent: every attempt made, and the last one stopped by water."""
    from fortress_deep import LETTERS, attempts, DEPTH
    tries = attempts(skills)
    if len(tries) < len(LETTERS):
        return False
    last = tries[-1]['letter']
    return any((records.get('deep%s%d' % (last, k)) or {}).get('status') == 'flooded' for k in range(DEPTH + 1))


def origin(skills, records):
    """(z, candidate start tiles) at the deepest sound deep-shaft level: its cross of
    tunnels, the tiles three and four from the column first (away from the water)."""
    from fortress_deep import attempts, column, DEPTH, REACH
    # Every shaft's deepest sound level, deepest first (0.100.49: once the shafts given up had left
    # water seen under the first cross, its starts were all refused; the other columns' crosses
    # are tried next).
    levels = []
    for att in attempts(skills):
        deepest = None
        for k in range(1, DEPTH + 1):
            if (records.get('deep%s%d' % (att['letter'], k)) or {}).get('status') in ('done', 'furnishing'):
                z = att['origin']['z'] - k
                if deepest is None or z < deepest:
                    deepest = z
        if deepest is not None:
            levels.append((deepest, column(att)))
    if not levels:
        return None, []
    levels.sort(key=lambda zc: zc[0])
    # The cross's own tiles first, then further out along each arm (0.100.50: under every cross tile the
    # flooded level's tunnels were seen, but the arm that leads in from the stair runs on for a dozen
    # tiles over ground nobody has seen; quarry.lua's start check takes only bare floor with nothing open
    # or wet seen beneath it).
    reach = list(range(REACH, 2, -1)) + list(range(REACH + 1, FAR + 1))
    tiles = [{'x': c['x'] + d * sx, 'y': c['y'] + d * sy, 'z': z}
             for z, c in levels for d in reach for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    return levels[0][0], tiles


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    records = (skills.get('rooms') or {}).get('rooms') or {}
    memory = memory_of(skills)
    floor = (skills.get('delve') or {}).get('floor_z')
    plan = memory.get('plan') or {}
    if memory.get('status') == 'done' and floor is not None and plan.get('bottom') is not None and \
            floor < plan['bottom'] and (plan.get('levels') or 0) < MOST:
        # A later campaign asks for more: the same shaft goes on down.
        plan['phase'], plan['target_z'] = 'down', max(floor, plan['bottom'] - (MOST - (plan.get('levels') or 0)))
        memory['status'] = 'digging'
    if memory.get('status') == 'blocked' and not memory.get('plan') and len(memory.get('failed_starts') or []) < RESTARTS \
            and not 0 <= game_now(snapshot) - memory.get('no_site_at', -10 ** 9) < 7 * 1200:
        # No start found (0.100.49/50/55): the dwarves see more of the ground as they dig, so the
        # search is made again after a game week rather than never.
        memory['no_site_at'] = game_now(snapshot)
        memory['status'] = None
    if not memory.get('dry_tunnels_fix') and memory.get('failed_starts'):
        # 0.100.48: three shafts were given up at z116 as 'flooded' with no water in them (dry tunnels
        # beside the stair were taken for flooding); only the first, at z115, truly flooded.
        memory['dry_tunnels_fix'] = True
        truly = [g['start'] for g in memory.get('given_up') or [] if g.get('reason') != 'flooded at level 116']
        memory['failed_starts'] = truly
        if memory.get('status') == 'blocked' and (memory.get('plan') or {}).get('reason') == 'flooded at level 116':
            memory['plan'], memory['status'] = None, None
        controller.loop.event('sealed_shaft_restarts_restored', failed_starts=truly)
    if flooded(memory) and not idle(controller):
        from fortress_skills import quarry
        lost = memory['plan']
        try:
            quarry(controller.steward, snapshot, 'forget', starts=[lost['start']])
        except Exception as exc:
            controller.loop.event('sealed_shaft_forget_failed', error=str(exc)[:200])
        memory.setdefault('failed_starts', []).append(lost['start'])
        memory.setdefault('given_up', []).append({'start': lost['start'], 'reason': lost.get('reason'),
                                                  'bottom': lost.get('bottom')})
        memory['plan'], memory['status'] = None, None
        controller.loop.event('sealed_shaft_given_up', start=lost['start'], reason=lost.get('reason'))
        controller.loop.save()
        return MESSAGES['restarted'].format(reason=lost.get('reason'))
    if memory.get('status') in ('done', 'blocked') or idle(controller):
        return None
    if not memory.get('plan') and not spent(skills, records):
        return None
    now = game_now(snapshot)
    if not due(memory, now, RACING if memory.get('status') == 'sealing' else PACE):
        return None
    from fortress_skills import quarry
    previous = memory.get('status')
    if not memory.get('plan'):
        z, tiles = origin(skills, records)
        if z is None:
            return None
        target = max(floor if floor is not None else z - MOST, z - MOST)
        if target >= z:
            return None  # The campaign has not asked for anything deeper yet.
        tiles = away(tiles, memory.get('failed_starts') or [])
        started = quarry(controller.steward, snapshot, 'start', candidates=tiles)
        if not started.get('plan'):
            memory['status'] = 'blocked'
            memory['reason'] = started.get('reason', 'no dug floor beside the deepest shaft level')
            controller.loop.save()
            return MESSAGES['blocked'].format(reason=memory['reason'])
        plan = started['plan']
        plan['through'] = True     # Through stone too: quarry.lua stops at the target, not at stone.
        plan['smooth'] = True      # Wet levels smoothed, not walled (0.100.46).
        plan['target_z'] = target
        memory.update(plan=plan, status='started', target_z=target)
        controller.loop.event('sealed_shaft_started', start=plan['start'], target_z=target)
        controller.loop.save()
        return MESSAGES['started'].format(z=z)
    state = quarry(controller.steward, snapshot, 'advance', plan=memory['plan'], designate=True)
    memory['plan'] = state.pop('plan', memory['plan'])
    memory['status'] = state['status']
    memory['last'] = state
    if state['status'] in ('digging', 'sealing') and not 0 <= now - memory.get('miners_checked_at', -9999) < 1200:
        from fortress_skills import miners
        memory['miners_checked_at'] = now
        miners(controller.steward, snapshot, 2, assign=True)
    controller.loop.save()
    if state['status'] != previous:
        controller.loop.event('sealed_shaft', status=state['status'], detail=state)
        template = MESSAGES.get(state['status'])
        if template:
            return template.format(bottom=memory['plan'].get('bottom'), reason=memory['plan'].get('reason', ''),
                                   material=state.get('material', 0), need=state.get('need', 8))
    return None
