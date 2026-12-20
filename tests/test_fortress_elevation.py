import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from unittest import mock

import fortress_ai
import fortress_rules


class ElevationTest(unittest.TestCase):
    """0.100.295: floors are named by the Elevation the player sees (z + region_z - 100)."""

    def test_state_sets_the_offset(self):
        st = fortress_ai.Steward.__new__(fortress_ai.Steward)
        with mock.patch.object(fortress_ai.Steward, '_run', lambda self, *a: '{"save": "s", "site": 1, "region_z": -29}'), \
                mock.patch.object(fortress_rules, 'ELEVATION_OFFSET', None):
            st.state()
            self.assertEqual(fortress_rules.elevation(115), -14)
            self.assertEqual(fortress_rules.level_name(151, 151), 'elevation 22')

    def test_state_query_asks_region_z(self):
        self.assertIn('region_z=dfhack.isMapLoaded() and df.global.world.map.region_z', fortress_ai.STATE)


if __name__ == '__main__':
    unittest.main()
