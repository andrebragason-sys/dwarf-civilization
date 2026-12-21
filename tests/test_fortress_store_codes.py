"""Every storeroom pile code is a real category (0.100.344): quickfort's 'c' is a custom pile that takes nothing."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest

from fortress_city import STORES

CATEGORIES = set('afunyrsewbhlzSgpd')   # quickfort stockpile keys with items of their own ('c' is custom: none)


class StoreCodes(unittest.TestCase):
    def test_every_store_takes_something(self):
        codes = [c for pair in STORES for c in pair]
        self.assertTrue(set(codes) <= CATEGORIES, codes)

    def test_furniture_has_a_home(self):
        self.assertIn('u', [c for pair in STORES for c in pair])


if __name__ == '__main__':
    unittest.main()
