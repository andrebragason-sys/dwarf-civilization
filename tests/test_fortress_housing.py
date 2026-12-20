import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_housing as fh


class HousingTests(unittest.TestCase):
    def test_describe(self):
        text = fh.describe({'freed': ['A, x', 'B, y'], 'given': ['Urist McDwarf "Toolbolts", Miner'], 'without': 3})
        self.assertIn('2 bedrooms of the dead and departed freed', text)
        self.assertIn('Urist McDwarf', text)
        self.assertIn('2 still wait', text)

    def test_quiet_when_nothing_changes(self):
        self.assertIsNone(fh.describe({'freed': [], 'given': [], 'without': 0}))


if __name__ == '__main__':
    unittest.main()
