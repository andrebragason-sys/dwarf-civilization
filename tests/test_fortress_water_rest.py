import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
"""0.100.458: a map with no shore to drink from is not searched from end to end every day."""
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_skills as fs


class WaterRest(unittest.TestCase):
    def looks(self, answer, days):
        c = SimpleNamespace(a={'skills': {}}, steward=None, dry_run=False, loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        with mock.patch.object(fs, 'water_access', return_value=answer) as look, mock.patch.object(fs, 'idle', return_value=False):
            for day in range(days):
                fs.water_step(c, {'year': 1, 'tick': day * 1200, 'save': 's', 'site': 1})
        return look.call_count

    def test_no_shore_rests_a_week_after_three_days(self):
        self.assertEqual(self.looks({'status': 'candidate'}, 25), 7)

    def test_a_shore_is_looked_at_every_day(self):
        self.assertEqual(self.looks({'status': 'reachable', 'water': {'x': 1}, 'shore': {'x': 2}}, 25), 25)


if __name__ == '__main__':
    unittest.main()
