import unittest

import fortress_hunt as hunt


class HuntTests(unittest.TestCase):
    def test_hunters_follow_the_fort_and_the_crossbows(self):
        self.assertEqual(hunt.wanted(78, 2), 2)
        self.assertEqual(hunt.wanted(78, 1), 1)
        self.assertEqual(hunt.wanted(20, 2), 1)
        self.assertEqual(hunt.wanted(150, 10), 5)
        self.assertEqual(hunt.wanted(78, 0), 0)
        self.assertEqual(hunt.wanted(5, 2), 0)


if __name__ == '__main__':
    unittest.main()
