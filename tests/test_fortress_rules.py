import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

from fortress_rules import due, game_now, stuck_for


class RuleSkeletonTests(unittest.TestCase):
    def test_due_paces_checks_and_survives_a_reload(self):
        memory = {}
        self.assertTrue(due(memory, 1000, 400))
        self.assertFalse(due(memory, 1200, 400))
        self.assertTrue(due(memory, 1400, 400))
        self.assertTrue(due(memory, 10, 400))  # The clock went back: an older save was loaded.

    def test_stuck_for_counts_only_while_stuck(self):
        memory = {}
        self.assertEqual(stuck_for(memory, True, 100), 0)
        self.assertEqual(stuck_for(memory, True, 2500), 2400)
        self.assertEqual(stuck_for(memory, False, 2600), 0)
        self.assertEqual(stuck_for(memory, True, 3000), 0)

    def test_game_now(self):
        self.assertEqual(game_now({'year': 2, 'tick': 5}), 2 * 403200 + 5)




class PauseWatchTests(unittest.TestCase):
    def test_install_runs_the_watcher_every_ten_frames(self):
        from unittest.mock import Mock
        from fortress_management import install_pause_watch
        steward = Mock()
        steward._run.return_value = 'PAUSE_WATCH_INSTALLED'
        install_pause_watch(steward)
        code = steward._run.call_args[0][1]
        self.assertIn("'claude-pause'", code)
        self.assertIn("'frames'", code)
        from fortress_management import PAUSE_WATCH
        source = PAUSE_WATCH.read_text(encoding='utf-8')
        self.assertIn('DO_MEGA=false', source)  # Popups no longer halt the game.
        self.assertIn('TRADE_WAIT', source)  # The trade screen may pause, briefly.


if __name__ == '__main__':
    unittest.main()
