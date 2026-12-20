import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOR = (ROOT / 'lua' / 'forage.lua').read_text(encoding='utf-8')
FORPY = (ROOT / 'harness' / 'fortress_forage.py').read_text(encoding='utf-8')
BR = (ROOT / 'lua' / 'cavern_breach.lua').read_text(encoding='utf-8')


class CavernLureTest(unittest.TestCase):
    """0.100.276: nothing sends a dwarf out into the shut cavern."""

    def test_no_cavern_shrubs_marked(self):
        part = FOR.split('0.100.276', 1)[1]
        self.assertIn('f.feature_global and p.cavern_shut', part)
        self.assertIn('unmarkPlant', part)
        self.assertIn("'cavern_shut': bool(CAVERN_SHUT)", FORPY)

    def test_cavern_items_forbidden_before_the_wait(self):
        part = BR.split('0.100.276', 1)[1]
        self.assertIn('fl.forbid=true', part)
        self.assertIn('f.feature_global and not f.hidden', part)
        self.assertLess(BR.index('fl.forbid=true'), BR.index("out.status='a citizen is in the cavern'"))


if __name__ == '__main__':
    unittest.main()
