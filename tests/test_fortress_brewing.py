import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

from fortress_survival import brewing_diagnosis


class BrewingDiagnosisTests(unittest.TestCase):
    def setUp(self):
        self.state = {
            'manager_count': 1,
            'empty_barrels': 3,
            'brewable_stacks': {'PLANT': 2, 'PLANT_GROWTH': 1},
            'stills': [{'id': 5, 'complete': True, 'reachable': True}],
            'orders': [],
        }

    def by_action(self, result):
        self.assertEqual(set(result), {'recipes', 'caveat'})
        self.assertIsInstance(result['caveat'], str)
        self.assertTrue(result['caveat'])
        recipes = result['recipes']
        self.assertEqual(len(recipes), 2)
        self.assertEqual({r['action'] for r in recipes}, {'brew_plants', 'brew_fruit'})
        for recipe in recipes:
            self.assertIn(recipe['status'], {'blocked', 'unverified', 'pending', 'ready'})
            self.assertIsInstance(recipe['blockers'], list)
            self.assertIsInstance(recipe['pending_order_ids'], list)
        return {r['action']: r for r in recipes}

    def test_ready_requires_ingredients_containers_manager_and_reachable_still(self):
        recipes = self.by_action(brewing_diagnosis(self.state))
        self.assertEqual(recipes['brew_plants']['status'], 'ready')
        self.assertEqual(recipes['brew_fruit']['status'], 'ready')
        caveat = brewing_diagnosis(self.state)['caveat'].lower()
        self.assertIn('worker', caveat)
        self.assertIn('output', caveat)

    def test_matching_validated_active_orders_are_pending_not_complete(self):
        self.state['orders'] = [
            {'id': 21, 'reaction': 'BREW_DRINK_FROM_PLANT', 'validated': True,
             'active': True, 'item_condition_count': 0, 'order_condition_count': 0},
            {'id': 22, 'reaction': 'BREW_DRINK_FROM_PLANT_GROWTH', 'validated': True,
             'active': True, 'item_condition_count': 0, 'order_condition_count': 0},
        ]
        recipes = self.by_action(brewing_diagnosis(self.state))
        for action, order_id in (('brew_plants', 21), ('brew_fruit', 22)):
            self.assertEqual(recipes[action]['status'], 'pending')
            self.assertEqual(recipes[action]['pending_order_ids'], [order_id])
            self.assertNotIn('complete', recipes[action]['status'])

    def test_known_blockers_take_precedence_over_pending_orders(self):
        self.state['manager_count'] = 0
        self.state['orders'] = [
            {'id': 21, 'reaction': 'BREW_DRINK_FROM_PLANT', 'validated': True,
             'active': True, 'item_condition_count': 0, 'order_condition_count': 0},
        ]
        recipes = self.by_action(brewing_diagnosis(self.state))
        self.assertEqual(recipes['brew_plants']['status'], 'blocked')
        self.assertEqual(recipes['brew_plants']['pending_order_ids'], [21])
        self.assertTrue(recipes['brew_plants']['blockers'])
        self.assertEqual(recipes['brew_fruit']['status'], 'blocked')

    def test_each_recipe_uses_its_own_ingredient_availability(self):
        self.state['brewable_stacks']['PLANT'] = 0
        recipes = self.by_action(brewing_diagnosis(self.state))
        self.assertEqual(recipes['brew_plants']['status'], 'blocked')
        self.assertTrue(recipes['brew_plants']['blockers'])
        self.assertEqual(recipes['brew_fruit']['status'], 'ready')

    def test_empty_barrels_and_unreachable_still_are_known_blockers(self):
        self.state['empty_barrels'] = 0
        self.state['stills'] = [{'id': 5, 'complete': True, 'reachable': False}]
        recipes = self.by_action(brewing_diagnosis(self.state))
        self.assertEqual(recipes['brew_plants']['status'], 'blocked')
        self.assertGreaterEqual(len(recipes['brew_plants']['blockers']), 2)

    def test_missing_observation_is_unverified_unless_a_known_blocker_exists(self):
        missing = dict(self.state)
        del missing['brewable_stacks']
        recipes = self.by_action(brewing_diagnosis(missing))
        self.assertEqual(recipes['brew_plants']['status'], 'unverified')
        self.assertEqual(recipes['brew_fruit']['status'], 'unverified')

        missing['manager_count'] = 0
        recipes = self.by_action(brewing_diagnosis(missing))
        self.assertEqual(recipes['brew_plants']['status'], 'blocked')

    def test_unvalidated_order_is_a_blocker(self):
        self.state['orders'] = [
            {'id': 31, 'reaction': 'BREW_DRINK_FROM_PLANT', 'validated': False,
             'active': True, 'item_condition_count': 0, 'order_condition_count': 0},
        ]
        recipes = self.by_action(brewing_diagnosis(self.state))
        plant = recipes['brew_plants']
        self.assertEqual(plant['status'], 'blocked')
        self.assertEqual(plant['pending_order_ids'], [31])
        self.assertTrue(any('valid' in blocker.lower() for blocker in plant['blockers']))

    def test_unsatisfied_conditions_or_inactive_orders_are_uncertain(self):
        for order in (
            {'id': 41, 'reaction': 'BREW_DRINK_FROM_PLANT', 'validated': True,
             'active': True, 'item_condition_count': 1, 'order_condition_count': 0},
            {'id': 42, 'reaction': 'BREW_DRINK_FROM_PLANT', 'validated': True,
             'active': False, 'item_condition_count': 0, 'order_condition_count': 0},
        ):
            with self.subTest(order=order):
                self.state['orders'] = [order]
                plant = self.by_action(brewing_diagnosis(self.state))['brew_plants']
                self.assertEqual(plant['status'], 'unverified')
                self.assertEqual(plant['pending_order_ids'], [order['id']])


class BrewersWantedTests(unittest.TestCase):
    def test_brewers_grow_with_the_fort_within_the_stills(self):
        from fortress_skills import brewers_wanted
        self.assertEqual(brewers_wanted(7, 1), 2)
        self.assertEqual(brewers_wanted(130, 2), 5)
        self.assertEqual(brewers_wanted(300, 2), 6)
        self.assertEqual(brewers_wanted(60, 0), 2)


if __name__ == '__main__':
    unittest.main()
