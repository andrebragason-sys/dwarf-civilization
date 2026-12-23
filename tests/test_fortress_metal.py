import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from types import SimpleNamespace

from fortress_metal import kit_complete, wants


def controller(metal, members=3):
    return SimpleNamespace(a={'skills': {'rooms': {'rooms': {'deep_hall': {'status': 'done'}}},
                                         'supply': {'metal': metal}, 'defence': {'squad': {'members': members}}}})


class MetalTests(unittest.TestCase):
    def test_only_what_nobody_wears_or_can_pick_up_is_forged(self):
        from fortress_metal import kit_missing
        names = ('iron_battle_axe', 'iron_shield', 'iron_helm', 'iron_mail_shirt', 'iron_breastplate', 'iron_greaves',
                 'iron_gauntlets', 'iron_high_boots')
        worn = {'kit_lacking': dict({n: 0 for n in names}, iron_helm=3, iron_gauntlets=2, iron_shield=1),
                'kit_free': dict({n: 0 for n in names}, iron_helm=1, iron_gauntlets=2, iron_shield=1)}
        worn['kit_free'] = {n: worn['kit_free'][n] + 10 for n in names}   # Ten spare of each already in store.
        missing = {name: count for name, _, count in kit_missing({'kit': {}}, 10, worn)}
        self.assertEqual(missing, {'iron_helm': 2, 'iron_gauntlets': 1})   # A free pair covers one dwarf's hands.
        # 0.100.129: pieces forged since the season's count come off: 99 helms in store for ten soldiers, none forged.
        missing = {name: count for name, _, count in kit_missing({'kit': {n: 99 for n in names}}, 10, worn)}
        self.assertEqual(missing, {})
        worn['kit_free'] = dict(worn['kit_free'], iron_shield=1, iron_high_boots=4)   # The reserve runs low.
        missing = {name: count for name, _, count in kit_missing({'kit': {}}, 10, worn)}
        self.assertEqual((missing['iron_shield'], missing['iron_high_boots']), (10, 3))   # Back to ten spare (pairs: 6 items).
        c = controller({'ores': {'MAGNETITE': 15}, 'fuel': 8, 'iron_bars': 6, 'kit': {}, 'picks': 9})
        c.a['skills']['defence']['kit'] = dict(worn, kit_free={n: 10 for n in names} | {'iron_helm': 11, 'iron_gauntlets': 12})
        want = wants(c, {'logs': 200, 'citizens': 30})
        self.assertEqual((want.get('iron_helm'), want.get('iron_gauntlets')), (2, 1))

    def test_picks_follow_the_dwarves(self):
        from fortress_metal import miners_wanted
        self.assertEqual((miners_wanted(20), miners_wanted(80)), (3, 6))
        kit = {n: 3 for n in ('iron_battle_axe', 'iron_shield', 'iron_helm', 'iron_mail_shirt', 'iron_breastplate',
                              'iron_greaves')}
        kit.update(iron_gauntlets=6, iron_high_boots=6)
        metal = {'ores': {'MAGNETITE': 15}, 'fuel': 8, 'iron_bars': 5, 'kit': kit, 'picks': 3}
        want = wants(controller(metal), {'logs': 200, 'citizens': 80})
        self.assertEqual(want['iron_pick'], 3)  # Three more wanted, up to three forgings at a time.
        c = controller(metal)
        c.a['skills']['supply']['jobs'] = {'iron_pick': 3}  # Already in the forge: not again.
        self.assertNotIn('iron_pick', wants(c, {'logs': 200, 'citizens': 80}))
        self.assertNotIn('iron_pick', wants(controller(dict(metal, picks=None)), {'logs': 200, 'citizens': 80}))

    def test_fuel_comes_first(self):
        want = wants(controller({'ores': {'MAGNETITE': 15}, 'fuel': 0, 'iron_bars': 0, 'kit': {}}), {'logs': 200})
        self.assertEqual(want, {'charcoal': 10})  # Plenty of logs: ten, over the wood furnaces.

    def test_iron_is_smelted_and_the_kit_forged_in_order(self):
        metal = {'ores': {'MAGNETITE': 15, 'NATIVE_PLATINUM': 7}, 'fuel': 8, 'iron_bars': 3, 'kit': {}}
        want = wants(controller(metal), {'logs': 200})
        self.assertEqual(want['smelt_MAGNETITE'], 2)
        self.assertNotIn('smelt_NATIVE_PLATINUM', want)        # Iron first while the kit is short.
        self.assertEqual(want['iron_battle_axe'], 3)            # Three bars, three axes (three forges)...
        self.assertNotIn('iron_shield', want)                   # ...and nothing left for a shield.
        self.assertNotIn('iron_breastplate', want)

    def test_complete_kit_and_gems(self):
        kit = {n: 3 for n in ('iron_battle_axe', 'iron_shield', 'iron_helm', 'iron_mail_shirt', 'iron_breastplate',
                              'iron_greaves')}
        kit.update(iron_gauntlets=6, iron_high_boots=6)  # Pairs: two items a dwarf.
        c = controller({'ores': {'NATIVE_PLATINUM': 7}, 'fuel': 5, 'iron_bars': 0, 'kit': kit, 'rough_gems': 14})  # 0.100.438: ten are kept uncut, four may be cut (three a pass).
        self.assertTrue(kit_complete(c))
        want = wants(c, {'logs': 200})
        self.assertEqual(want, {'charcoal': 10, 'smelt_NATIVE_PLATINUM': 1, 'cut_gems': 3})

    def test_five_rough_gems_kept_uncut(self):
        kit = {n: 3 for n in ('iron_battle_axe', 'iron_shield', 'iron_helm', 'iron_mail_shirt', 'iron_breastplate',
                              'iron_greaves')}
        kit.update(iron_gauntlets=6, iron_high_boots=6)
        c = controller({'ores': {}, 'fuel': 5, 'iron_bars': 0, 'kit': kit, 'rough_gems': 5})
        self.assertNotIn('cut_gems', wants(c, {'logs': 200}))
        more = controller({'ores': {}, 'fuel': 5, 'iron_bars': 0, 'kit': kit, 'rough_gems': 20})
        self.assertEqual(wants(more, {'logs': 200}).get('cut_gems'), 3)
        more.a['skills']['strangemood'] = {'wants_gems': True}      # 0.100.438: none while a mood waits for one
        self.assertNotIn('cut_gems', wants(more, {'logs': 200}))

    def test_jobs_never_outrun_the_fuel(self):
        metal = {'ores': {'MAGNETITE': 15}, 'fuel': 3, 'iron_bars': 20, 'kit': {}}
        want = wants(controller(metal), {'logs': 200})
        burning = sum(v for k, v in want.items() if k != 'charcoal')
        self.assertEqual(burning, 3)
        # 0.100.129: the uniform is ordered once every member has a weapon; the rest is worn as it is made.
        c = controller({'kit': {'iron_battle_axe': 0}})
        self.assertFalse(kit_complete(c))
        squad = c.a['skills']['defence'].get('squad', {}).get('members', 0)
        self.assertEqual(kit_complete(controller({'kit': {'iron_battle_axe': max(squad, 1)}})), squad > 0)

    def test_coal_is_made_into_coke(self):
        """0.100.446."""
        lua = (_pl.Path(__file__).resolve().parent.parent / 'lua' / 'masonry.lua').read_text(encoding='utf-8')
        self.assertIn("ino.id=='COAL_BITUMINOUS' or ino.id=='LIGNITE' then return false", lua)
        c = controller({'coal_bituminous': 2, 'coal_lignite': 9, 'fuel': 4, 'iron_bars': 0, 'ores': {}, 'kit': {}})
        want = wants(c, {'citizens': 20, 'logs': 0})
        self.assertEqual((want.get('coke_bituminous'), want.get('coke_lignite')), (2, 2))       # never more than there is fuel to start with
        c = controller({'coal_bituminous': 2, 'fuel': 500, 'iron_bars': 0, 'ores': {}, 'kit': {}})
        self.assertNotIn('coke_bituminous', wants(c, {'citizens': 20, 'logs': 0}))

    def test_nothing_before_the_stone_quarter(self):
        self.assertEqual(wants(SimpleNamespace(a={'skills': {}}), {'logs': 200}), {})


if __name__ == '__main__':
    unittest.main()
