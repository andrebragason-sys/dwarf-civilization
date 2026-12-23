"""When an older save is loaded (0.100.477).

The harness's own notes do not go back with the game. On 2026-12-23 the game crashed and came back two months earlier: halls stood in the
notes as finished that were rock again, checks were put off until days already noted, and the world council would not meet because it "had
met". So the clock is watched: when it runs backwards, every time noted in the days that never happened becomes now, every
finished hall is looked over again, and the council of the world may meet again.
"""
from fortress_rules import game_now

SLIP = 200            # ticks: the clock may be read a moment late
AHEAD = ('until', 'due', 'next')     # times set for days to come, not noted from days gone by


def turn_back(node, now, last):
    """Every time noted after `now` and up to `last`, set to `now`. Returns how many."""
    n = 0
    items = node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()
    for key, value in list(items):
        if isinstance(value, (dict, list)):
            n += turn_back(value, now, last)
        elif type(value) in (int, float) and now < value <= last and not any(w in str(key) for w in AHEAD):
            node[key] = now
            n += 1
    return n


def step(controller, snapshot):
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('reload', {})
    now = game_now(snapshot)
    rooms = skills.get('rooms') or {}
    last = memory.get('clock')
    if last is None:                              # the first look: the latest look at a hall tells when the notes were last kept
        last = max([now] + list((rooms.get('done_checked') or {}).values()))
    memory['clock'] = now
    if last - now <= SLIP:
        return None
    memory['back'] = {'from': last, 'to': now}
    n = turn_back(skills, now, last)
    memory['clock'] = now
    memory['back'] = {'from': last, 'to': now}
    again = len(rooms.pop('done_checked', None) or {})
    (skills.get('world') or {}).pop('season', None)
    controller.loop.event('clock_went_back', by=last - now, times=n, halls_looked_over=again)
    return None
