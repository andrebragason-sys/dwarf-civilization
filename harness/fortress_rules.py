"""The common skeleton of every fixed-rule service.

Each rule service follows the same shape, learned the hard way:
  - it does nothing in a dry run or once a stop has been requested (idle);
  - it measures time in game ticks, never real time (game_now);
  - it checks at its own pace, faster while it is racing something (due);
  - anything that should make progress has a deadline: stuck for too long
    means a fallback, not waiting forever (stuck_for);
  - it reports what it did as a short message and records events and lessons.
"""
from fortress_ai import ROOT

TICKS_PER_YEAR = 403200
DAY = 1200  # Game ticks in a day.


def idle(controller):
    """True when a rule should not act: dry run, or a stop was requested."""
    return bool(getattr(controller, 'dry_run', False)) or (ROOT / 'autonomy-runtime' / 'stop').exists()


def milestone_citizens(controller, snapshot):
    """The count a milestone is measured by (0.100.64; owner, 2026-12-10 15:16: "Things that only show up
    like a hammerer after the fort reaches some milestone/s have to remain if the fort suffers large losses
    of dwarves as they are still needed"): the most citizens the fort has ever had, never fewer than now."""
    now = snapshot.get('citizens') or 0
    saga = getattr(controller, 'saga', None)
    peak = ((getattr(saga, 'data', None) or {}).get('peak_citizens') or 0) if saga else 0
    memory = controller.a.setdefault('skills', {}).setdefault('milestones', {})
    memory['peak'] = max(memory.get('peak') or 0, peak, now)
    return memory['peak']


def game_now(snapshot):
    return snapshot['year'] * TICKS_PER_YEAR + snapshot['tick']


def due(memory, now, pace, key='checked_at'):
    """True (and the check is recorded) when `pace` ticks have passed since the
    last check. A clock that went backwards (a reloaded save) counts as due."""
    last = memory.get(key)
    if last is not None and 0 <= now - last < pace:
        return False
    memory[key] = now
    return True


def stuck_for(memory, stuck, now, key='stuck_since'):
    """How long a condition has held (0 when it does not hold any more)."""
    if not stuck:
        memory[key] = None
        return 0
    memory[key] = memory.get(key) or now
    return now - memory[key]


def fort_name():
    """The running fort's name as the launcher chose it (autonomy-runtime/current-fort.json), or ''."""
    import json
    from fortress_ai import ROOT
    try:
        return json.loads((ROOT / 'autonomy-runtime' / 'current-fort.json').read_text(encoding='utf-8')).get('name') or ''
    except Exception:
        return ''


ELEVATION_OFFSET = None  # 0.100.295: z + this = the game's Elevation readout (set from region_z by Steward.state)


MAP_W = 192      # tiles along the map's side (0.100.385: set by Steward.state; Hallcages' map is 240)


def shown(z):
    """The Elevation for a message: the number the player sees, or the level itself before the game has been asked."""
    return z if ELEVATION_OFFSET is None or z is None else z + ELEVATION_OFFSET


def elevation(z):
    """The Elevation the player sees in the game for map level z, or None when not known yet."""
    if z is None or ELEVATION_OFFSET is None:
        return None
    return z + ELEVATION_OFFSET


def level_name(z, surface_z):
    """A level by the Elevation number the player sees in the game (owner, 2026-12-20 13:13: "Always use the
    elevation numbers the player sees in game"; the game reads z + region_z - 100). Before the game has been asked,
    the older count from the surface (level 0) stands in."""
    if z is None:
        return 'level %s' % z
    if ELEVATION_OFFSET is not None:
        return 'elevation %d' % (z + ELEVATION_OFFSET)
    if surface_z is None:
        return 'level %s' % z
    return 'level %d' % (z - surface_z)
