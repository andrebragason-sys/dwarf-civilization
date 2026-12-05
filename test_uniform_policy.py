import unittest

from uniform_policy import choices


SLOTS = {'armor': 1, 'helm': 1, 'pants': 1, 'gloves': 2,
         'shoes': 2, 'shield': 1, 'battle_axe': 1}


def military(*, members=None, drink=120, citizens=12, adults=12,
             protected=None, squad_changes=None):
    members = members or [{'unit_id': 11, 'position': 0},
                          {'unit_id': 12, 'position': 1}]
    squad = {'id': 7, 'leader_present': True, 'direct_orders': 0,
             'schedule_known': True, 'training_months': [],
             'membership_unresolved': False, 'members': members}
    squad.update(squad_changes or {})
    return {'citizens': citizens, 'adults': adults, 'drink': drink,
            'protected_ids': [] if protected is None else protected,
            'squads': [squad]}


def uniforms(members=None, *, supported=True, configured=()):
    members = members or [{'unit_id': 11, 'position': 0},
                          {'unit_id': 12, 'position': 1}]
    return {'supported': supported, 'positions': [
        {'squad_id': 7, 'position': member['position'], 'unit_id': member['unit_id'],
         'empty': True, 'configured': member['unit_id'] in configured}
        for member in members]}


def iron(*, allocated=None, stock=None, stock_ids=None, ambiguous=False, supported=True):
    stock = {slot: 0 for slot in SLOTS} if stock is None else stock
    allocated = [] if allocated is None else allocated
    stock_ids = {} if stock_ids is None else stock_ids
    return {'supported': supported, 'inventory_ambiguous': ambiguous,
            'stock': stock, 'stock_ids': stock_ids,
            'allocated_items': allocated}


def full_kit_allocations(unit_ids=(11, 12)):
    rows = []
    item_id = 100
    for unit_id in unit_ids:
        for slot, count in SLOTS.items():
            for _ in range(count):
                rows.append({'id': item_id, 'slot': slot, 'unit_id': unit_id})
                item_id += 1
    return rows


