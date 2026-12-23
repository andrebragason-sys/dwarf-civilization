import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import types
import unittest

import fortress_world as fw


def squad(i, ready, members=10, volunteers=False):
    return {'id': i, 'name': 'S%d' % i, 'members': members, 'on_map': members, 'ready': ready, 'volunteers': volunteers}


WORLD = {'squads': [squad(1, 10), squad(2, 10), squad(3, 10), squad(4, 8), squad(5, 0, volunteers=True), squad(6, 10)],
         'sites': [{'id': 10, 'name': 'Beakvigor', 'type': 'Town', 'distance': 118, 'kind': 'enemy', 'civ': 'Feasts', 'civ_id': 1053},
                   {'id': 11, 'name': 'Netwatchful', 'type': 'Fortress', 'distance': 118, 'kind': 'no_contact', 'civ': 'Guild', 'civ_id': 7},
                   {'id': 12, 'name': 'Aquagorges', 'type': 'PlayerFortress', 'distance': 71, 'kind': 'unoccupied', 'civ_id': -1},
                   {'id': 13, 'name': 'Sly town', 'type': 'Town', 'distance': 120, 'kind': 'peace', 'civ': 'Sly', 'civ_id': 1003}],
         'civs': [{'id': 1053, 'relation': 'war'}, {'id': 1003, 'relation': 'peace'}]}


class WorldCouncilTest(unittest.TestCase):
    def test_two_geared_squads_stay_home(self):
        free = fw.free_squads(WORLD)
        self.assertEqual([s['id'] for s in free], [3, 6])   # 1,2,3,6 fully geared; 1 and 2 kept; volunteers and 4 never

    def test_attacks_only_on_peoples_at_war(self):
        t = fw.targets(WORLD)
        self.assertEqual([s['id'] for s in t['raid']], [10])
        self.assertEqual({s['id'] for s in t['tribute_once']}, {10, 11, 13})
        self.assertEqual([s['id'] for s in t['explore']], [12])

    def test_empty_places_are_explored_and_nobody_is_asked_there(self):
        world = dict(WORLD, sites=[dict(s, people=0 if s['id'] == 11 else 50) for s in WORLD['sites']], missing=[{'id': 'missing:0', 'name': 'Urist'}])
        t = fw.targets(world)
        self.assertEqual([s['id'] for s in t['explore']], [11])
        self.assertEqual({s['id'] for s in t['tribute_once']}, {10, 13})
        self.assertEqual(t['rescue'][0]['name'], 'Urist')

    def test_a_place_found_empty_is_not_asked_again(self):
        types, open_ = fw.offered({'empty': [10]}, WORLD)
        self.assertNotIn('raid', types)
        self.assertIn(10, [s['id'] for s in open_['explore']])

    def test_untried_first_and_settled(self):
        types, open_ = fw.offered({'tried': {'raid': 1}}, WORLD)
        self.assertEqual(types[-1], 'raid')
        free = fw.free_squads(WORLD)
        a = fw.settle({'mission': 'raid', 'target_site': '13', 'squads': 5}, types, open_, free, WORLD['civs'], {})
        self.assertEqual((a['mission'], a['target_site'], a['squads']), ('raid', '10', 2))  # a peaceful town is no raid target
        self.assertEqual(a['peoples'], {'1053': 'hostile', '1003': 'wary'})

    def test_the_rule_tries_every_kind(self):
        types, open_ = fw.offered({}, WORLD)
        free = fw.free_squads(WORLD)
        a = fw.settle({'mission': 'none'}, types, open_, free, WORLD['civs'], {'idle_seasons': 1})
        self.assertEqual(a['mission'], types[0])
        self.assertEqual(a['by_rule'], 'every kind of mission in time')
        b = fw.settle({'mission': 'raid'}, types, open_, [], WORLD['civs'], {})
        self.assertEqual(b['mission'], 'none')   # no squad free, no mission

    def test_slot_is_the_second_half_of_the_second_month(self):
        self.assertTrue(fw.in_slot({'year': 276, 'tick': fw.MONTH + fw.HALF + 5}))
        self.assertFalse(fw.in_slot({'year': 276, 'tick': 100}))


if __name__ == '__main__':
    unittest.main()
