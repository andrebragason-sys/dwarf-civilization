import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from unittest import mock

import fortress_deep as fd

QUARRY = {'start': {'x': 100, 'y': 80, 'z': 141}, 'quarry_z': 137}


class DeepTests(unittest.TestCase):
    def test_first_shaft_starts_on_the_last_sound_level_beyond_the_old_gallery(self):
        rooms = fd.layout({}, {}, QUARRY, 15)
        tunnel = rooms['deepA0']['tiles']
        self.assertTrue(all(t['z'] == 123 for t in tunnel))
        self.assertEqual((tunnel[-1]['x'], tunnel[-1]['y']), (152, 120))
        first = rooms['deepA1']['tiles']
        self.assertEqual(first[0]['dig'], 'DownStair')
        self.assertEqual(first[1]['z'], 122)
        self.assertTrue(rooms['deepA1']['mine'])

    def test_a_breach_moves_the_shaft_further_off_from_its_deepest_sound_level(self):
        skills = {}
        records = {'deepA4': {'status': 'breached'}}
        new = fd.advance(skills, records, QUARRY, 15)
        self.assertEqual(new['letter'], 'B')
        self.assertEqual(new['origin'], {'x': 152, 'y': 120, 'z': 120})
        self.assertEqual(new['depth_before'], 3)
        self.assertIn('deepB0', fd.layout(skills, records, QUARRY, 15))
        self.assertIsNone(fd.advance(skills, records, QUARRY, 15))  # B has not met anything yet.

    def test_entrance_opens_only_for_slayers_in_peace(self):
        skills = {'institutions': {'last': {'residents': {'by_reason': {'make_a_living_as_a_warrior': 1}}}}}
        with mock.patch.object(fd, 'CAVERN_SHUT', False):
            self.assertTrue(fd.entrance_open(skills))
        with mock.patch.object(fd, 'CAVERN_SHUT', True):
            self.assertFalse(fd.entrance_open(skills))  # 0.100.259: shut whoever lives here, while CAVERN_SHUT
        skills['defence'] = {'status': 'under_threat'}
        self.assertFalse(fd.entrance_open(skills))
        self.assertFalse(fd.entrance_open({}))

    def test_shaft_names(self):
        self.assertTrue(fd.is_shaft('deepA12'))
        self.assertFalse(fd.is_shaft('deep_hall'))


if __name__ == '__main__':
    unittest.main()
