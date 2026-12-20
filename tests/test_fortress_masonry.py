import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
import fortress_masonry as fm


class MasonsWantedTest(unittest.TestCase):
    def test_one_per_42_from_the_43rd(self):
        self.assertEqual(fm.masons_wanted(42), 0)
        self.assertEqual(fm.masons_wanted(43), 1)
        self.assertEqual(fm.masons_wanted(83), 1)
        self.assertEqual(fm.masons_wanted(84), 1)
        self.assertEqual(fm.masons_wanted(85), 2)
        self.assertEqual(fm.masons_wanted(137), 3)
        self.assertEqual(fm.masons_wanted(None), 0)


if __name__ == '__main__':
    unittest.main()
