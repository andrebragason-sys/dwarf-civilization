import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from types import SimpleNamespace

from fortress_stocks import STALL, count_spec, wants


def controller(skills=None):
    return SimpleNamespace(a={'skills': skills or {}})


class StockTableTests(unittest.TestCase):
    def full(self):
        return {s: 99 for s in count_spec()}

    def test_refills_to_one_and_a_half_times_the_need(self):
        free = self.full()
        free['door'] = 0
        want, stalled = wants(controller(), {'free': free, 'citizens': 10, 'logs': 50}, 0)
        self.assertEqual(want, {'door': 5})  # need 2, refill to 3; 0.100.192: the floor of twenty, five at a time.
        self.assertEqual(stalled, [])

    def test_stone_furniture_where_there_is_stone(self):
        free = self.full()
        free['door'] = free['chest'] = free['bed'] = 0
        want, _ = wants(controller(), {'free': free, 'citizens': 10, 'logs': 0, 'hard_boulders': 30}, 0)
        self.assertEqual(want['stone_door'], 5)   # The stoneworkers make doors and chests, even with no wood...
        self.assertIn('stone_chest', want)
        self.assertNotIn('door', want)
        self.assertNotIn('bed', want)             # ...and beds wait for logs.

    def test_per_dwarf_needs_grow_with_the_fort(self):
        free = self.full()
        free['barrel'] = 12   # 0.100.179: empty barrels; ten kept ready plus a tenth of the fort.
        self.assertEqual(wants(controller(), {'free': free, 'citizens': 5, 'logs': 50}, 0)[0], {})  # need 11
        self.assertEqual(wants(controller(), {'free': free, 'citizens': 40, 'logs': 50}, 0)[0], {'barrel': 9})  # need 14, refill to 21

    def test_conditional_stocks_wait_for_their_condition(self):
        free = self.full()
        free['crafts'] = free['mechanism'] = 0
        self.assertEqual(wants(controller(), {'free': free, 'citizens': 5, 'logs': 50}, 0)[0], {})
        c = controller({'trade': {'depot': {'built': True}}})
        want = wants(c, {'free': free, 'citizens': 5, 'logs': 50, 'hard_boulders': 2}, 0)[0]
        self.assertEqual(want, {'stone_crafts': 26, 'mechanism': 5})  # Stone trinkets, four for ten dwarves (0.91.0).

    def test_no_counts_no_guesses_and_no_wood_no_wooden_jobs(self):
        self.assertEqual(wants(controller(), {'citizens': 5}, 0), ({}, []))
        free = self.full()
        free['bed'] = free['mechanism'] = 0
        want = wants(controller(), {'free': free, 'citizens': 5, 'logs': 2, 'hard_boulders': 1}, 0)[0]
        self.assertEqual(want, {'mechanism': 5})

    def test_a_stock_with_waiting_jobs_and_no_new_items_is_reported_once(self):
        free = self.full()
        free['table'] = 0
        c = controller({'supply': {'jobs': {'table': 2}}})
        state = {'free': free, 'citizens': 5, 'logs': 50}
        self.assertEqual(wants(c, state, 0)[1], [])
        self.assertEqual(wants(c, state, STALL)[1], ['table'])
        self.assertEqual(wants(c, state, 2 * STALL)[1], [])  # Reported once.

    def test_a_busy_workshop_is_not_a_stall(self):
        free = self.full()
        free['table'] = free['door'] = 0
        c = controller({'supply': {'jobs': {'table': 2, 'door': 2}}})
        self.assertEqual(wants(c, {'free': free, 'citizens': 5, 'logs': 50}, 0)[1], [])
        free = dict(free, door=1)  # The carpenter made a door meanwhile: tables are waiting, not stuck.
        self.assertEqual(wants(c, {'free': free, 'citizens': 5, 'logs': 50}, STALL - 10)[1], [])
        self.assertEqual(wants(c, {'free': free, 'citizens': 5, 'logs': 50}, STALL + 10)[1], [])

    def test_floor_of_twenty_and_base_of_ten(self):
        free = self.full()
        free.update(jug=0, splint=12, plant_cloth=2, plant_thread=3, thread_plants=0, leather=3, silk_cloth=4)
        want = wants(controller(), {'free': free, 'citizens': 5, 'logs': 50, 'hard_boulders': 9}, 0)[0]
        self.assertEqual(want['jug'], 5)          # Nothing set: twenty, five at a time.
        self.assertEqual(want['splint'], 5)
        self.assertEqual(want['weave_plant'], 13)  # Plant thread in store: cloth up to fifteen (ten and half again).
        self.assertEqual(want['weave_silk'], 11)
        self.assertNotIn('process_thread', want)   # No thread plants: nothing to make thread of.
        import fortress_stocks as fs
        c = controller()
        fs.wants(c, {'free': free, 'citizens': 5, 'logs': 50}, 0)
        self.assertIn('leather', c.a['skills']['stocks']['lacking'])
        self.assertIn('plant_thread', c.a['skills']['stocks']['lacking'])

    def test_owner_set_stocks_keep_their_amounts(self):
        free = self.full()
        free['wheelbarrow'] = 10
        free['barrel'] = 12
        want = wants(controller(), {'free': free, 'citizens': 5, 'logs': 50}, 0)[0]
        self.assertNotIn('wheelbarrow', want)
        self.assertNotIn('barrel', want)


if __name__ == '__main__':
    unittest.main()


class AcquireTests(unittest.TestCase):
    def test_trinkets_keep_coming_while_dwarves_cannot_acquire(self):
        import fortress_stocks as fs

        class C:
            a = {'skills': {'moods': {'last': {'needs': [['AcquireObject', 81], ['BeWithFriends', 78]]}}}}
        self.assertTrue(fs.acquiring(C(), 103))
        C.a = {'skills': {'moods': {'last': {'needs': [['AcquireObject', 5]]}}}}
        self.assertFalse(fs.acquiring(C(), 103))


if __name__ == '__main__':
    unittest.main()
