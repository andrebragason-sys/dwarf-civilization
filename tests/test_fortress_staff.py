import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_staff as fs


class StaffTests(unittest.TestCase):
    def test_places_grow_with_the_fort(self):
        small, big = fs.wanted(60), fs.wanted(130)
        self.assertEqual(small['INN_TAVERN'], {'TAVERN_KEEPER': 1, 'PERFORMER': 2})
        self.assertEqual(big['INN_TAVERN']['PERFORMER'], 3)
        self.assertEqual(big['TEMPLE'], {'PERFORMER': 2})  # 0.100.174: performers for worship; priests come with the gods' orders.


if __name__ == '__main__':
    unittest.main()
