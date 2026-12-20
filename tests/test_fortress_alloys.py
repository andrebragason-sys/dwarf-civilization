import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import types
import unittest

import fortress_metal as M


def controller(bars, fuel=24, ores=None):
    metal = {'fuel': fuel, 'iron_bars': 30, 'ores': ores or {}, 'kit': {}, 'bars': bars, 'rough_gems': 0}
    return types.SimpleNamespace(a={'skills': {'rooms': {'rooms': {'deep_hall': {'status': 'done'}}},
                                               'supply': {'metal': metal, 'jobs': {}}, 'defence': {}}})


class AlloyTest(unittest.TestCase):
    def test_bronze_and_brass_from_spare_bars(self):
        w = M.wants(controller({'COPPER': 1522, 'TIN': 76, 'ZINC': 24}), {'citizens': 0, 'logs': 0})
        self.assertEqual(w.get('alloy_bronze'), 1)
        self.assertEqual(w.get('alloy_brass'), 1)

    def test_kept_alloy_is_not_made(self):
        w = M.wants(controller({'COPPER': 1522, 'TIN': 76, 'ZINC': 24, 'BRONZE': 20}), {'citizens': 0, 'logs': 0})
        self.assertNotIn('alloy_bronze', w)

    def test_short_parts_or_fuel_make_none(self):
        self.assertNotIn('alloy_brass', M.wants(controller({'COPPER': 100, 'ZINC': 3}), {'citizens': 0, 'logs': 0}))
        self.assertNotIn('alloy_bronze', M.wants(controller({'COPPER': 100, 'TIN': 50}, fuel=3), {'citizens': 0, 'logs': 0}))

    def test_recipes_and_fuel_in_the_lua(self):
        src = open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', 'lua', 'direct_jobs.lua'), encoding='utf-8').read()
        self.assertIn("reaction='BRONZE_MAKING2'", src)
        self.assertIn('reaction.flags.FUEL', src)


if __name__ == '__main__':
    unittest.main()
