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
