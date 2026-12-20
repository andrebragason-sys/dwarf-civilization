import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_stocks as st

ROOT = Path(__file__).resolve().parent.parent
SUP = (ROOT / 'lua' / 'supply.lua').read_text(encoding='utf-8')
DJ = (ROOT / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8')


class PlasterTest(unittest.TestCase):
    """0.100.278: plaster powder for casts from gypsum at the kiln."""

    def test_stock_entry(self):
        entry = [s for s in st.STOCKS if s['key'] == 'plaster'][0]
        self.assertEqual(entry['recipe'], 'plaster')
        self.assertEqual(entry['when'], 'gypsum')
        self.assertIn('plaster', st.NO_FLOOR)
        self.assertEqual(st.SHOPS['plaster'], 'kiln')

    def test_needs_gypsum_and_an_empty_bag(self):
        c = SimpleNamespace(a={'skills': {}})
        self.assertFalse(st.conditions(c, {'free': {'gypsum_boulders': 0, 'empty_bags': 3}})['gypsum'])
        self.assertFalse(st.conditions(c, {'free': {'gypsum_boulders': 2, 'empty_bags': 0}})['gypsum'])
        self.assertTrue(st.conditions(c, {'free': {'gypsum_boulders': 2, 'empty_bags': 1}})['gypsum'])

    def test_lua_parts(self):
        self.assertIn("cls=='plaster'", SUP)
        self.assertIn("c.value=='GYPSUM'", SUP)
        self.assertIn("RECIPES.plaster={furnace='Kiln',reaction='MAKE_PLASTER_POWDER'", DJ)


if __name__ == '__main__':
    unittest.main()
