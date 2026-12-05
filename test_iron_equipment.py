import unittest

from iron_equipment import choices, fixed_order, next_order
from test_fortress_military import kit


SLOTS = ('armor', 'helm', 'pants', 'gloves', 'shoes', 'shield', 'battle_axe')
EXPECTED = {
    'armor': ('MakeArmor', 'ITEM_ARMOR_BREASTPLATE', 1),
    'helm': ('MakeHelm', 'ITEM_HELM_HELM', 1),
    'pants': ('MakePants', 'ITEM_PANTS_GREAVES', 1),
    'gloves': ('MakeGloves', 'ITEM_GLOVES_GAUNTLETS', 2),
    'shoes': ('MakeShoes', 'ITEM_SHOES_BOOTS', 2),
    'shield': ('MakeShield', 'ITEM_SHIELD_SHIELD', 1),
    'battle_axe': ('MakeWeapon', 'ITEM_WEAPON_AXE_BATTLE', 1),
}


def observation(members=None):
    return {
        'squads': [{'id': 7, 'members': members if members is not None else [
            {'unit_id': 11, 'equipped': kit()}]}],
        'stock': {slot: 0 for slot in SLOTS},
        'pending': {slot: 0 for slot in SLOTS},
        'orders': [],
        'stock_ids': {slot: [] for slot in SLOTS},
    }


