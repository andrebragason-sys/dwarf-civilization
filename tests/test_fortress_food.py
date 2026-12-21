import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fortress_food import brewing_waits, farms_short, plump_target, step


class FoodTests(unittest.TestCase):
    def controller(self, skills=None):
        return SimpleNamespace(a={'skills': skills or {}}, steward=MagicMock(), loop=MagicMock())

    def test_threshold_follows_the_dwarves(self):
        self.assertEqual(plump_target(7), 90)    # Never under the first setting.
        self.assertEqual(plump_target(47), 564)  # Twelve each.

    def test_step_records_food_and_farms_and_says_when_the_threshold_moved(self):
        c = self.controller()
        calls = []
        def fake(steward, snapshot, plump, set_threshold):
            calls.append((plump, set_threshold))
            if not set_threshold:
                return {'food': 120, 'farm_tiles': 30, 'threshold': 90}
            return {'food': 120, 'farm_tiles': 30, 'plots': 2, 'planted': 30, 'threshold': plump, 'was': 90}
        snap = {'citizens': 47, 'save': 's', 'site': 1, 'year': 257, 'tick': 0}
        with patch('fortress_food.food', side_effect=fake):
            message = step(c, snap)
        self.assertEqual(calls, [(None, False), (564, True)])   # Count, then set: 120 is short, so farming.
        self.assertIn('564 plump helmets', message)
        self.assertEqual(c.a['skills']['food']['farm_tiles'], 30)
        with patch('fortress_food.food', return_value={'food': 130, 'farm_tiles': 30, 'threshold': 564}):
            self.assertIsNone(step(c, {**snap, 'tick': 600}))  # Unchanged: nothing to say.

    def test_enough_food_frees_the_farmers_and_a_falling_store_brings_them_back(self):
        from fortress_food import SEASON
        c = self.controller({'food': {'farm_tiles': 72}})
        stock = {'food': 700}
        def fake(steward, snapshot, plump, set_threshold):
            return {'food': stock['food'], 'farm_tiles': 72, 'threshold': plump if set_threshold else 1524,
                    'was': 1524 if set_threshold else None}
        snap = {'citizens': 127, 'save': 's', 'site': 1, 'year': 259, 'tick': 0}
        with patch('fortress_food.food', side_effect=fake):
            message = step(c, snap)
            self.assertIn('enough for now', message)                       # 700 is over 635 (five a dwarf).
            memory = c.a['skills']['food']
            self.assertEqual((memory['mode'], memory['threshold']), ('enough', 700))   # Plant only to hold the store.
            self.assertFalse(farms_short(c.a['skills'], 127))
            self.assertFalse(brewing_waits(c, drink=600, citizens=127))
            stock['food'] = 660
            self.assertIsNone(step(c, {**snap, 'tick': SEASON // 2}))
            stock['food'] = 540                                            # Under 635: back to farming.
            message = step(c, {**snap, 'tick': SEASON})
            self.assertIn('turns back to farming for a season', message)
            self.assertEqual(memory['threshold'], 1524)
            self.assertTrue(farms_short(c.a['skills'], 127))
            stock['food'] = 900                                            # Plenty again, but the season is not over.
            self.assertIsNone(step(c, {**snap, 'tick': SEASON + 1200}))
            self.assertEqual(memory['mode'], 'farming')
            self.assertIn('enough for now', step(c, {**snap, 'tick': 2 * SEASON + 10}))
            stock['food'] = 700                                            # A fifth smaller than a season ago: falling.
            self.assertIn('fell from 900 to 700', step(c, {**snap, 'tick': 3 * SEASON}))

    def test_food_comes_before_drink(self):
        c = self.controller({'food': {'food': 102}})
        self.assertTrue(brewing_waits(c, drink=337, citizens=47))    # Two meals a head, seven drinks: eat first.
        self.assertFalse(brewing_waits(c, drink=80, citizens=47))    # Under two drinks a head: brew.
        c.a['skills']['food']['food'] = 200
        self.assertFalse(brewing_waits(c, drink=337, citizens=47))   # Enough to eat.
        self.assertFalse(brewing_waits(self.controller(), 337, 47))  # Not counted: no guess.

    def test_farms_short(self):
        self.assertTrue(farms_short({'food': {'farm_tiles': 30}}, 47))  # Three tiles for every two dwarves.
        self.assertTrue(farms_short({'food': {'farm_tiles': 30}}, 47, growing_tiles=21))
        self.assertFalse(farms_short({'food': {'farm_tiles': 72}}, 47))
        self.assertFalse(farms_short({}, 47))

    def test_brewing_is_held_in_the_supply_rule(self):
        from fortress_skills import brew_step
        c = SimpleNamespace(a={'skills': {'well': {'status': 'working'}}}, steward=MagicMock(), loop=MagicMock(),
                            dry_run=False)
        state = {'citizens': 47, 'drink': 337, 'plants': 57, 'growths': 36, 'still': True, 'empty_barrels': 5,
                 'blocks': 20, 'buckets': 3, 'mechanisms': 2, 'chains': 2, 'hard_boulders': 5, 'logs': 100,
                 'manager': True, 'orders': [], 'pending': {}, 'free': {}, 'carpenter': True}
        placed = {}
        def direct(steward, snapshot, want, **kw):
            placed.update(want)
            return {'added': dict(want), 'jobs': {}, 'missing': [], 'metal': {}}
        snap = {'year': 256, 'tick': 300000, 'citizens': 47, 'save': 's', 'site': 1, 'manager_count': 1}
        with patch('fortress_skills.idle', return_value=False), patch('fortress_skills.supply', return_value=state), \
                patch('fortress_food.food', return_value={'food': 102, 'farm_tiles': 30, 'threshold': 564}), \
                patch('fortress_skills.direct_jobs', side_effect=direct, create=True):
            message = brew_step(c, snap)
        self.assertNotIn('brew_plants', placed)
        self.assertNotIn('brew_growths', placed)
        self.assertIn('brewing waits', message or '')
        self.assertTrue(c.a['skills']['supply']['brewing_waits'])


    def test_clothes_do_not_shrink_the_drink_target(self):
        """0.100.320: the clothes loop reused the drink target's name; with cloth in store Brassvessels' target fell
        to 14 for 134 dwarves and its four stills stood idle with 19 drinks left."""
        from fortress_skills import brew_step
        c = SimpleNamespace(a={'skills': {'well': {'status': 'working'}, 'supply': {
            'clothes': {'cloth': 1482, 'spare': {'shirt': 1}, 'without': {}, 'tattered': 0}}}},
            steward=MagicMock(), loop=MagicMock(), dry_run=False)
        state = {'citizens': 134, 'drink': 19, 'plants': 900, 'growths': 0, 'still': True, 'empty_barrels': 700,
                 'blocks': 20, 'buckets': 3, 'mechanisms': 2, 'chains': 2, 'hard_boulders': 5, 'logs': 100,
                 'manager': True, 'orders': [], 'pending': {}, 'free': {}, 'carpenter': True}
        placed = {}
        def direct(steward, snapshot, want, **kw):
            placed.update(want)
            return {'added': dict(want), 'jobs': {}, 'missing': [], 'metal': {}}
        snap = {'year': 282, 'tick': 1000, 'citizens': 134, 'save': 's', 'site': 1, 'manager_count': 1}
        with patch('fortress_skills.idle', return_value=False), patch('fortress_skills.supply', return_value=state), \
                patch('fortress_food.food', return_value={'food': 2300, 'farm_tiles': 300, 'threshold': 564}), \
                patch('fortress_skills.direct_jobs', side_effect=direct, create=True):
            brew_step(c, snap)
        self.assertGreaterEqual(c.a['skills']['supply']['target'], 1340)
        self.assertIn('brew_plants', placed)
        self.assertIn('shirt', placed)

    def test_drink_guard_brews_whatever_the_target_says(self):
        """0.100.320: under two drinks a dwarf the stills get work even if the target were wrong."""
        from fortress_skills import brew_step
        c = SimpleNamespace(a={'skills': {'well': {'status': 'working'}}}, steward=MagicMock(), loop=MagicMock(), dry_run=False)
        state = {'citizens': 134, 'drink': 19, 'plants': 900, 'growths': 40, 'still': True, 'empty_barrels': 700,
                 'blocks': 20, 'buckets': 3, 'mechanisms': 2, 'chains': 2, 'hard_boulders': 5, 'logs': 100,
                 'manager': True, 'orders': [], 'pending': {}, 'free': {}, 'carpenter': True}
        placed = {}
        def direct(steward, snapshot, want, **kw):
            placed.update(want)
            return {'added': dict(want), 'jobs': {}, 'missing': [], 'metal': {}}
        snap = {'year': 282, 'tick': 1000, 'citizens': 134, 'save': 's', 'site': 1, 'manager_count': 1}
        with patch('fortress_skills.idle', return_value=False), patch('fortress_skills.supply', return_value=state), \
                patch('fortress_skills.drink_target', return_value=5), \
                patch('fortress_food.food', return_value={'food': 2300, 'farm_tiles': 300, 'threshold': 564}), \
                patch('fortress_skills.direct_jobs', side_effect=direct, create=True):
            message = brew_step(c, snap)
        self.assertIn('brew_plants', placed)
        self.assertIn('brew_growths', placed)
        self.assertIn('brewing ordered at once', message or '')

if __name__ == '__main__':
    unittest.main()
