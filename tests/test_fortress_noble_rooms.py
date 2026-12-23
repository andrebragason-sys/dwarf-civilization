import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
"""0.100.436: a noble's dining room and tomb in the main fortress, where no city can come."""
import unittest

import fortress_quarter as fq
import fortress_rooms as rooms

BARON = {'id': 1, 'code': 'BARON', 'office': 500, 'bedroom': 500, 'dining': 500, 'tomb': 500, 'boxes': 2, 'cabinets': 1, 'racks': 1, 'stands': 1}
SHERIFF = {'id': 2, 'code': 'SHERIFF', 'dining': 100, 'boxes': 1}


class Nobles(unittest.TestCase):
    def fort(self):
        return {'rooms': {'quarter_mode': True, 'rooms': {'deep_hall': {'status': 'done'}, 'mine1': {'status': 'breached'}}}}

    def test_each_post_gets_what_it_asks_and_a_lost_post_frees_the_table(self):
        s = self.fort()
        got = rooms.assign_quarter_nobles(s, {'officers': [BARON, SHERIFF, {'id': 3, 'code': 'MANAGER', 'office': 1}]})
        self.assertEqual({n: (v['unit'], v['kind']) for n, v in got.items()}, {'noble1': (1, 'dining'), 'noble2': (1, 'tomb'), 'noble3': (2, 'dining')})
        got = rooms.assign_quarter_nobles(s, {'officers': [BARON, dict(SHERIFF, id=4)]})
        self.assertEqual(got['noble3']['unit'], 4)
        self.assertEqual(len(got), 3)
        s['rooms']['rooms']['mine1']['status'] = 'done'          # a city may come: the manors are there
        self.assertEqual(rooms.assign_quarter_nobles({'rooms': {'quarter_mode': True, 'rooms': {}}}, {'officers': [BARON]}), {})

    def test_the_rooms_are_owned_and_furnished(self):
        s = self.fort()
        rooms.assign_quarter_nobles(s, {'officers': [BARON]})
        memory = dict(s['rooms'], quarter={'levels': [], 'given': {}, 'cores': True})
        q = fq.quarter_of(memory)
        for n in ('deep_hall', 'noble1', 'noble2'):
            self.assertTrue(q.give(n, lambda k: ('A', 't', 'L')))
        recs = q.records({'x': 112, 'y': 119, 'z': 46}, 44, 45)
        self.assertEqual([(recs[n]['zones'][0]['type'], recs[n]['zones'][0]['owner']) for n in ('noble1', 'noble2')], [('DiningHall', 1), ('Tomb', 1)])
        kinds = [f['type'] for f in recs['noble1']['furniture']]
        self.assertEqual({k: kinds.count(k) for k in set(kinds)}, {'Door': 1, 'Table': 1, 'Chair': 1, 'Box': 2, 'Cabinet': 1, 'Weaponrack': 1, 'Armorstand': 1, 'Statue': 2})
        spots = [(f['x'], f['y']) for f in recs['noble1']['furniture']]
        self.assertEqual(len(spots), len(set(spots)))
        self.assertEqual([f['type'] for f in recs['noble2']['furniture']].count('Coffin'), 1)


if __name__ == '__main__':
    unittest.main()
