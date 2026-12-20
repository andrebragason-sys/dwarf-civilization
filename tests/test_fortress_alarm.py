import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.184: the civilian alarm only for real danger, and lifted only after half a day of calm."""
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / 'lua' / 'defence.lua').read_text(encoding='utf-8')


class AlarmTests(unittest.TestCase):
    def test_serious_only(self):
        self.assertIn('local serious=#targets>=3 or near_gate', SRC)
        self.assertIn("if #targets>0 and serious then", SRC)  # 0.100.293: inside too

    def test_lifted_after_calm(self):
        self.assertIn('now-st.last_seen>=600', SRC)
        self.assertIn('(inside or (#targets==0 and calm) or (quiet and alarm_on))', SRC)


    def test_berserk_citizen_is_a_target(self):
        self.assertIn('df.mood_type.Berserk', SRC)
        self.assertIn("kind='berserk'", SRC)


if __name__ == '__main__':
    unittest.main()
