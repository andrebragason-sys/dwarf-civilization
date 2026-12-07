import unittest

import fortress_staff as fs


class StaffTests(unittest.TestCase):
    def test_places_grow_with_the_fort(self):
        small, big = fs.wanted(60), fs.wanted(130)
        self.assertEqual(small['INN_TAVERN'], {'TAVERN_KEEPER': 1, 'PERFORMER': 2})
        self.assertEqual(big['INN_TAVERN']['PERFORMER'], 3)
        self.assertNotIn('TEMPLE', big)  # Priests come with the gods' own orders.


if __name__ == '__main__':
    unittest.main()
