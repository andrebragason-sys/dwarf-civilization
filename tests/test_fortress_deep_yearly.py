import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.231: the shafts always go deeper: no cap of eight attempts, a new attempt from the deepest sound level of any
shaft, a sound shaft goes on from its foot, and a year without a deeper level begins a new one."""
import unittest

import fortress_deep as fd
import fortress_delve as delve

QUARRY = {'start': {'x': 100, 'y': 80, 'z': 141}, 'quarry_z': 137}


def brassvessels():
    """Eight attempts spent; D sound twenty levels down past hot rock at D1-D3; H met open ground at its tunnel."""
    atts = [{'letter': l, 'origin': {'x': 119, 'y': 35, 'z': 124}, 'offset': i, 'depth_before': 0}
            for i, l in enumerate('ABCDEFGH')]
    atts[7] = {'letter': 'H', 'origin': {'x': 159, 'y': 91, 'z': 122}, 'offset': 7, 'depth_before': 2}
    records = {'deepD%d' % k: {'status': 'done'} for k in range(4, 21)}
    records.update({'deepD%d' % k: {'status': 'breached'} for k in (1, 2, 3)})
    records.update({'deepH%d' % k: {'status': 'breached'} for k in range(0, 23)})
    return {'rooms': {'deep': {'attempts': atts}}, 'quarry': {'plan': QUARRY}}, records


class YearlyDescentTests(unittest.TestCase):
    def test_spent_attempts_go_on_from_the_deepest_sound_level(self):
        skills, records = brassvessels()
        self.assertEqual(fd.deepest_point(skills, records)['z'], 104)
        new = fd.advance(skills, records, QUARRY, 8)
        self.assertEqual(new['letter'], 'I')
        self.assertEqual(new['origin'], {'x': 95, 'y': 35, 'z': 104})
        self.assertEqual(new['depth_before'], 20)
        self.assertIsNone(fd.advance(skills, records, QUARRY, 8))   # I has met nothing yet.

    def test_a_sound_shaft_goes_on_from_its_foot(self):
        skills = {'rooms': {'deep': {'attempts': [fd.start({}, {}, QUARRY, 15)]}}}
        records = {'deepA%d' % k: {'status': 'done'} for k in range(0, fd.DEPTH + 1)}
        new = fd.advance(skills, records, QUARRY, 15)
        self.assertEqual(new['letter'], 'B')
        self.assertEqual(new['origin']['z'], 123 - fd.DEPTH)
        self.assertEqual(new['depth_before'], fd.DEPTH)

    def test_twenty_six_attempts(self):
        self.assertEqual(len(fd.LETTERS), 26)
        self.assertTrue(fd.is_shaft('deepZ30'))

    def test_a_year_without_a_deeper_level_begins_a_new_shaft(self):
        skills, records = brassvessels()
        self.assertIsNone(delve.yearly_check(skills, records, QUARRY, 104, 1000))   # Noted.
        self.assertIsNone(delve.yearly_check(skills, records, QUARRY, 104, 1000 + delve.YEAR - 1))
        done = delve.yearly_check(skills, records, QUARRY, 104, 1000 + delve.YEAR)
        self.assertEqual(done['letter'], 'I')
        self.assertLessEqual(skills['delve']['floor_z'], 102)
        self.assertIsNone(delve.yearly_check(skills, records, QUARRY, 104, 1000 + delve.YEAR + 10))   # Once a year.
        self.assertIsNone(delve.yearly_check(skills, records, QUARRY, 103, 1000 + delve.YEAR + 20))   # Deeper: noted.
        self.assertEqual(skills['delve']['progress']['z'], 103)

    def test_a_breach_judged_again_on_the_same_stair_keeps_the_shafts(self):
        skills, records = brassvessels()
        skills['rooms']['deep']['basis'] = [16, 119, 35]
        skills['quarry']['plan'] = dict(QUARRY, start={'x': 119, 'y': 35, 'z': 141})
        self.assertEqual(fd.refresh(skills, records, skills['quarry']['plan'], 8), [])
        self.assertEqual(len(fd.attempts(skills)), 8)
        self.assertEqual(skills['rooms']['deep']['basis'], [8, 119, 35])
        skills['rooms']['deep']['basis'] = [8, 95, 86]   # Another stair: begun again.
        self.assertTrue(fd.refresh(skills, records, skills['quarry']['plan'], 8))


if __name__ == '__main__':
    unittest.main()
