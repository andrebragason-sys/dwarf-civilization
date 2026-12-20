import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEF = (ROOT / 'lua' / 'defence.lua').read_text(encoding='utf-8')


class AwayBurrowTest(unittest.TestCase):
    """0.100.291: with a dust or gas beast in sight the alert sends civilians to the Refuge's far side."""

    def test_away_burrow(self):
        part = DEF.split('3c. Away from the dust', 1)[1].split('-- 4. The hatch', 1)[0]
        self.assertIn("named('Away')", part)
        self.assertIn('math.abs(tx-f.x)<=20 and math.abs(ty-f.y)<=20 and math.abs(tz-f.z)<=4', part)
        self.assertIn('dfhack.burrows.clearTiles(away)', part)
        self.assertIn("out.away={alert='Refuge again'}", part)
        self.assertLess(DEF.index('3c. Away from the dust'), DEF.index('-- 4. The hatch over the entrance stair'))


if __name__ == '__main__':
    unittest.main()
