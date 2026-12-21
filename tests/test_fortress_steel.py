import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.311: the steel chain: pig iron and steel at the smelter, and the kit forged in steel first."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DJ = (ROOT / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8')
MET = (ROOT / 'harness' / 'fortress_metal.py').read_text(encoding='utf-8')


class SteelTest(unittest.TestCase):
    def test_recipes(self):
        self.assertIn("RECIPES.pig_iron={furnace='Smelter',reaction='PIG_IRON_MAKING',max=1}", DJ)
        self.assertIn("RECIPES.steel={furnace='Smelter',reaction='STEEL_MAKING',max=1}", DJ)
        self.assertIn("RECIPES['steel'..name:sub(5)]", DJ)
        self.assertIn("if c.value=='FLUX' then metal.flux=metal.flux+1", DJ)

    def test_wanted_from_spare_iron_and_flux(self):
        self.assertIn("(metal.get('flux') or 0) >= 1 and bars_of.get('STEEL', 0) < ALLOY_KEPT and iron_spare >= 2", MET)
        self.assertIn("want['steel'] = 1", MET)
        self.assertIn("want['pig_iron'] = 1", MET)

    def test_kit_in_steel_before_bronze(self):
        self.assertLess(MET.index("want['steel' + name[4:]] = afford"), MET.index("want[bronze_name(name)] = afford"))


if __name__ == '__main__':
    unittest.main()
