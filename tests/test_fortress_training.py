"""War and hunting dogs (0.100.323)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_training as ft


class TrainingTest(unittest.TestCase):
    def controller(self):
        return SimpleNamespace(a={'skills': {}}, steward=MagicMock(), loop=MagicMock(), dry_run=False)

    def test_war_dogs_wanted(self):
        self.assertEqual(ft.war_wanted(20), 6)
        self.assertEqual(ft.war_wanted(133), 13)

    def test_assigns_and_rests_ten_days(self):
        c = self.controller()
        snap = {'year': 282, 'tick': 1000, 'citizens': 133, 'save': 's', 'site': 1}
        result = {'added': [{'id': 1, 'kind': 'war'}, {'id': 2, 'kind': 'hunt'}], 'war': 0, 'hunt': 0, 'zones': 3,
                  'trainers': 9, 'candidates': 40}
        with patch('fortress_training.idle', return_value=False), patch('fortress_training.run', return_value=result) as run:
            message = ft.step(c, snap)
            self.assertIn('1 put down for war training and 1 for hunting', message)
            self.assertEqual(run.call_args[0][2]['war'], 13)
            self.assertIsNone(ft.step(c, dict(snap, tick=5000)))      # Within ten days: rests.
            self.assertEqual(run.call_count, 1)

    def test_no_zone_is_told_once(self):
        c = self.controller()
        snap = {'year': 282, 'tick': 1000, 'citizens': 50, 'save': 's', 'site': 1}
        with patch('fortress_training.idle', return_value=False), \
                patch('fortress_training.run', return_value={'added': [], 'zones': 0}):
            self.assertIn('no animal training zone', ft.step(c, snap))
            self.assertIsNone(ft.step(c, dict(snap, tick=20000)))


if __name__ == '__main__':
    unittest.main()
