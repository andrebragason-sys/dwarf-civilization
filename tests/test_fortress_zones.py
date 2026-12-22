import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
"""0.100.422 (the owner, 2026-12-22 22:39): zones never lie on top of each other; another zone gets another room."""
import unittest
from types import SimpleNamespace

import fortress_quarter as fq
import fortress_rooms as rooms
import fortress_zones as fz


class Zones(unittest.TestCase):
    def test_every_room_of_the_main_fortress_has_its_own_ground(self):
        q = fq.quarter_of({'quarter': {'levels': [], 'given': {}, 'cores': True}})
        names = ['deep_hall', 'hall2', 'tavern', 'temple', 'hospital', 'library', 'garden', 'jail_hall', 'catacomb', 'beasts', 'offices'] + \
            list(fq.DRILL + fq.MESS + fq.TEMPLES + fq.GRANTED[:3] + fq.MORE_OFFICES[:4]) + ['homes1', 'homes2', 'homes3', 'homes4']
        given = [n for n in names if q.give(n, lambda k: ('A', 't', 'L'))]
        self.assertTrue(set(fq.DRILL) | {'beasts', 'hall2', 'tavern'} <= set(given))
        recs, seen = q.records({'x': 112, 'y': 119, 'z': 46}, 44, 45), {}
        for n in given:
            zones = (recs[n].get('zones') or []) + [c['zone'] for c in recs[n].get('cells') or []]
            for z in zones:
                for x in range(z['x'], z['x'] + z['w']):
                    for y in range(z['y'], z['y'] + z['h']):
                        self.assertNotIn((x, y, z['z']), seen, '%s lies on %s' % (n, seen.get((x, y, z['z']))))
                        seen[x, y, z['z']] = n
        self.assertEqual(recs['drill1']['zones'][0]['type'], 'Barracks')
        self.assertEqual(recs['beasts']['zones'][0]['type'], 'AnimalTraining')

    def test_what_lies_on_another_asks_for_a_room(self):
        self.assertEqual(fz.rooms_wanted({}), {'drill1': False, 'drill2': False, 'drill3': False, 'beasts': False})
        skills = {'squadrooms': {'last': {'squads': 4}}, 'zones': {'waiting': {'AnimalTraining': 1}}}
        self.assertEqual(fz.rooms_wanted(skills), {'drill1': True, 'drill2': True, 'drill3': False, 'beasts': True})
        done = {n: {'status': 'done'} for n in ('deep_hall', 'barracks')}
        m = {'quarter_mode': True, 'rooms': dict(done, barracks={'status': 'flooded'})}
        c = SimpleNamespace(a={'skills': dict(skills, rooms=m, quarry={'status': 'done', 'plan': {'quarry_z': 44}}, core={'status': 'ready'})},
                            loop=SimpleNamespace(event=lambda *a, **k: None))
        want = rooms.wanted(c, {'citizens': 44}, m)
        self.assertTrue({'drill1', 'drill2', 'beasts'} <= set(want))
        self.assertNotIn('drill3', want)


if __name__ == '__main__':
    unittest.main()