class IronEquipmentTests(unittest.TestCase):
    def test_worn_item_cannot_also_be_free_stock(self):
        obs = observation()
        obs['squads'][0]['members'][0]['equipment_items'] = [{'id': 50, 'slot': 'armor'}]
        obs['stock_ids']['armor'] = [50]
        with self.assertRaisesRegex(ValueError, 'equipped and available'):
            choices(obs)

    def test_native_empty_item_vectors_normalize_before_allocation(self):
        from fortress_military import normalize
        obs = observation()
        obs['squads'][0]['members'][0]['equipment_items'] = {}
        normalize(obs)
        self.assertEqual(choices(obs), [])

    def test_excess_gear_on_one_member_does_not_equip_another(self):
        first, second = kit(), kit()
        first['armor'], second['armor'] = 2, 0
        obs = observation([{'unit_id': 11, 'equipped': first}, {'unit_id': 12, 'equipped': second}])
        self.assertEqual(choices(obs), [{'slot': 'armor'}])

    def test_zero_total_infinite_order_blocks_more_orders(self):
        missing = kit()
        missing['armor'] = 0
        obs = observation([{'unit_id': 11, 'equipped': missing}])
        obs['orders'] = [{'id': 4, 'slot': 'helm', 'amount_left': 0, 'amount_total': 0}]
        self.assertEqual(choices(obs), [])

    def test_fixed_specs_emit_only_numeric_one_item_orders(self):
        equipment = {slot: 0 for slot in SLOTS}
        obs = observation([{'unit_id': 11, 'equipped': equipment}])
        result = choices(obs)
        self.assertEqual([choice['slot'] for choice in result], list(SLOTS))
        for choice in result:
            expected_job, expected_item, _ = EXPECTED[choice['slot']]
            order = fixed_order(choice['slot'])
            self.assertEqual(order, {
                'job': expected_job, 'item_subtype': expected_item,
                'amount_total': 1, 'material': 'INORGANIC:IRON'})
            self.assertIs(type(order['amount_total']), int)
        self.assertEqual(next_order(obs), result[0])

    def test_uses_observed_worn_counts_and_available_stock_for_deficits(self):
        equipment = {slot: 0 for slot in SLOTS}
        obs = observation([{'unit_id': 11, 'equipped': equipment}])
        obs['stock']['armor'] = 1
        obs['stock_ids']['armor'] = [1001]
        result = choices(obs)
        self.assertNotIn('armor', [choice['slot'] for choice in result])
        gloves = next(choice for choice in result if choice['slot'] == 'gloves')
        self.assertEqual(fixed_order(gloves['slot'])['amount_total'], 1)

    def test_pair_requirements_produce_one_glove_order_without_batch_assumption(self):
        gear_a = kit(); gear_b = kit()
        gear_a['gloves'] = 1; gear_b['gloves'] = 2
        obs = observation([{'unit_id': 11, 'equipped': gear_a},
                           {'unit_id': 12, 'equipped': gear_b}])
        result = next_order(obs)
        self.assertEqual(result['slot'], 'gloves')
        self.assertEqual(fixed_order(result['slot'])['item_subtype'], 'ITEM_GLOVES_GAUNTLETS')
        self.assertEqual(fixed_order(result['slot'])['amount_total'], 1)
        obs['orders'] = [{'id': 55, 'slot': 'gloves', 'amount_left': 1,
                          'amount_total': 1}]
        self.assertEqual(choices(obs), [])

    def test_surplus_gear_on_one_member_cannot_cover_another_member(self):
        gear_a = kit(); gear_b = kit()
        gear_a['gloves'] = 4
        gear_b['gloves'] = 0
        obs = observation([{'unit_id': 11, 'equipped': gear_a},
                           {'unit_id': 12, 'equipped': gear_b}])
        self.assertEqual(next_order(obs), {'slot': 'gloves'})

    def test_allocated_rest_month_gear_counts_without_being_currently_worn(self):
        gear = kit(); gear['shield'] = 0
        obs = observation([{'unit_id': 11, 'equipped': gear, 'equipment_items': []}])
        obs['allocated_items'] = [{'id': 501, 'slot': 'shield', 'unit_id': 11}]
        self.assertNotIn('shield', [choice['slot'] for choice in choices(obs)])

    def test_allocated_and_worn_item_ids_are_unioned_not_double_counted(self):
        gear_a = kit(); gear_b = kit()
        gear_a['gloves'] = 1
        obs = observation([
            {'unit_id': 11, 'equipped': gear_a,
             'equipment_items': [{'id': 777, 'slot': 'gloves'}]},
            {'unit_id': 12, 'equipped': gear_b},
        ])
        obs['allocated_items'] = [{'id': 777, 'slot': 'gloves', 'unit_id': 11}]
        self.assertEqual(next_order(obs), {'slot': 'gloves'})

    def test_any_pending_kit_order_suppresses_all_new_choices(self):
        equipment = {slot: 0 for slot in SLOTS}
        obs = observation([{'unit_id': 11, 'equipped': equipment}])
        obs['orders'] = [{'id': 9, 'slot': 'armor', 'amount_left': 1,
                          'amount_total': 1}]
        self.assertEqual(choices(obs), [])
        obs['orders'][0]['amount_left'] = 0
        self.assertEqual(len(choices(obs)), len(SLOTS))
        obs['orders'][0]['amount_total'] = 0  # Infinite order, even with amount_left=0.
        self.assertEqual(choices(obs), [])
        obs['orders'] = []
        obs['pending']['pants'] = 1
        self.assertEqual(choices(obs), [])

    def test_no_deficit_returns_none_and_empty_roster_emits_no_orders(self):
        self.assertIsNone(next_order(observation()))
        self.assertEqual(choices(observation(members=[])), [])

    def test_rejects_duplicate_member_ids_and_malformed_stock_or_equipment(self):
        duplicate = observation([{'unit_id': 11, 'equipped': kit()},
                                {'unit_id': 11, 'equipped': kit()}])
        with self.assertRaisesRegex(ValueError, 'unique'):
            choices(duplicate)
        bad_stock = observation()
        bad_stock['stock']['armor'] = True
        with self.assertRaisesRegex(ValueError, 'stock.armor'):
            choices(bad_stock)
        bad_gear = observation()
        bad_gear['squads'][0]['members'][0]['equipped']['helm'] = False
        with self.assertRaisesRegex(ValueError, 'equipped.helm'):
            choices(bad_gear)

    def test_rejects_unknown_or_duplicate_pending_order_data(self):
        obs = observation()
        obs['orders'] = [{'id': 1, 'slot': 'decorations', 'amount_left': 1,
                          'amount_total': 1}]
        with self.assertRaisesRegex(ValueError, 'unknown equipment slot'):
            choices(obs)
        obs['orders'] = [
            {'id': 1, 'slot': 'armor', 'amount_left': 1, 'amount_total': 1},
            {'id': 1, 'slot': 'helm', 'amount_left': 1, 'amount_total': 1},
        ]
        with self.assertRaisesRegex(ValueError, 'unique'):
            choices(obs)

    def test_stock_item_ids_are_optional_and_fixed_order_rejects_unknown_slot(self):
        obs = observation()
        del obs['stock_ids']
        self.assertEqual(choices(obs), [])
        with self.assertRaisesRegex(ValueError, 'Unknown'):
            fixed_order('invented_job')

    def test_allocated_records_reject_orphans_duplicates_and_stock_overlap(self):
        orphan = observation()
        orphan['allocated_items'] = [{'id': 10, 'slot': 'armor', 'unit_id': 999}]
        with self.assertRaisesRegex(ValueError, 'not in an observed squad'):
            choices(orphan)
        duplicate = observation()
        duplicate['allocated_items'] = [
            {'id': 10, 'slot': 'armor', 'unit_id': 11},
            {'id': 10, 'slot': 'helm', 'unit_id': 11},
        ]
        with self.assertRaisesRegex(ValueError, 'unique'):
            choices(duplicate)
        overlap = observation()
        overlap['allocated_items'] = [{'id': 10, 'slot': 'armor', 'unit_id': 11}]
        overlap['stock_ids']['armor'] = [10]
        with self.assertRaisesRegex(ValueError, 'both allocated and available stock'):
            choices(overlap)


if __name__ == '__main__':
    unittest.main()
