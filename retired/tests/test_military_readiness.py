import unittest

from military_readiness import evaluate


def equipped(**changes):
    result = {'armor': 1, 'helm': 1, 'pants': 1, 'gloves': 2,
              'shoes': 2, 'shield': 1, 'battle_axe': 1}
    result.update(changes)
    return result


def member(unit_id=10, gear=None):
    return {'unit_id': unit_id, 'equipped': equipped(**(gear or {}))}


def observation(*, citizens=1, drink=2, members=None, months=None,
                barracks=True, protected=None):
    return {'citizens': citizens, 'drink': drink,
            'squads': [{'id': 1, 'members': members if members is not None else [member()],
                        'training_months': [0, 6] if months is None else months,
                        'barracks_verified': barracks}],
            'protected_ids': [] if protected is None else protected}


class MilitaryReadinessTests(unittest.TestCase):
    def test_complete_iron_kit_schedule_barracks_and_drink_is_ready(self):
        result = evaluate(observation())
        self.assertTrue(result['ready'])
        self.assertEqual(result['blockers'], [])
        squad = result['squads'][0]
        self.assertTrue(squad['schedule_complete'])
        self.assertTrue(squad['barracks_verified'])
        self.assertEqual(squad['members'][0]['missing_equipment'], [])

    def test_each_equipment_minimum_is_based_on_worn_or_held_count(self):
        result = evaluate(observation(members=[member(gear={
            'armor': 0, 'helm': 0, 'pants': 0, 'gloves': 1,
            'shoes': 1, 'shield': 0, 'battle_axe': 0})]))
        report = result['squads'][0]['members'][0]
        self.assertEqual(report['missing_equipment'], [
            'armor', 'helm', 'pants', 'gloves', 'shoes', 'shield', 'battle_axe'])
        self.assertIn('equipment_missing', result['blockers'])
        self.assertFalse(result['ready'])

    def test_loose_inventory_does_not_replace_member_equipment_observations(self):
        obs = observation(members=[member(gear={'armor': 0})])
        obs['loose_inventory'] = {'IRON_ARMOR': 20, 'IRON_BATTLE_AXE': 4}
        with self.assertRaisesRegex(ValueError, 'observation must contain'):
            evaluate(obs)
        result = evaluate(observation(members=[member(gear={'armor': 0})]))
        self.assertIn('armor', result['squads'][0]['members'][0]['missing_equipment'])

    def test_constant_training_schedule_has_no_rest_and_is_not_ready(self):
        result = evaluate(observation(months=list(range(12))))
        self.assertFalse(result['squads'][0]['schedule_complete'])
        self.assertIn('schedule_incomplete', result['blockers'])
        self.assertFalse(result['ready'])

    def test_unknown_empty_schedule_is_incomplete_not_ready(self):
        result = evaluate(observation(months=[]))
        self.assertFalse(result['squads'][0]['schedule_complete'])
        self.assertIn('schedule_incomplete', result['blockers'])
        self.assertFalse(result['ready'])

    def test_protected_role_conflict_blocks_member_readiness(self):
        result = evaluate(observation(protected=[10]))
        member_report = result['squads'][0]['members'][0]
        self.assertTrue(member_report['protected_role_conflict'])
        self.assertIn('protected_role_conflict', result['blockers'])
        self.assertFalse(result['ready'])

    def test_empty_squad_and_missing_barracks_or_drinks_block(self):
        result = evaluate(observation(citizens=3, drink=5, members=[], barracks=False))
        self.assertIn('no_nonempty_squads', result['blockers'])
        self.assertIn('barracks_unverified', result['blockers'])
        self.assertIn('drink_below_two_per_citizen', result['blockers'])
        self.assertFalse(result['ready'])

    def test_malformed_schema_and_boolean_integer_fields_fail_closed(self):
        cases = []
        bad = observation()
        bad['citizens'] = True
        cases.append(bad)
        bad = observation()
        bad['squads'][0]['members'][0]['equipped']['gloves'] = True
        cases.append(bad)
        bad = observation(months=[False, 4])
        cases.append(bad)
        bad = observation()
        bad['squads'][0]['barracks_verified'] = 1
        cases.append(bad)
        for obs in cases:
            with self.subTest(observation=obs), self.assertRaises(ValueError):
                evaluate(obs)


if __name__ == '__main__':
    unittest.main()
