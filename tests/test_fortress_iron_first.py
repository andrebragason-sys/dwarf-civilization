import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.243: iron ore is smelted first until twenty iron bars are kept, even with the soldiers' kit complete."""
import unittest
from types import SimpleNamespace

from fortress_metal import IRON_BARS_KEPT, WHOLE_IRON, kit_complete, wants


def controller(metal, members=3):
    return SimpleNamespace(a={'skills': {'rooms': {'rooms': {'deep_hall': {'status': 'done'}}},
                                         'supply': {'metal': metal}, 'defence': {'squad': {'members': members}}}})


KIT = {n: 3 for n in ('iron_battle_axe', 'iron_shield', 'iron_helm', 'iron_mail_shirt', 'iron_breastplate', 'iron_greaves')}
KIT.update(iron_gauntlets=6, iron_high_boots=6)


class IronFirstTests(unittest.TestCase):
    def test_magnetite_before_silver_when_no_iron_is_kept(self):
        c = controller({'ores': {'MAGNETITE': 2, 'NATIVE_SILVER': 1}, 'fuel': 28, 'iron_bars': 0, 'kit': dict(KIT)})
        self.assertTrue(kit_complete(c))
        want = wants(c, {'logs': 200})
        self.assertEqual(want.get('smelt_MAGNETITE'), 2)
        self.assertNotIn('smelt_NATIVE_SILVER', want)

    def test_other_ores_again_once_iron_is_kept(self):
        c = controller({'ores': {'MAGNETITE': 2, 'NATIVE_SILVER': 1}, 'fuel': 28, 'iron_bars': IRON_BARS_KEPT,
                        'kit': dict(KIT)})
        want = wants(c, {'logs': 200})
        self.assertEqual(want.get('smelt_NATIVE_SILVER'), 1)
        self.assertEqual(want.get('smelt_MAGNETITE'), 2)          # 0.100.448: and the iron goes on beside them, until WHOLE_IRON
        c.a['skills']['supply']['metal']['iron_bars'] = WHOLE_IRON
        want = wants(c, {'logs': 200})
        self.assertNotIn('smelt_MAGNETITE', want)
        self.assertEqual(want.get('smelt_NATIVE_SILVER'), 1)


if __name__ == '__main__':
    unittest.main()
