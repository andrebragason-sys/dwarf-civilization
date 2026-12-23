"""A well over water risen in an old shaft (0.100.468)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_springwell as sw


class SpringWell(unittest.TestCase):
    def step(self, results, skills=None):
        events = []
        c = SimpleNamespace(a={'skills': skills if skills is not None else {}}, steward=None,
                            loop=SimpleNamespace(event=lambda k, **d: events.append(k), save=lambda: None))
        said = []
        with mock.patch.object(sw, 'run', side_effect=results) as run, mock.patch.object(sw, 'idle', return_value=False):
            for day in range(len(results) + 2):
                said.append(sw.step(c, {'year': 1, 'tick': 1000 + 1300 * day, 'save': 's', 'site': 1, 'citizens': 124}))
        return events, said, run.call_count

    def test_built_once_and_told(self):
        got = {'wells': 1, 'waiting': 0, 'found': [{}], 'placed': {'x': 76, 'y': 138, 'z': 39}}
        events, said, calls = self.step([got, {'wells': 1, 'waiting': 1, 'found': []}, {'wells': 2, 'waiting': 0, 'found': []}])
        self.assertEqual(events, ['springwell_begun', 'springwell_built'])
        self.assertIn('old shaft', said[0])
        self.assertEqual(calls, 3)      # then a week's rest

    def test_one_more_for_every_eighty(self):
        self.assertEqual([sw.wells_wanted(n) for n in (7, 79, 80, 124, 160)], [1, 1, 2, 2, 3])

    def test_only_a_closed_pocket_the_aquifer_feeds(self):
        for part in ('f.outside or f.feature_global then return false', 'if f.water_table then feeds=true', 'not d.water_stagnant', 'not d.hidden'):
            self.assertIn(part, sw.SOURCE)


if __name__ == '__main__':
    unittest.main()
