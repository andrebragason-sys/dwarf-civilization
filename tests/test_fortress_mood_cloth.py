import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.315: a mood's cloth demands are matched by material (the game's suitability test refused every cloth)."""
import unittest
from pathlib import Path

SM = (Path(__file__).resolve().parent.parent / 'lua' / 'strangemood.lua').read_text(encoding='utf-8')


class MoodClothTest(unittest.TestCase):
    def test_cloth_matched_by_material(self):
        self.assertIn('local function cloth_ok(ji,i,it)', SM)
        self.assertIn('if ji.flags2.silk then return fl.SILK==true end', SM)
        self.assertIn("if ji.flags2.yarn then return fl.YARN==true or (m:getToken() or ''):find(':HAIR$')~=nil end", SM)
        self.assertIn('or cloth_ok(ji,i,it)) then', SM)
        self.assertLess(SM.index('local function cloth_ok'), SM.index('or cloth_ok(ji,i,it)) then'))


if __name__ == '__main__':
    unittest.main()
