"""The manor with private dining rooms (0.100.348; owner 2026-12-21 22:13)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))
import unittest
from collections import Counter

import fortress_floorplans as fp
import fortress_levelplan as lp
import fortress_layout_rules as lr
from test_fortress_floorplans import skills, every_floor


def manor_skills(suites=None):
    sk = skills()
    sk['floors'] = {'plans': {'rulers': {'plan': 'manor_dining', 'nw': True}}}
    sk['rooms']['noble_suites'] = suites or {}
    return sk


class ManorDining(unittest.TestCase):
    def test_the_plan_keeps_the_rules(self):
        g = fp.make('manor_dining')
        self.assertEqual(lp.check(g), [])
        self.assertEqual(lp.nw_problems(g), [])
        kinds = Counter(s['kind'] for s in lp.slots(g))
        self.assertEqual((kinds['R'], kinds['D']), (8, 8))

    def test_new_rulers_floors_get_it_and_the_old_manor_is_kept(self):
        self.assertEqual(fp.POOLS['rulers'][0], 'manor_dining')
        self.assertNotIn('manor', fp.POOLS['rulers'])
        self.assertEqual(lp.check(fp.make('manor')), [])          # floors that chose it are laid as before

    def test_every_resident_has_a_furnished_dining_room_of_their_own(self):
        rooms = every_floor(manor_skills({'city_rulers1:0': {'unit': 101, 'code': 'MANAGER'}}))
        rulers = [rooms['city_rulers%d' % i] for i in range(1, 5)]
        dining = [z for r in rulers for z in r['zones'] if z['type'] == 'DiningHall']
        self.assertEqual(len(dining), 8)
        self.assertTrue(all((z['w'], z['h']) == (5, 5) for z in dining))
        self.assertEqual([z.get('owner') for z in rulers[0]['zones'] if z['type'] == 'DiningHall'][0], 101)
        furniture = Counter(f['type'] for r in rulers for f in r['furniture'])
        self.assertEqual((furniture['Table'], furniture['Chair'], furniture['Statue']), (16, 16, 32))   # a table and chair in each fine room too
        self.assertEqual(lr.zone_breaches(rooms), [])
        self.assertEqual(lr.strict(rooms), ([], []))

    def test_the_dining_room_is_floored_like_the_fine_room(self):
        rooms = every_floor(manor_skills())
        r = rooms['city_rulers1']
        blocks = {(t['x'], t['y'], t['z']) for t in r['blocks']}
        z = next(z for z in r['zones'] if z['type'] == 'DiningHall')
        self.assertTrue(all((x, y, z['z']) in blocks for x in range(z['x'], z['x'] + 5) for y in range(z['y'], z['y'] + 5)))


if __name__ == '__main__':
    unittest.main()
