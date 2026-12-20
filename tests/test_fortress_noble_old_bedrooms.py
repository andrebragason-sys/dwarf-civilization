import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

import fortress_housing as fh

ROOT = Path(__file__).resolve().parent.parent
HL = (ROOT / 'lua' / 'housing.lua').read_text(encoding='utf-8')


class NobleOldBedroomsTest(unittest.TestCase):
    """0.100.283: once a dwarf's largest bedroom has a bed, the other bedrooms they own are freed."""

    def test_lua_keeps_the_largest_furnished_room(self):
        part = HL.split('0.100.283', 1)[1].split('local function spouse_owns', 1)[0]
        self.assertIn('table.sort(l,function(a,b) return area(a)>area(b) end)', part)
        self.assertIn('if has_bed(l[1]) then', part)
        self.assertIn('set_owner(l[i],nil)', part)
        self.assertLess(HL.index('0.100.283'), HL.index('local function spouse_owns'))

    def test_described(self):
        text = fh.describe({'released': ['Ÿonali, mayor left a bedroom at 77,90,145']})
        self.assertIn('1 old bedroom given up by nobles in their new suites', text)


if __name__ == '__main__':
    unittest.main()
