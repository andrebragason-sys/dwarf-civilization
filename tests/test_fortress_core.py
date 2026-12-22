import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from fortress_ai import Steward
from fortress_autonomy import AutonomousController
from fortress_loop import GoalLoop
import fortress_core


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for target in ('fortress_autonomy.ROOT', 'fortress_core.ROOT'):
            patcher = patch(target, Path(self.tmp.name))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.s = {'save': 'r', 'site': 1, 'year': 250, 'tick': 10, 'citizens': 7, 'supplies': {'DRINK': 60}}
        steward = Steward({'df_directory': '.', 'dfhack_executable': 'unused', 'model': 'unused'})
        steward._run = Mock(return_value='{}')
        self.c = AutonomousController(GoalLoop(steward, {'goal': 'City', 'milestones': []}, Path(self.tmp.name)))

    def plan(self, n):
        return {'start': {'x': n, 'y': 1, 'z': 160}, 'dir': [1, 0]}

    def test_hall_is_dug_then_workshops_and_office_follow(self):
        calls = []
        answers = iter([{'status': 'site', 'plan': self.plan(1)},
                        {'status': 'digging', 'placed': [], 'needs': []},
                        {'status': 'dug', 'placed': ['carpenter', 'mason', 'mechanic'], 'needs': ['door', 'table']}])
        def fake(steward, snapshot, mode, plan=None, designate=False, workshops=(), manager=None, avoid=(), dorm=False, farm=False, wood_furnaces=0, no_office=False):
            calls.append((mode, list(workshops)))
            return next(answers)
        snap = dict(self.s)
        with patch('fortress_core.core', side_effect=fake):
            self.assertIn('digging the underground', fortress_core.step(self.c, snap))
            self.assertFalse(snap['surface_workshops'])
            self.assertIn('carpenter, mason, mechanic', fortress_core.step(self.c, {**self.s, 'tick': 500}))
        self.assertEqual(calls[1], ('advance', ['still', 'carpenter', 'mason', 'mechanic']))  # The still first (0.100.100).
        self.assertEqual(self.c.a['skills']['core']['needs'], ['door', 'table'])

    def test_still_from_the_start(self):  # 0.100.100: Latesmith died of thirst waiting for its still.
        self.assertEqual(fortress_core.wanted_workshops(self.c, self.s)[0], 'still')
        self.assertIn('still', fortress_core.wanted_workshops(self.c, {**self.s, 'supplies': {'DRINK': 5}}))
        self.c.a['skills'] = {'well': {'status': 'working'}}
        self.assertIn('still', fortress_core.wanted_workshops(self.c, self.s))

    def test_flooded_sites_are_avoided_and_surface_is_the_last_resort(self):
        avoided = []
        def fake(steward, snapshot, mode, plan=None, designate=False, workshops=(), manager=None, avoid=(), dorm=False, farm=False, wood_furnaces=0, no_office=False):
            if mode == 'survey':
                avoided.append(len(avoid))
                return {'status': 'site', 'plan': self.plan(len(avoid))}
            return {'status': 'flooded'}
        snap = dict(self.s)
        with patch('fortress_core.core', side_effect=fake):
            for tick in (0, 500, 1000):
                message = fortress_core.step(self.c, {**snap, 'tick': tick})
            last = {**snap, 'tick': 1500}
            fortress_core.step(self.c, last)
        self.assertEqual(avoided, [0, 1, 2])
        self.assertIn('workshops may go on the surface', message)
        self.assertTrue(last['surface_workshops'])


if __name__ == '__main__':
    unittest.main()
