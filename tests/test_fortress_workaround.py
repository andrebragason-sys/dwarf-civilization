import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.121: ways round whatever is stuck."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_workaround as wa


def controller(skills=None, answer=None):
    steward = MagicMock()
    if answer is None:
        steward.client.return_value.chat.side_effect = TimeoutError('slow')
    else:
        steward.client.return_value.chat.return_value = SimpleNamespace(message=SimpleNamespace(content=json.dumps(answer)))
    return SimpleNamespace(a={'skills': skills or {}}, dry_run=False, steward=steward, loop=MagicMock())


class WorkaroundTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.p = patch.object(wa, 'LEARNED', Path(self.dir.name) / 'learned.json')
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.dir.cleanup()

    def test_slow_model_takes_the_best_ranked_way_at_once(self):
        c = controller({'rooms': {'rooms': {}}})
        said = wa.encounter(c, 'room_stalled', 'hall2', now=0)
        self.assertIn('dug first', said)
        self.assertEqual(c.a['skills']['rooms']['urgent_rooms'], ['hall2'])

    def test_the_model_chooses_among_the_untried_ways(self):
        c = controller({'rooms': {}}, {'way': 'more_miners', 'reason': 'no miners free'})
        said = wa.encounter(c, 'room_stalled', 'hall2', now=0)
        self.assertIn('more miners', said)
        offered = c.steward.client.return_value.chat.call_args.kwargs['format']['properties']['way']['enum']
        self.assertEqual(offered, ['urgent', 'more_miners', 'remark', 'set_aside'])

    def test_a_way_that_fails_gives_way_to_the_next_and_is_remembered(self):
        c = controller({'rooms': {}})
        wa.encounter(c, 'room_stalled', 'hall2', now=0)
        self.assertIsNone(wa.encounter(c, 'room_stalled', 'hall2', now=100))   # Its patience is not out.
        self.assertIsNone(wa.encounter(c, 'room_stalled', 'hall2', now=2 * 1200))   # Nor three looks.
        said = wa.encounter(c, 'room_stalled', 'hall2', now=2 * 1200 + 1)
        self.assertIn('more miners', said)
        self.assertEqual(wa.learned()['room_stalled']['urgent']['failed'], 1)

    def test_what_worked_before_is_tried_first_next_time(self):
        wa.note('food_short', 'cull', True)
        self.assertEqual(wa.ranked('food_short')[0][0], 'cull')
        c = controller({'food': {}})
        wa.encounter(c, 'food_short', 'fort', now=0)
        wa.resolve(c, 'food_short', 'fort', now=100)
        self.assertEqual(wa.learned()['food_short']['cull']['worked'], 1)   # Settling: not yet credited.
        with patch.object(wa, 'troubles', return_value={}), patch.object(wa, 'idle', return_value=False):
            c.a['skills']['workaround']['checked_at'] = -10 ** 9
            wa.step(c, {'year': 0, 'tick': 100 + wa.SETTLE, 'citizens': 10})
        self.assertEqual(wa.learned()['food_short']['cull']['worked'], 2)   # Stayed away two days: it worked.

    def test_a_trouble_back_within_two_days_fails_its_way_and_takes_the_next(self):
        c = controller({'rooms': {'rooms': {}}})
        wa.encounter(c, 'room_stalled', 'deepB1', now=0)               # First way: dig it first.
        wa.resolve(c, 'room_stalled', 'deepB1', now=500)
        said = wa.encounter(c, 'room_stalled', 'deepB1', now=900)       # Back: the next way at once.
        self.assertIn('more miners', said)
        self.assertEqual(wa.learned()['room_stalled']['urgent']['failed'], 1)
        self.assertNotIn('worked', [k for k, v in wa.learned()['room_stalled']['urgent'].items() if v])

    def test_a_room_marked_afresh_has_not_moved(self):
        """0.100.414: eight tiles of three hallways stood undug a season, 'marked afresh' three times, and each time praised."""
        records = {'array3': {'status': 'digging', 'left': 8, 'placed': 0, 'built': 0}}
        c = controller({'rooms': {'rooms': records}}, {'way': 'remark', 'reason': 'x'})
        wa.encounter(c, 'room_stalled', 'array3', {'score': 8}, now=0)
        self.assertNotIn('array3', records)
        self.assertIsNone(wa.resolve(c, 'room_stalled', 'array3', now=100))          # its clock starts anew, but it has not moved
        records['array3'] = {'status': 'digging', 'left': 8, 'placed': 0, 'built': 0}
        self.assertIsNone(wa.resolve(c, 'room_stalled', 'array3', now=200))
        for k in range(3):
            wa.encounter(c, 'room_stalled', 'array3', {'score': 8}, now=6000 + k)      # stalled again: it failed
        self.assertEqual(wa.learned()['room_stalled']['remark'], {'worked': 0, 'failed': 1})
        records['array3']['left'] = 3
        self.assertIsNotNone(wa.resolve(c, 'room_stalled', 'array3', now=9000))       # now it has

    def test_every_way_tried_tells_once_and_waits_a_season(self):
        c = controller({})
        wa.encounter(c, 'stall', 'service:x', now=0)
        for k in range(3):
            wa.encounter(c, 'stall', 'service:x', now=3000 + k)
        for k in range(2):
            wa.encounter(c, 'stall', 'service:x', now=3000 + 7 * 1200 + k)
        said = wa.encounter(c, 'stall', 'service:x', now=3000 + 7 * 1200 + 2)
        self.assertIn('every way round', said)
        self.assertIsNone(wa.encounter(c, 'stall', 'service:x', now=3000 + 8 * 1200))
        self.assertIsNotNone(wa.encounter(c, 'stall', 'service:x', now=3000 + 7 * 1200 + 2 + wa.AGAIN))

    def test_troubles_are_read_from_the_game_state(self):
        skills = {'rooms': {'rooms': {'mine4': {'status': 'done'}, 'mine5': {'status': 'flooded'},
                                      'hall2': {'status': 'digging', 'left': 9}},
                            'progress': {'hall2': {'status': 'digging', 'at': 0, 'still': 5}}},
                  'food': {'food': 10}, 'resilience': {'last': {'drink': 500}}}
        c = controller(skills)
        found = wa.troubles(c, {'year': 0, 'tick': 5000, 'citizens': 20})
        self.assertNotIn(('mine_blocked', 'mine5'), found)            # Only once it has stood three days.
        self.assertIn(('mine_blocked', 'mine5'), wa.troubles(c, {'year': 0, 'tick': 5000 + 3600, 'citizens': 20}))
        self.assertIn(('room_stalled', 'hall2'), found)
        self.assertIn(('food_short', 'fort'), found)
        self.assertNotIn(('drink_short', 'fort'), found)

    def test_a_wet_gallery_keeps_its_shaft(self):
        c = controller({'rooms': {'rooms': {'mine4': {'status': 'done'}, 'mine8': {'status': 'flooded', 'left': 12}},
                                  'mine_bypass': {'level': 4, 'x': 1, 'y': 2}}})
        with self.assertRaises(RuntimeError):
            wa.new_shaft(c, 'mine8')
        self.assertIn('stair goes on', wa.pass_level(c, 'mine8'))
        self.assertEqual(c.a['skills']['rooms']['rooms']['mine8']['status'], 'skipped')

    def test_a_new_shaft_from_the_last_dry_level(self):
        c = controller({'rooms': {'rooms': {'mine4': {'status': 'done'}, 'mine5': {'status': 'flooded', 'aquifer_level': True, 'left': 0}},
                                  'mine_bypass': {'level': 4, 'x': 1, 'y': 2}}})
        said = wa.new_shaft(c, 'mine5')
        self.assertIn('mine4', said)
        self.assertEqual(c.a['skills']['rooms']['bypass_abandoned'][0]['x'], 1)
        self.assertNotIn('mine_bypass', c.a['skills']['rooms'])


