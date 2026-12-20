import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.239: plant and cloth work orders kept to what the fort has."""
import unittest

import fortress_cloth_orders as fc


class ClothOrderTests(unittest.TestCase):
    def test_the_rules_are_in_the_lua(self):
        src = fc.SOURCE
        self.assertIn('spider_web', src)                 # Webs are not thread.
        self.assertIn('>=15000', src)                   # Only whole thread a loom can use.
        self.assertIn('RESERVE', src)                   # Ten cloth of each kind kept for moods.
        self.assertIn('o.amount_left=0', src)           # A one-time order runs out.
        self.assertIn('manager_orders.all:erase', src)  # A repeating order is removed (a count of none did not stop it).
        self.assertEqual(fc.RESERVE, 10)

    def test_what_the_chronicle_is_told(self):
        r = {'closed': [{'id': 14, 'job': 'WeaveCloth', 'needs': 'thread'},
                        {'id': 28, 'job': 'ConstructBag', 'needs': 'cloth beyond the ten kept'}],
             'trimmed': [{'id': 6, 'job': 'ProcessPlants', 'needs': 'thread plants', 'cut_to': 2}]}
        line = fc.told(r)
        self.assertIn('weaving (order 14)', line)
        self.assertIn('ConstructBag (order 28)', line)
        self.assertIn('thread from plants (order 6) to 2', line)
        self.assertEqual(fc.told({'closed': [], 'trimmed': []}), '')

    def test_the_receipt_is_read(self):
        class Steward:
            def _run(self, kind, code):
                return 'CLOTH_ORDERS_RESULT:{"closed": [], "trimmed": [], "orders": []}'
        self.assertEqual(fc.run(Steward(), {'save': 's', 'site': 1})['orders'], [])


if __name__ == '__main__':
    unittest.main()
