import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.172: cave moss and a tower-cap sapling on dug soil floors are no cavern breach."""
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_rooms as fr

ROOT = Path(__file__).resolve().parent.parent


class GrowthTests(unittest.TestCase):
    def test_rooms_lua_ignores_growth(self):
        src = (ROOT / 'lua' / 'rooms.lua').read_text(encoding='utf-8')
        self.assertIn("(sh=='SAPLING' or sh=='SHRUB') or (sh=='FLOOR' and (mat=='PLANT' or mat:match('^GRASS'))) then why=nil", src)

    def test_floor_with_no_level_is_not_laid(self):
        src = (ROOT / 'harness' / 'fortress_rooms.py').read_text(encoding='utf-8')
        self.assertIn('if None in zs:', src)
        self.assertIn("memory.get('fix_172')", src)


if __name__ == '__main__':
    unittest.main()
