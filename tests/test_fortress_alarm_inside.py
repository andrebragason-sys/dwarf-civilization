import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEF = (ROOT / 'lua' / 'defence.lua').read_text(encoding='utf-8')


class AlarmInsideTest(unittest.TestCase):
    """0.100.293: a serious foe inside the hold sounds the alarm; (0.100.297: cleared with no foe in sight, or half a day after the last serious one)."""

    def test_serious_inside_sounds(self):
        part = DEF.split('0.100.293', 1)[1].split('0.100.177', 1)[0]
        self.assertIn('if #targets>0 and serious then', part)
        self.assertNotIn('if #targets>0 and not inside and serious then', DEF)
        self.assertIn("if (#targets==0 or quiet) and alarm_on and ok and alert.can_clear_alarm()", part)


class FlyerReachTest(unittest.TestCase):
    def test_flyer_reached_by_the_ground_beside_it(self):
        part = DEF.split('local function reachable(u)', 1)[1].split('\nend', 1)[0]
        self.assertIn('for dz=-1,0 do for dx=-1,1 do for dy=-1,1 do', part)


if __name__ == '__main__':
    unittest.main()
