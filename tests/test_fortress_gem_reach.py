import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.238: rough gems are cut only when a jeweler can walk to them."""
import unittest
from pathlib import Path


class GemReachTests(unittest.TestCase):
    def test_cutting_jobs_only_for_reachable_gems(self):
        src = (Path(__file__).resolve().parent.parent / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8')
        block = src[src.index('local function reachable_gem'):src.index('RECIPES.cut_gems')]
        self.assertIn('W.Jewelers', src[src.index('local jewel_group'):src.index('local function reachable_gem')])
        self.assertEqual(block.count('and reachable_gem(i)'), 2)   # Both the gem chosen and the count of its kind.


if __name__ == '__main__':
    unittest.main()
