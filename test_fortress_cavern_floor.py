"""0.100.242: the cavern's ground floor is the lowest mostly-dry level; the search grids stay below the lake bed."""
import unittest
from pathlib import Path

import fortress_deep as fd


class CavernFloorTests(unittest.TestCase):
    def test_the_reader_wants_dry_ground_away_from_water(self):
        src = Path(__file__).with_name('cavern.lua').read_text(encoding='utf-8')
        self.assertIn('dry*2>=#list', src)        # Mostly dry, not a lake bed with a few dry tiles.
        self.assertIn('wet_near', src)            # The way in is never beside water.

    def test_grids_stay_below_the_lowest_level_seen(self):
        s = {'delve': {'cavern': {'floor_z': 121, 'levels': {'119': {}, '120': {}, '121': {}}}}}
        self.assertEqual(fd.grid_top(s), 117)
        self.assertIsNone(fd.grid_top({}))


if __name__ == '__main__':
    unittest.main()