if __name__ == '__main__':
    unittest.main()


class KitTests(unittest.TestCase):
    def test_soldiers_without_armour_and_no_fuel_is_a_trouble(self):
        skills = {'supply': {'metal': {'fuel': 6, 'iron_bars': 105, 'kit': {'iron_battle_axe': 12, 'iron_helm': 0}}},
                  'defence': {'squad': {'members': 40}}}
        c = controller(skills)
        self.assertNotIn(('kit_short', 'squads'), wa.troubles(c, {'year': 0, 'tick': 0, 'citizens': 140}))
        skills['supply']['metal']['kit']['iron_battle_axe'] = 20     # Still being made: no trouble.
        self.assertNotIn(('kit_short', 'squads'), wa.troubles(c, {'year': 0, 'tick': 2000, 'citizens': 140}))
        self.assertIn(('kit_short', 'squads'), wa.troubles(c, {'year': 0, 'tick': 2000 + 2400, 'citizens': 140}))

    def test_forging_comes_before_smelting(self):
        import fortress_metal as fm
        c = SimpleNamespace(a={'skills': {'rooms': {'rooms': {'deep_hall': {'status': 'done'}}},
                                          'supply': {'metal': {'fuel': 3, 'iron_bars': 105, 'ores': {'MAGNETITE': 50},
                                                               'kit': {}, 'picks': 30, 'miners': 10}, 'jobs': {}},
                                          'defence': {'squad': {'members': 10}}}})
        with patch.object(fm, 'members', return_value=10):
            want = fm.wants(c, {'citizens': 60, 'logs': 300})
        self.assertFalse(any(k.startswith('smelt_') for k in want))       # Three fuel, three forgings.
        self.assertEqual(sum(v for k, v in want.items() if k.startswith('iron_')), 3)


class BedTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.p = patch.object(wa, 'LEARNED', Path(self.dir.name) / 'learned.json')
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.dir.cleanup()

    def test_beds_short_after_three_days_brings_an_overflow_dormitory(self):
        skills = {'rooms': {'rooms': {'mine1': {'status': 'done'}, 'homes1': {'status': 'done', 'slots': 32}}}}
        c = controller(skills)
        snap = {'year': 0, 'tick': 0, 'citizens': 100}
        self.assertNotIn(('beds_short', 'fort'), wa.troubles(c, snap))
        found = wa.troubles(c, dict(snap, tick=3600))
        self.assertIn(('beds_short', 'fort'), found)
        said = wa.encounter(c, 'beds_short', 'fort', now=3600)
        self.assertIn('overflow dormitory', said)
        self.assertEqual(skills['rooms']['overflow_dorms'], [1])

    def test_the_overflow_dormitory_keeps_off_the_stair_and_gallery(self):
        import fortress_rooms as fr
        qp = {'start': {'x': 95, 'y': 86, 'z': 150}, 'quarry_z': 145, 'mine_z': 139}
        room = fr.overflow_dorm(qp, 1, 145)
        self.assertTrue(all(t['z'] == 138 for t in room['tiles']))
        self.assertTrue(all(t['x'] != 95 and t['y'] != 86 for t in room['tiles']))
        self.assertEqual(len(room['furniture']), 20)
        self.assertEqual(room['zones'][0]['code'], 'D')
