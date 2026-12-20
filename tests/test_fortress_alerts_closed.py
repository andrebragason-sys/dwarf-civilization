import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.211: the alert icons down the left of the screen are closed by the pause watcher, their words kept."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PW = (ROOT / 'lua' / 'pause_watch.lua').read_text(encoding='utf-8')
MGMT = (ROOT / 'harness' / 'fortress_management.py').read_text(encoding='utf-8')


class AlertTests(unittest.TestCase):
    def test_alerts_closed_after_grace(self):
        self.assertIn('announcement_alert', PW)
        self.assertIn('ALERT_GRACE', PW)
        self.assertIn('al:erase(i);a:delete()', PW)

    def test_not_while_hovered_or_kept(self):
        self.assertIn('current_hover_alert', PW)
        self.assertIn('claude_alerts_keep', PW)

    def test_runs_before_pause_hold(self):
        self.assertLess(PW.index('announcement_alert'), PW.index("if rawget(_G,'claude_pause_hold')"))

    def test_words_reach_the_overseer(self):
        self.assertIn('watch.alerts', MGMT)
        self.assertIn('alert(s) on the left of the screen', MGMT)


if __name__ == '__main__':
    unittest.main()
