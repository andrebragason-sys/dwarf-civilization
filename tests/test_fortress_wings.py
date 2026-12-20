import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.140: wings joined by an extended hallway, and compact 2x2 bedroom layouts."""
import unittest

from fortress_levelplan import PLANS, check, compose, slots, exit_band
from fortress_quarter import Quarter


class WingTests(unittest.TestCase):
    def test_compact_layouts_pass_the_layout_rules(self):
        for key in ('compact', 'compact_rows'):
            g = PLANS[key]()
            self.assertEqual(check(g), [], key)
            rooms = [s for s in slots(g) if s['kind'] == 'B']
            self.assertGreaterEqual(len(rooms), 70)
            self.assertTrue(all(len(r['tiles']) == 4 for r in rooms))   # 2x2.

    def test_a_wing_continues_the_main_street(self):
        base = PLANS['private']()
        g, starts = compose(base, [{'plan': 'compact', 'side': 'E'}])
        self.assertEqual(check(g), [])
        y0, y1 = exit_band(base, 'E')
        self.assertTrue(all(g[y][len(base[0]) + k] == '=' for y in range(y0, y1 + 1) for k in range(3)))  # Connector.
        self.assertGreater(sum(1 for s in slots(g) if s['kind'] == 'B'), 100)

    def test_a_full_quarter_grows_a_wing_and_keeps_its_rooms(self):
        m = {'quarter': {'levels': [{'plan': 'private'}] * 6, 'given': {}}}
        m['quarter']['levels'] = [{'plan': 'private'} for _ in range(6)]
        q = Quarter(m)
        for k in range(6):                       # Every bedroom of every level already taken.
            ids = [s['id'] for s in q.slots(k) if s['kind'] == 'B']
            q.m['given']['full%d' % k] = {'level': k, 'rooms': [(k, i) for i in ids]}
        before = {s['id']: frozenset(s['tiles']) for s in q.slots(1)}
        self.assertTrue(q.give('homes8', lambda k: ('private', 'test', None)))
        level = q.m['given']['homes8']['level']
        self.assertEqual(q.m['levels'][level]['wings'][0]['plan'], 'compact')
        self.assertTrue(all(i >= 1000 for _, i in q.m['given']['homes8']['rooms']))
        after = {s['id']: s for s in q.slots(level)}
        self.assertTrue(all(i in after for i in (before if level == 1 else {})))
        self.assertEqual(check(q.grid(level)), [])


if __name__ == '__main__':
    unittest.main()
