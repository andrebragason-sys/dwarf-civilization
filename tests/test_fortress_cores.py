"""The floor centre cores (0.100.360; owner 2026-12-22 00:23)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest

import fortress_cores as fc
import fortress_layout_bundle as lb
import fortress_levelplan as lp


class Cores(unittest.TestCase):
    def test_five_variations_each_keep_the_core_standard(self):
        self.assertEqual(len(fc.CORES), 5)
        for key, make in fc.CORES.items():
            g = make()
            self.assertEqual(fc.problems(g), [], key)
            kinds = [s['kind'] for s in lp.slots(g)]
            self.assertGreaterEqual(kinds.count('O'), 3, key)   # three or more: the owner gave each core a fourth (2026-12-22 09:44)
            self.assertGreaterEqual(kinds.count('B'), 20, key)

    def test_the_file_holds_the_cores(self):
        self.assertEqual([e['key'] for e in lb.read_bundle()['cores']], list(fc.BUILTIN))

    def test_full_floors_grow_north_and_south_on_sound_rock(self):
        """0.100.465 (the owner, 2026-12-21: floors of three to six layouts in each direction)."""
        import copy, json
        import fortress_quarter as fq
        at = {'x': 112, 'y': 119, 'z': 46}
        memory = {'quarter': {'levels': [], 'given': {}, 'cores': True}}
        q = fq.quarter_of(memory, 0, at, 240)
        for n in ['deep_hall', 'tavern'] + list(fq.MESS):
            q.give(n, lambda k: ('A', 't', 'L'))
        while q.add_wing('H') is not None or q.plan_level(lambda k: ('A', 't', 'L')) is not None:
            pass
        before = copy.deepcopy(q.records(at, 44, 45))
        self.assertIsNone(q.add_wing('H'))                       # nothing without a look at the ground
        q.ground = {k: ({(x, y) for x in range(0, 100) for y in range(240)} if k == 1 else set()) for k in range(1, 6)}
        self.assertEqual(q.add_wing('H'), 1)
        self.assertEqual(q.m['levels'][1]['wings'][-1]['side'], 'S')     # the north of that floor is wet
        self.assertEqual(json.dumps(q.records(at, 44, 45), sort_keys=True), json.dumps(before, sort_keys=True))
        g = q.grid(1)
        ways = [s for s in q.slots(1) if s['id'] // 1000 == 3]
        self.assertTrue(ways and all(s['way'] for s in ways))    # every room there can be walked to
        q.ground[2] = {(x, y) for x in range(240) for y in range(240)}
        self.assertEqual(q.add_wing('H'), 3)

    def test_more_gardens_for_idle_picks(self):
        """0.100.467."""
        import fortress_bottleneck as fb
        import fortress_quarter as fq
        import fortress_rooms as fr
        for name in fq.GARDENS + ('mess7',):
            self.assertIn(name, dict(fb.AMBITIONS))
            self.assertIn(name, fr.ORDER if hasattr(fr, 'ORDER') else fr.LABELS)
        q = fq.quarter_of({'quarter': {'levels': [], 'given': {}, 'cores': True}}, 0, {'x': 112, 'y': 119, 'z': 46}, 240)
        self.assertTrue(q.give('deep_hall', lambda k: ('A', 't', 'L')) and q.give('garden2', lambda k: ('A', 't', 'L')))
        rec = q.records({'x': 112, 'y': 119, 'z': 46}, 44, 45)['garden2']
        self.assertGreater(sum(f['type'] == 'Statue' for f in rec['furniture']), 2)

    def test_a_broken_core_is_refused(self):
        g = fc.CORES['core_square_cross']()
        for y, row in enumerate(g):
            for x, c in enumerate(row):
                if c == 'X':
                    g[y][x] = '='
        self.assertIn('the great stair must be one 2x2 block of X', fc.problems(g))


if __name__ == '__main__':
    unittest.main()
