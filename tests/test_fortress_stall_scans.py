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
        self.assertIn('now-last.at<100800', part)   # 0.100.305: a season (five days were under seven minutes of play)
        self.assertIn("rawset(_G,'claude_sand_search',{at=now,found=best~=nil})", DJ)

    def test_water_search_cheap_sliced_and_rests(self):   # 0.100.316: froze the game a minute every resilience pass
        r = (Path(__file__).resolve().parent.parent / 'lua' / 'resilience.lua').read_text(encoding='utf-8')
        part = r.split('local function find_water()', 1)[1].split('local function make_zone', 1)[0]
        self.assertNotIn('canWalkBetween', part)
        self.assertIn('dfhack.maps.getWalkableGroup(q)==group', part)
        self.assertIn('while scan.i<#blocks and os.clock()-t0<0.3 do', part)
        self.assertIn('now-last.at<100800', part)

    def test_sand_walk_in_slices(self):   # 0.100.305: never more than about half a second a pass
        self.assertIn("while scan.i<#blocks and os.clock()-t0<0.4 do", DJ)
        self.assertIn("if scan.i<#blocks then best=nil", DJ)

    def test_water_map_not_searched_when_shore_known(self):
        self.assertIn('(shore and -1 or math.min(MZ-1,anchor.z+4))', WA)


if __name__ == '__main__':
    unittest.main()
