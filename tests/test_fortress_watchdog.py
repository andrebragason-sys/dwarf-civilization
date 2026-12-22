import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fortress_rules import DAY
from fortress_watchdog import CLOCK_SECONDS, Watchdog, step


class WatchdogTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.c = SimpleNamespace(a={'skills': {}, 'runtime': {'services': {}}}, dry_run=False,
                                 steward=MagicMock(), loop=MagicMock(), _writing=None)
        self.c.loop.directory = Path(self.folder.name)
        self.s = {'year': 254, 'tick': 0, 'save': 's', 'site': 1}

    def tearDown(self):
        self.folder.cleanup()

    def run_at(self, tick, dig=None):
        dig = dig or {'designated': 0, 'jobs': 0, 'working': 0, 'miners': 2, 'unreached': []}
        with patch('fortress_watchdog.idle', return_value=False), \
                patch('fortress_watchdog.dig_watch', side_effect=lambda *a, **k: dict(dig, cleared=len(k.get('clear', ())))):
            return step(self.c, {**self.s, 'tick': tick})

    def test_a_service_that_stops_moving_is_reported_once_then_again_a_week_later(self):
        self.c.a['skills']['core'] = {'status': 'digging', 'plan': {'start': {'x': 1}}}
        self.assertIsNone(self.run_at(0))
        self.assertIsNone(self.run_at(2 * DAY))
        message = self.run_at(3 * DAY)
        self.assertIn('core has not moved for 3 game days', message)
        self.assertIn('no reason is known', message)
        self.assertIsNone(self.run_at(4 * DAY))             # Not again at once.
        self.assertIn('core', self.run_at(10 * DAY + 10))   # But again a week later.
        self.assertTrue((Path(self.folder.name) / 'stalls.jsonl').exists())
        import json
        beat = json.loads((Path(self.folder.name) / 'heartbeat.json').read_text())
        self.assertIn('service:core', beat['open_stalls'])

    def test_progress_and_finished_services_are_quiet(self):
        self.c.a['skills']['core'] = {'status': 'digging'}
        self.run_at(0)
        self.c.a['skills']['core'] = {'status': 'dug'}      # It moved.
        self.assertIsNone(self.run_at(3 * DAY))
        self.c.a['skills']['core'] = {'status': 'ready'}    # Finished: may sit still for ever.
        self.c.a['skills']['well'] = {'status': 'working'}
        self.assertIsNone(self.run_at(30 * DAY))

    def test_digging_that_nobody_works_gets_miners(self):
        dig = {'designated': 5, 'jobs': 0, 'working': 0, 'miners': 0, 'unreached': [], 'unreached_count': 0}
        self.assertIsNone(self.run_at(0, dig))
        with patch('fortress_skills.miners', return_value={'miners': 3}) as call:
            message = self.run_at(DAY, dig)
        self.assertIn('nobody has dug for a day', message)
        call.assert_called_once()

    def test_a_free_pick_finds_a_miner_when_the_fort_has_too_few(self):
        dig = {'designated': 0, 'jobs': 0, 'working': 0, 'miners': 3, 'spare_picks': 2, 'unreached': [], 'unreached_count': 0}
        self.s['citizens'] = 80
        with patch('fortress_skills.miners', return_value={'miners': 3, 'added': [{'name': 'Tun'}]}) as call:
            message = self.run_at(0, dig)
        self.assertEqual(call.call_args.args[2], 6)  # One miner for every twelve dwarves.
        self.assertIn('Tun took up a pick', message)
        self.s['citizens'] = 30
        with patch('fortress_skills.miners') as call:
            self.run_at(700, dig)
        call.assert_not_called()  # Three miners are enough for thirty.

    def test_the_pick_goes_to_the_better_digger(self):
        """0.100.389: a fisher held Hallcages' third pick while a skilled miner stood idle."""
        dig = {'designated': 0, 'jobs': 0, 'working': 0, 'miners': 3, 'spare_picks': 0, 'unreached': [], 'unreached_count': 0}
        self.s['citizens'] = 14
        got = {'miners': 3, 'added': [], 'swapped': [{'from': 'Fath, Fisherdwarf', 'to': 'Urvad, Miner', 'skill': 10, 'was': 0}]}
        with patch('fortress_skills.miners', return_value=got) as call:
            self.run_at(0, dig)
            call.assert_not_called()
            self.assertIn('Fath gave the pick to Urvad', self.run_at(DAY, dig))
            self.run_at(DAY + 100, dig)
            self.assertEqual(call.call_count, 1)

    def test_slow_digging_is_not_a_stall(self):
        dig = {'designated': 13, 'jobs': 0, 'working': 0, 'miners': 3, 'unreached': [], 'unreached_count': 0}
        self.assertIsNone(self.run_at(0, dig))
        self.assertIsNone(self.run_at(DAY, dict(dig, designated=8)))  # Fewer tiles left: someone dug.

    def test_unreachable_designations_are_cleared_after_a_day(self):
        dig = {'designated': 1, 'jobs': 0, 'working': 0, 'miners': 2, 'unreached': ['1,2,3'], 'unreached_count': 1}
        self.assertIsNone(self.run_at(0, dig))
        message = self.run_at(DAY, dig)
        self.assertIn('could not be reached', message)
        self.assertIn('cleared', message)
        self.assertNotIn('nobody has dug', message)  # Unreachable tiles are not a miner problem.

    def test_a_frozen_clock_is_reported_and_resumed(self):
        with patch('fortress_watchdog.time.time', return_value=1000):
            self.assertIsNone(self.run_at(5))
        self.c.steward._run.return_value = 'UNSTALL_RESULT:{"acted": ["closed the trade panel"], "focus": "dwarfmode/Trade/Default"}'
        with patch('fortress_watchdog.time.time', return_value=1000 + CLOCK_SECONDS):
            message = self.run_at(5)
        self.assertIn('game time has not moved', message)
        self.assertIn('closed the trade panel', message)
        self.assertIn('pause_state=false', self.c.steward._run.call_args[0][1])
        with patch('fortress_watchdog.time.time', return_value=1000 + CLOCK_SECONDS + 60):
            self.assertIsNone(self.run_at(5))  # Not again within five minutes.
        with patch('fortress_watchdog.time.time', return_value=1000 + 2 * CLOCK_SECONDS + 1):
            self.assertIn('game time has not moved for 10 minutes', self.run_at(5))  # Tried and told again.
        with patch('fortress_watchdog.time.time', return_value=1000 + 3 * CLOCK_SECONDS):
            self.assertIsNone(self.run_at(6))  # Time moves: the stall is over.
        self.assertIn('stall_over', [c.args[0] for c in self.c.loop.event.call_args_list])

    def test_a_service_failing_cycle_after_cycle_is_reported(self):
        self.c.a['runtime']['services']['well'] = 'failed'
        messages = [self.run_at(i) for i in range(5)]
        self.assertIn('failed 5 cycles in a row', messages[-1])


if __name__ == '__main__':
    unittest.main()
