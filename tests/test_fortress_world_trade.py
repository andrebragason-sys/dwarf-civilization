import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_skills as fs
import fortress_variety as fv


class WorldTradeTest(unittest.TestCase):
    def test_trade_stance_sets_the_margin(self):
        self.assertEqual(fs.TRADE_MARGIN['generous'], 1.3)
        self.assertLess(fs.TRADE_MARGIN['hard'], fs.TRADE_MARGIN['fair'])
        src = open(fs.__file__, encoding='utf-8').read()
        self.assertIn("step('select', margin=TRADE_MARGIN.get(stance, 1.15))", src)

    def test_crafts_export_raises_crafts(self):
        self.assertEqual(fv.stock_scale({'world': {'choices': {'exports': 'crafts'}}}, 'crafts'), 1.25)
        self.assertEqual(fv.stock_scale({}, 'crafts'), 1.0)


if __name__ == '__main__':
    unittest.main()
