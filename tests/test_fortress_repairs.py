import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from unittest import mock
from types import SimpleNamespace

import fortress_repairs as fr


class Loop:
    def __init__(self):
        self.events = []

    def event(self, kind, **kw):
        self.events.append((kind, kw))


class RepairTests(unittest.TestCase):
    def setUp(self):  # 0.100.98: these are Phantomstandard's own.
        p = mock.patch('fortress_rules.fort_name', return_value='Phantomstandard')
        p.start()
        self.addCleanup(p.stop)

    def test_level_137_walls_close_hospital_and_tavern(self):
        r = fr.REPAIRS['level137']
        walls = {tuple(w) for w in r['walls']}
        self.assertIn((128, 89), walls)          # Between the hospital and the tavern.
        self.assertIn((124, 87), walls)          # Between the hospital and the corridor.
        self.assertNotIn((125, 87), walls)       # The hospital's door.
        self.assertEqual(r['doors'], [[125, 87], [131, 87]])
        self.assertFalse(any(y in (84, 85, 86) for _, y in walls))  # The corridor stays three wide.

    def test_planned_once_and_held_back_when_beds_would_be_cut_off(self):
        calls = []
        real = fr.run
        fr.run = lambda steward, snapshot, repair, act: calls.append(act) or {'status': 'planned', 'walls': 19, 'doors': 2}
        try:
            c = SimpleNamespace(a={}, loop=Loop(), steward=None)
            self.assertIn('planned', fr.step(c, {'site': 2190}))
            self.assertIsNone(fr.step(c, {'site': 2190}))
            self.assertEqual(calls, [True])
            fr.run = lambda *a, **k: {'status': 'refused: beds would be cut off', 'unreachable': [[1, 2]]}
            c2 = SimpleNamespace(a={}, loop=Loop(), steward=None)
            self.assertIn('held back', fr.step(c2, {'site': 2190}))
            self.assertIsNone(fr.step(SimpleNamespace(a={}, loop=Loop(), steward=None), {'site': 2188}))  # Another fort's map.
        finally:
            fr.run = real


if __name__ == '__main__':
    unittest.main()
