import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import types
import unittest
from pathlib import Path

import fortress_metal as M

ROOT = Path(__file__).resolve().parent.parent


def controller(iron, bronze, members=10):
    metal = {'fuel': 30, 'iron_bars': iron, 'ores': {}, 'kit': {k: 0 for k, _ in M.KIT}, 'bars': {'BRONZE': bronze, 'COPPER': 900, 'TIN': 60},
             'rough_gems': 0, 'picks': 99, 'miners': 3}
    return types.SimpleNamespace(a={'skills': {'rooms': {'rooms': {'deep_hall': {'status': 'done'}}},
                                               'supply': {'metal': metal, 'jobs': {}},
                                               'defence': {'squad': {'members': members}}}})


class BronzeKitTest(unittest.TestCase):
    def test_bronze_when_iron_is_out(self):
        w = M.wants(controller(0, 23), {'citizens': 100, 'logs': 0})
        self.assertTrue(any(k.startswith('bronze_') for k in w), w)
        self.assertFalse(any(k.startswith('iron_') and k != 'iron_pick' for k in w))

    def test_iron_first_when_there_is_iron(self):
        w = M.wants(controller(60, 23), {'citizens': 100, 'logs': 0})
        self.assertIn('iron_battle_axe', w)

    def test_uniforms_take_any_metal(self):
        d = (ROOT / 'lua' / 'defence.lua').read_text(encoding='utf-8')
        self.assertIn('df.entity_material_category.Armor', d)
        self.assertIn('uniforms_widened', d)
        self.assertIn("RECIPES['bronze'..name:sub(5)]", (ROOT / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