class UniformPolicyTests(unittest.TestCase):
    def test_full_allocated_kit_and_exact_unconfigured_positions_offer_members(self):
        m = military()
        u = uniforms()
        i = iron(allocated=full_kit_allocations())
        self.assertEqual(choices(m, u, i), [
            {'id': '7:0:11', 'squad_id': 7, 'position': 0, 'unit_id': 11},
            {'id': '7:1:12', 'squad_id': 7, 'position': 1, 'unit_id': 12},
        ])

    def test_insufficient_full_kit_suppresses_all_uniform_choices(self):
        allocated = full_kit_allocations()
        index = next(i for i, item in enumerate(allocated)
                     if item['unit_id'] == 12 and item['slot'] == 'shoes')
        allocated.pop(index)
        m = military()
        result = choices(m, uniforms(), iron(allocated=allocated))
        self.assertEqual(result, [])
        stock = {slot: 0 for slot in SLOTS}
        stock['shoes'] = 1
        result = choices(m, uniforms(), iron(allocated=allocated, stock=stock))
        self.assertEqual([item['unit_id'] for item in result], [11, 12])

    def test_pair_slots_require_two_distinct_allocations_or_two_stock_units(self):
        allocated = [item for item in full_kit_allocations()
                     if item['unit_id'] == 11]
        index = next(i for i, item in enumerate(allocated) if item['slot'] == 'gloves')
        allocated.pop(index)
        m = military(members=[{'unit_id': 11, 'position': 0}])
        u = uniforms([{'unit_id': 11, 'position': 0}])
        self.assertEqual(choices(m, u, iron(allocated=allocated)), [])
        stock = {slot: 0 for slot in SLOTS}
        stock['gloves'] = 1
        self.assertEqual(len(choices(m, u, iron(allocated=allocated, stock=stock))), 1)

    def test_shared_stock_is_reserved_once_in_deterministic_member_order(self):
        allocated = [item for item in full_kit_allocations()
                     if item['slot'] != 'armor']
        stock = {slot: 0 for slot in SLOTS}
        stock['armor'] = 1
        result = choices(military(), uniforms(), iron(allocated=allocated, stock=stock))
        self.assertEqual(result, [])

    def test_protected_configured_empty_and_mismatched_positions_are_excluded(self):
        m = military(protected=[11])
        self.assertEqual([item['unit_id'] for item in choices(
            m, uniforms(configured=(12,)), iron(allocated=full_kit_allocations()))], [])
        m = military()
        u = uniforms(configured=(11,))
        self.assertEqual([item['unit_id'] for item in choices(
            m, u, iron(allocated=full_kit_allocations()))], [12])
        u = uniforms()
        u['positions'][0]['unit_id'] = 99
        self.assertEqual([item['unit_id'] for item in choices(
            military(), u, iron(allocated=full_kit_allocations()))], [12])
        u['positions'][0].update(unit_id=-1, empty=True)
        self.assertEqual([item['unit_id'] for item in choices(
            military(), u, iron(allocated=full_kit_allocations()))], [12])

    def test_uniform_empty_means_profile_not_position_and_custom_profile_is_preserved(self):
        m = military(members=[{'unit_id': 111, 'position': 1}])
        i = iron(allocated=full_kit_allocations(unit_ids=(111,)))
        empty_profile = {'supported': True, 'positions': [
            {'squad_id': 7, 'position': 1, 'unit_id': 111,
             'empty': True, 'configured': False}]}
        self.assertEqual(choices(m, empty_profile, i), [
            {'id': '7:1:111', 'squad_id': 7, 'position': 1, 'unit_id': 111}])

        custom_profile = {'supported': True, 'positions': [
            {'squad_id': 7, 'position': 1, 'unit_id': 111,
             'empty': False, 'configured': False}]}
        self.assertEqual(choices(m, custom_profile, i), [])

        vacant_empty_profile = {'supported': True, 'positions': [
            {'squad_id': 7, 'position': 1, 'unit_id': -1,
             'empty': True, 'configured': False}]}
        self.assertEqual(choices(m, vacant_empty_profile, i), [])

    def test_offduty_leader_membership_drink_and_population_guards(self):
        for changes in (
            {'leader_present': False},
            {'direct_orders': 1},
            {'schedule_known': False},
            {'training_months': [4]},
            {'membership_unresolved': True},
        ):
            with self.subTest(changes=changes):
                m = military(squad_changes=changes)
                self.assertEqual(choices(m, uniforms(), iron(allocated=full_kit_allocations())), [])
        self.assertEqual(choices(military(drink=119), uniforms(),
                                 iron(allocated=full_kit_allocations())), [])
        four = [{'unit_id': idx, 'position': idx} for idx in range(4)]
        m = military(members=four)
        self.assertEqual(choices(m, uniforms(four), iron()), [])

        m = military()
        other_squad = {'id': 8, 'leader_present': True, 'direct_orders': 0,
                       'schedule_known': True, 'training_months': [],
                       'membership_unresolved': True, 'members': []}
        m['squads'].append(other_squad)
        self.assertEqual(choices(m, uniforms(), iron(allocated=full_kit_allocations())), [])

    def test_unsupported_or_ambiguous_inventory_never_offers_configuration(self):
        args = (military(), uniforms(), iron(allocated=full_kit_allocations()))
        self.assertEqual(choices(args[0], uniforms(supported=False), args[2]), [])
        self.assertEqual(choices(args[0], args[1], iron(
            allocated=full_kit_allocations(), ambiguous=True)), [])
        self.assertEqual(choices(args[0], args[1], iron(
            allocated=full_kit_allocations(), supported=False)), [])

    def test_allocation_records_reject_orphans_duplicates_and_stock_overlap(self):
        m, u = military(), uniforms()
        orphan = [{'id': 1, 'slot': 'armor', 'unit_id': 999}]
        with self.assertRaisesRegex(ValueError, 'not in an observed squad'):
            choices(m, u, iron(allocated=orphan))
        duplicate = [{'id': 1, 'slot': 'armor', 'unit_id': 11},
                     {'id': 1, 'slot': 'helm', 'unit_id': 11}]
        with self.assertRaisesRegex(ValueError, 'unique'):
            choices(m, u, iron(allocated=duplicate))
        stock_ids = {'armor': [1]}
        allocated = [{'id': 1, 'slot': 'armor', 'unit_id': 11}]
        with self.assertRaisesRegex(ValueError, 'both allocated and stock'):
            choices(m, u, iron(allocated=allocated, stock_ids=stock_ids))

    def test_rejects_malformed_boolean_integer_and_duplicate_observations(self):
        m = military(citizens=True)
        with self.assertRaisesRegex(ValueError, 'citizens'):
            choices(m, uniforms(), iron())
        m = military()
        m['squads'][0]['leader_present'] = 1
        with self.assertRaisesRegex(ValueError, 'leader_present'):
            choices(m, uniforms(), iron())
        duplicate_rows = uniforms()
        duplicate_rows['positions'].append(dict(duplicate_rows['positions'][0]))
        with self.assertRaisesRegex(ValueError, 'unique'):
            choices(military(), duplicate_rows, iron())


if __name__ == '__main__':
    unittest.main()
