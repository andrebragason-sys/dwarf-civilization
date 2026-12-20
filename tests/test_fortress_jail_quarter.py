import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_justice as J


def skills(quarter=True):
    rooms = {'gate': {'z': 151}, 'quarter_top': 145}
    if quarter:
        rooms['quarter'] = {'levels': [{}] * 6}
    return {'rooms': rooms, 'quarry': {'plan': {'quarry_z': 145, 'mine_z': 139}},
            'delve': {'cavern': {'floor_z': 121}}}


class JailQuarterTest(unittest.TestCase):
    def test_quarter_levels_cover_quarter_and_mine_top(self):
        self.assertEqual(J.quarter_levels(skills()), set(range(139, 146)))

    def test_no_quarter_no_levels_taken(self):
        self.assertEqual(J.quarter_levels(skills(quarter=False)), set())

    def test_jail_levels_skip_the_quarter(self):
        zs = J.jail_levels(skills())
        self.assertTrue(zs)
        self.assertFalse(set(zs) & set(range(139, 146)))
        self.assertEqual(zs[0], 138)

    def test_without_quarter_the_old_range_stands(self):
        self.assertEqual(J.jail_levels(skills(quarter=False))[0], 145)


if __name__ == '__main__':
    unittest.main()
