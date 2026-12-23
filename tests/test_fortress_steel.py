import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.311: the steel chain: pig iron and steel at the smelter, and the kit forged in steel first."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DJ = (ROOT / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8')
MET = (ROOT / 'harness' / 'fortress_metal.py').read_text(encoding='utf-8')


class SteelTest(unittest.TestCase):
    def test_recipes(self):
        self.assertIn("RECIPES.pig_iron={furnace='Smelter',reaction='PIG_IRON_MAKING',max=3}", DJ)
        self.assertIn("RECIPES.steel={furnace='Smelter',reaction='STEEL_MAKING',max=3}", DJ)
        self.assertIn("RECIPES['steel'..name:sub(5)]", DJ)
        self.assertIn("if c.value=='FLUX' then metal.flux=metal.flux+1", DJ)

    def test_wanted_from_spare_iron_and_flux(self):
        self.assertIn("(metal.get('flux') or 0) >= 1 and bars_of.get('STEEL', 0) < ALLOY_KEPT and iron_spare >= 2", MET)
        self.assertIn("want['steel'] = 1", MET)
        self.assertIn("want['pig_iron'] = 1", MET)

    def test_kit_in_steel_before_bronze(self):
        self.assertLess(MET.index("want['steel' + name[4:]] = afford"), MET.index("want[bronze_name(name)] = afford"))

    def wants(self, **metal):
        import fortress_metal as fm
        from types import SimpleNamespace
        base = {'ores': {}, 'fuel': 25, 'iron_bars': 26, 'bars': {'IRON': 26}, 'flux': 0, 'picks': 99, 'miners': 5, 'rough_gems': 0}
        c = SimpleNamespace(a={'skills': {'rooms': {'rooms': {'deep_hall': {'status': 'done'}}}, 'supply': {'metal': dict(base, **metal), 'jobs': {}}}})
        from unittest.mock import patch
        with patch.object(fm, 'kit_missing', return_value=[('iron_battle_axe', 1, 40)]), patch.object(fm, 'members', return_value=40):
            return fm.wants(c, {'citizens': 176, 'logs': 500})

    def test_steel_comes_before_the_iron_kit(self):
        self.assertNotIn('pig_iron', self.wants())                                   # no flux, no steel
        self.assertEqual(self.wants(flux=5).get('pig_iron'), 1)
        got = self.wants(flux=5, bars={'IRON': 26, 'PIG_IRON': 1})
        self.assertEqual((got.get('steel'), got.get('pig_iron')), (1, None))
        self.assertNotIn('iron_battle_axe', self.wants(flux=5, iron_bars=2, bars={'IRON': 2}))   # the last two bars are the smelter's

    def test_a_whole_kit_in_iron_is_followed_by_one_in_steel(self):
        """0.100.448."""
        import fortress_metal as fm
        from types import SimpleNamespace
        from unittest.mock import patch
        def wants(metal):
            c = SimpleNamespace(a={'skills': {'rooms': {'rooms': {'deep_hall': {'status': 'done'}}}, 'supply': {'metal': metal, 'jobs': {}}}})
            with patch.object(fm, 'kit_missing', return_value=[]), patch.object(fm, 'members', return_value=30):
                return fm.wants(c, {'citizens': 100, 'logs': 500})
        metal = {'ores': {'MAGNETITE': 46, 'HEMATITE': 34}, 'fuel': 63, 'iron_bars': 39, 'bars': {'IRON': 39, 'STEEL': 23, 'PIG_IRON': 1}, 'flux': 90,
                 'picks': 99, 'miners': 5, 'rough_gems': 0, 'kit_steel': {}}
        got = wants(metal)
        self.assertEqual((got['steel_battle_axe'], got['steel'], got['pig_iron'], got['smelt_MAGNETITE'], got['smelt_HEMATITE']), (3, 1, 3, 2, 2))
        full = {n: 60 for n, _ in fm.KIT}
        self.assertFalse([k for k in wants(dict(metal, kit_steel=full)) if k.startswith('steel_')])
        self.assertEqual(fm.steel_missing({'kit_steel': dict(full, iron_gauntlets=31)}, 30), [('iron_gauntlets', 1, 15)])
        busy = lambda jobs: {'skills': {'rooms': {'rooms': {'deep_hall': {'status': 'done'}}}, 'supply': {'metal': dict(metal, bars={'STEEL': 4}), 'jobs': jobs}}}
        with patch.object(fm, 'kit_missing', return_value=[]), patch.object(fm, 'members', return_value=30):       # 0.100.451
            got = fm.wants(SimpleNamespace(a=busy({'steel_battle_axe': 4})), {'citizens': 100, 'logs': 500})
        self.assertNotIn('steel_battle_axe', got)                                       # the four bars are spoken for
        self.assertEqual(fm.steel_missing({}, 30), [])                                  # not counted yet: nothing is asked for

    def test_volunteers_drill_with_iron(self):
        """0.100.456: they took each new steel axe as it was forged, and six soldiers stood without one."""
        import fortress_metal as fm
        from types import SimpleNamespace
        from unittest.mock import patch
        metal = {'ores': {}, 'fuel': 30, 'iron_bars': 116, 'bars': {'IRON': 116}, 'flux': 0, 'picks': 99, 'miners': 5, 'rough_gems': 0, 'kit_steel': {}}
        def wants(short):
            c = SimpleNamespace(a={'skills': {'rooms': {'rooms': {'deep_hall': {'status': 'done'}}}, 'supply': {'metal': metal, 'jobs': {}},
                                              'defence': {'last': {'volunteers': {'iron_short': short}}}}})
            with patch.object(fm, 'kit_missing', return_value=[]), patch.object(fm, 'members', return_value=30):
                return fm.wants(c, {'citizens': 100, 'logs': 500})
        self.assertEqual(wants(15).get('iron_battle_axe'), 6)
        self.assertNotIn('iron_battle_axe', wants(0))
        lua = (ROOT / 'lua' / 'defence.lua').read_text(encoding='utf-8')
        self.assertIn('n>=(men+(ordered and 0 or 2))*each', lua)
        self.assertIn('not u and not promised[it.id]', lua)        # 0.100.457

    def test_silk_is_kept_for_strange_moods(self):
        import fortress_trade as ft
        self.assertEqual(ft.targets(100)['silk']['want'], 10)
        self.assertIn("return 'silk'", (ROOT / 'lua' / 'trade_needs.lua').read_text(encoding='utf-8'))
        self.assertIn('silk={', (ROOT / 'lua' / 'liaison.lua').read_text(encoding='utf-8'))

    def test_the_next_quarry_goes_into_flux_rock(self):
        lua = (ROOT / 'lua' / 'stonestore.lua').read_text(encoding='utf-8')
        self.assertLess(lua.index('out.flux<p.flux_below'), lua.index('if p.quarry_below and not out.quarry'))
        import fortress_stonestore as fs
        self.assertIn('flux_below', Path(fs.__file__).read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
