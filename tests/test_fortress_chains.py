import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.307: more production chains by standing work orders."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import fortress_chains as fc

LUA = (Path(__file__).resolve().parent.parent / 'lua' / 'chains.lua').read_text(encoding='utf-8')


class ChainsTest(unittest.TestCase):
    def test_each_order_only_with_ingredients_shop_and_none_waiting(self):
        self.assertIn("if shops.Craftsdwarfs and n>=15 and crafts<keep*2 and not waiting('MakeCrafts',cat) then", LUA)
        self.assertIn("if shops.GlassFurnace and sand>=4 then", LUA)
        self.assertIn("if (shops.Quern or shops.Millstone) and mill>=5 and empty_bags>=3 and not waiting('MillPlants') then", LUA)
        self.assertIn("if not p.act then table.insert(out.queued,kind..' (look only)') return end", LUA)

    def test_dye_milk_cheese_gems(self):   # 0.100.312
        self.assertIn("if shops.Dyers and dye>=1 and undyed>=1 and dyed<keep and not waiting('DyeCloth') then", LUA)
        self.assertIn("queue('milking',{job='MilkCreature'", LUA)
        self.assertIn("queue('cheese',{job='MakeCheese'", LUA)
        self.assertIn('if shops.Jewelers and cut>=10 and best', LUA)
        self.assertIn("material=best,item_category=", LUA)      # 0.100.377: an order without a gem never begins

    def test_step_reports_orders(self):
        events = []
        c = SimpleNamespace(a={'skills': {}}, steward=None, dry_run=False,
                            loop=SimpleNamespace(event=lambda k, **kw: events.append(k), save=lambda: None))
        with mock.patch.object(fc, 'idle', return_value=False), mock.patch.object(fc, 'due', return_value=True), \
                mock.patch.object(fc, 'run', return_value={'queued': ['bone crafts'], 'have': {'bone': 100}}), \
                mock.patch.object(fc, 'clay_zone', return_value=None):
            self.assertEqual(fc.step(c, {'year': 280, 'tick': 1}), 'Work orders: bone crafts.')
        self.assertEqual(events, ['chains_orders'])


class ClayZoneTest(unittest.TestCase):
    def test_clay_pit_marked_once(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock
        c = SimpleNamespace(a={'skills': {}}, steward=MagicMock(), loop=MagicMock(), dry_run=False)
        c.steward._run.return_value = 'CLAYZONE_RESULT:{"made": true, "found": {"x": 96, "y": 86, "z": 150, "w": 1, "h": 1}}'
        memory = {}
        import fortress_rules
        with mock.patch.object(fortress_rules, 'ELEVATION_OFFSET', -129):
            message = fc.clay_zone(c, {'save': 's', 'site': 1}, memory)
        self.assertIn('Elevation 21', message)
        self.assertTrue(memory['clay_zone'])
        c.steward._run.return_value = 'CLAYZONE_RESULT:{"none": true}'
        memory = {}
        self.assertIsNone(fc.clay_zone(c, {'save': 's', 'site': 1}, memory))
        self.assertEqual(memory['clay_zone'], 'none')


if __name__ == '__main__':
    unittest.main()
