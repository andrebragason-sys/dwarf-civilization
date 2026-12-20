import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.97: the deep floors on the owner's approved plans, and the stair standard."""
import copy
import unittest

import fortress_floorplans as fp
import fortress_levelplan as lp
from fortress_layout_rules import strict


def skills(traits=None, shape=None, guilds=('MASON', 'CARPENTER', 'JEWELER', 'BOWYER', 'WEAVER')):
    s = {'quarry': {'plan': {'start': {'x': 100, 'y': 100, 'z': 129}, 'quarry_z': 123, 'mine_z': 117}},
         'rooms': {'quarter_mode': 'full', 'rooms': {}},
         'city': {'site': {'top_z': 100, 'bottom_z': 96}, 'traits': traits or {},
                  'style': {'plan': 'cross', 'heart': 'tavern', 'hall': 3, 'hospital': 'large', 'guarded': True, 'rulers': 'apart'}},
         'petitions': {'guilds': list(guilds)},
         'greatworks': {'chosen': [{'slot': i, 'key': k} for i, k in enumerate(('statue_garden', 'feast_hall', 'great_forge', 'mausoleum'))]},
         'justice': {}}
    if shape:
        s['burial'] = {'shape': shape}
    return s


def every_floor(sk):
    from fortress_rooms import special_floors
    return special_floors(sk)


class Plans(unittest.TestCase):
    def test_every_plan_keeps_the_rules_and_the_stair_standard(self):
        for key in list(lp.PLANS) + list(fp.NEW):
            self.assertEqual(lp.check(fp.make(key)), [], key)

    def test_the_stair_hall_is_checked(self):
        g = fp.make('forum')
        sx, sy = lp.stair_of(g)
        g[sy + 1][sx + 1] = '#'
        self.assertTrue(lp.stair_breaches(g))
        self.assertEqual(lp.second_stair(fp.make('vaults')), (lp.stair_of(fp.make('vaults'))[0] + 1, lp.stair_of(fp.make('vaults'))[1] + 1))

    def test_every_floor_has_new_plans_that_fit(self):
        for floor, pool in fp.POOLS.items():
            fitting = [k for k in pool if fp.fits(k, floor)]
            self.assertTrue(any(k in fp.NEW for k in fitting), floor)

    def test_necropolis_for_every_shape(self):
        from fortress_burial import ORDER
        for kind in ORDER:
            g = fp.necropolis(kind)
            self.assertEqual(lp.check(g), [], kind)
            self.assertEqual(sum(1 for s in lp.slots(g) if s['kind'] == 'T'), fp.CRYPTS)


