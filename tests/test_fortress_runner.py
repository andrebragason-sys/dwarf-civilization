import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import time
import unittest
from unittest.mock import patch

import fortress_runner as fr


class Loop:
    def __init__(self):
        self.events = []

    def event(self, kind, **data):
        self.events.append(kind)


class Controller:
    def __init__(self):
        self.a = {}
        self.loop = Loop()


class RunnerTests(unittest.TestCase):
    def run_step(self, control=True, heartbeat=10000.0, system='nt', controller=None, now=None):
        controller = controller or Controller()
        with patch.object(fr, 'wanted', return_value=control), patch.object(fr, 'age', return_value=heartbeat), \
                patch.object(fr, 'launch') as launch, patch.object(fr.SCRIPT.__class__, 'exists', return_value=True):
            fr.step(controller, now=now or time.time(), system=system)
        return launch, controller

    def test_starts_a_silent_runner(self):
        launch, controller = self.run_step()
        launch.assert_called_once()
        self.assertEqual(controller.loop.events, ['runner_started'])

    def test_leaves_a_live_runner(self):
        launch, _ = self.run_step(heartbeat=5)
        launch.assert_not_called()

    def test_respects_stop(self):
        launch, _ = self.run_step(control=False)
        launch.assert_not_called()

    def test_not_twice_in_five_minutes(self):
        launch, controller = self.run_step(now=1000000.0)
        launch2, _ = self.run_step(controller=controller, now=1000000.0 + 120)
        launch2.assert_not_called()

    def test_only_on_windows(self):
        launch, _ = self.run_step(system='posix')
        launch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
