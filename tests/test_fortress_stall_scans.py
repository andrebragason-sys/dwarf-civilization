import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DJ = (ROOT / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8')
WA = (ROOT / 'lua' / 'water_access.lua').read_text(encoding='utf-8')


class StallScansTest(unittest.TestCase):
    """0.100.288: whole-map scans that held the game still are not repeated needlessly."""

    def test_sand_search_rests_when_nothing_found(self):
        part = DJ.split('0.100.288', 1)[1]
        self.assertIn("rawget(_G,'claude_sand_search')", part)
        self.assertIn('now-last.at<6000', part)
        self.assertIn("rawset(_G,'claude_sand_search',{at=now,found=best~=nil})", DJ)

    def test_water_map_not_searched_when_shore_known(self):
        self.assertIn('(shore and -1 or math.min(MZ-1,anchor.z+4))', WA)


if __name__ == '__main__':
    unittest.main()