class Floors(unittest.TestCase):
    def test_all_deep_floors_keep_the_rules(self):
        from fortress_burial import ORDER
        for kind in ORDER:
            for traits in ({}, {'ORDERLINESS': 80}, {'GREGARIOUSNESS': 80}, {'IMMODESTY': 80}):
                rooms = every_floor(skills(traits, kind))
                opened, touching = strict(rooms)
                self.assertEqual((opened, touching), ([], []), (kind, traits))

    def test_room_names_kept(self):
        rooms = every_floor(skills())
        for n in ['city_streets%d' % i for i in range(1, 6)] + ['city_shops%d' % i for i in range(1, 5)] + \
                ['city_store%d' % i for i in range(1, 5)] + ['city_homes%d' % i for i in range(1, 5)] + \
                ['city_rulers%d' % i for i in range(1, 5)] + ['city_soap', 'city_goods', 'city_tavern', 'city_hospital',
                                                             'great_streets', 'great1', 'great4', 'civic_streets', 'civic_jail',
                                                             'civic_dump', 'guild_streets', 'civic_dump2', 'civic_guild5',
                                                             'burial_streets', 'burial_hall', 'burial_catacomb', 'burial_crypt6', 'drill_hall']:
            self.assertIn(n, rooms)
        self.assertEqual(sum(len(rooms['city_homes%d' % i]['cells']) for i in range(1, 5)), 48)
        self.assertEqual(sum(1 for f in rooms['city_shops1']['furniture'] if f['type'] != 'Door'), 6)
        self.assertEqual(len(rooms['burial_crypt1']['zones']), 49)
        self.assertEqual(len(rooms['burial_catacomb']['zones']), 196)
        self.assertEqual(len(rooms['city_rulers1']['for']), 2)

    def test_stairs_line_up_through_the_stack(self):
        rooms = every_floor(skills())
        mains, seconds = set(), {}
        for n in ('city_streets1', 'city_streets5', 'great_streets', 'civic_streets', 'burial_streets', 'guild_streets', 'drill_hall'):
            st = [t for t in rooms[n]['tiles'] if t.get('dig')]
            mains.add((st[0]['x'], st[0]['y']))
            seconds[st[1]['z']] = (st[1]['x'], st[1]['y'], st[1]['dig'])
        self.assertEqual(mains, {(100, 100)})
        self.assertEqual({v[:2] for v in seconds.values()}, {(101, 101)})
        self.assertEqual(seconds[105][2], 'DownStair')
        self.assertEqual(seconds[96][2], 'UpStair')

    def test_the_stack_goes_below_an_aquifer(self):
        # 0.100.157: the five levels over the city are an aquifer (Brassvessels): great works to drill hall go below.
        import fortress_city as fc
        from fortress_rooms import MINES
        sk = skills()
        for z in range(101, 106):
            sk['rooms']['rooms'][MINES[117 - z - 1]] = {'status': 'done', 'aquifer_level': True}
        self.assertFalse(fc.stack_above(sk))
        self.assertEqual([fc.stack_z(sk, k) for k in range(1, 6)], [95, 94, 93, 92, 91])
        self.assertEqual(fp.stack(sk), (100, 91))

    def test_no_floor_in_a_cavern(self):
        # 0.100.158: a cavern met at z93 (Brassvessels: z123): no floor below z95, the second stair stops at the last one.
        import fortress_city as fc
        from fortress_rooms import MINES
        sk = skills()
        for z in range(101, 106):
            sk['rooms']['rooms'][MINES[117 - z - 1]] = {'status': 'done', 'aquifer_level': True}
        sk['rooms']['rooms'][MINES[117 - 93 - 1]] = {'status': 'breached', 'breach': 'a cavern'}
        self.assertEqual(fc.cavern_top(sk), 93)
        self.assertEqual([fc.stack_z(sk, k) for k in range(1, 6)], [95, None, None, None, None])
        self.assertEqual(fp.stack(sk), (100, 95))

    def test_old_floors_kept_once_begun(self):
        sk = skills()
        sk['rooms']['rooms']['city_streets1'] = {'status': 'done'}
        self.assertEqual(fp.version(sk, 'city'), 1)
        self.assertEqual(fp.version(sk, 'civic'), 2)
        rooms = every_floor(sk)
        self.assertIn('city', (rooms['city_streets1']))

    def test_plan_kept(self):
        sk = skills({'ORDERLINESS': 80})
        first = fp.plan_for(sk, 'homes')
        sk['city']['traits'] = {'GREGARIOUSNESS': 90}
        self.assertEqual(fp.plan_for(sk, 'homes'), first)

    def test_jail_has_a_door(self):
        sk = skills()
        sk['justice'] = {'jail_z': 90, 'citizens': 60}
        from fortress_justice import layout
        rooms = layout(sk)
        (rec,) = rooms.values()
        self.assertTrue(any(f['type'] == 'Door' for f in rec['furniture']))
        self.assertEqual(strict(rooms), ([], []))

    def test_quartered_fort_gets_its_deep_floors(self):
        from fortress_rooms import special_floors
        rooms = special_floors(skills(), 117)
        self.assertIn('city_streets1', rooms)
        self.assertIn('drill_hall', rooms)


if __name__ == '__main__':
    unittest.main()
