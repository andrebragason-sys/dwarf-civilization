import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_brawl as fb


class BrawlTest(unittest.TestCase):
    def test_told_once_per_fight(self):
        told = []
        b = [{'id': 7, 'citizens': 3, 'people': ['Urist, Miner', 'Kol, Farmer'], 'where': {'z': 137}}]
        lines = fb.tell(b, told)
        self.assertEqual(lines, ['a fight among 3 of ours (Urist, Kol) on level 137'])
        self.assertEqual(fb.tell(b, told), [])


if __name__ == '__main__':
    unittest.main()
