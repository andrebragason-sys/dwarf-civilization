import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DJ = (ROOT / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8')


class ClothBudgetTest(unittest.TestCase):
    """0.100.282: the clothier's jobs together take no more cloth than is spare."""

    def test_shared_budget(self):
        part = DJ.split('0.100.282: all the clothier', 1)[1].split('end\n  end', 1)[0]
        self.assertIn('out.cloth_spare.plant', part)
        self.assertIn('out.cloth_spare.silk', part)
        self.assertIn('flex_budget-(out.jobs[fname] or 0)', part)
        self.assertIn('add=math.min(add,flex_budget)', part)
        self.assertIn('local flex_budget', DJ)


if __name__ == '__main__':
    unittest.main()
