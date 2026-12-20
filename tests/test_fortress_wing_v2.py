import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.90: the shallow wing, offices, kitchen and well house of a new fort keep the owner's rules."""
import string
import unittest

import fortress_levelplan as lp
import fortress_rooms as fr
import fortress_wellhouse as wh

PLAN = {'start': {'x': 60, 'y': 60, 'z': 129}, 'dir': [1, 0], 'z': 128}


def render(rooms, extra=()):
    """Corridors '=', doors '+', each room its own letter, the core's stair 'X'; ways cross rooms never."""
    doors = {(f['x'], f['y']) for r in rooms.values() for f in r.get('furniture', []) if f.get('type') == 'Door'}
    inside, letters = {}, iter(l for l in string.ascii_uppercase if l not in 'XF')
    count = {}
    for r in rooms.values():
        for t in {(t['x'], t['y']) for t in r.get('tiles', [])}:
            count[t] = count.get(t, 0) + 1
    for name, r in rooms.items():
        own = {(t['x'], t['y']) for t in r.get('tiles', [])} - doors
        own = {t for t in own if count[t] == 1}  # A room's inside: dug for that room alone.
        if own:
            ch = next(letters)
            for t in own:
                inside[t] = ch
    dug = {(t['x'], t['y']) for r in rooms.values() for t in r.get('tiles', [])} | set(extra)
    xs, ys = [p[0] for p in dug | set(inside)], [p[1] for p in dug | set(inside)]
    x0, y0 = min(xs) - 1, min(ys) - 1
    g = lp.grid(max(xs) - x0 + 2, max(ys) - y0 + 2)
    for (x, y) in dug:
        g[y - y0][x - x0] = '='
    for (x, y), ch in inside.items():
        g[y - y0][x - x0] = ch
    for (x, y) in doors:
        if (x, y) not in inside:
            g[y - y0][x - x0] = '+'
    s = PLAN['start']
    g[s['y'] - y0][s['x'] - x0] = 'X'
    return g


class WingV2(unittest.TestCase):
    def test_new_wing_offices_and_kitchen_keep_the_rules(self):
        rooms = fr.layout_v2(PLAN)
        rooms.update(fr.office_layout_v2(PLAN, {}))
        rooms.pop('gate')
        g = render(rooms)
        self.assertEqual(lp.check(g, stair=False), [])  # The shallow wing's stair is the shaft's top, not a deep floor's.

    def test_a_fort_with_a_wing_keeps_it(self):
        self.assertEqual(fr.wing_version({'rooms': {'dorm2': {'status': 'done'}}}), 1)
        self.assertEqual(fr.wing_version({'rooms': {}}), 2)

    def test_well_house_follows_the_new_wing(self):
        skills = {'core': {'plan': PLAN}, 'quarry': {'plan': {'sealed': [126]}}, 'rooms': {'wing': 2}}
        p = wh.plan_for(skills)
        offices = fr.office_layout_v2(PLAN, {})
        dug = {(t['x'], t['y']) for r in offices.values() for t in r['tiles']}
        room = {(t['x'], t['y']) for t in p['room']}
        near = {(x + dx, y + dy) for x, y in room for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        self.assertFalse(near & dug)                                         # Rock all round the well room.
        self.assertTrue(any((t['x'], t['y']) in dug for t in p['access']))  # Reached from corridor D.


if __name__ == '__main__':
    unittest.main()
