"""Merchants who never leave (0.100.479)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_caravan as fc

DEPOT = {'id': 5, 'x': 122, 'y': 130, 'z': 47}


class Caravan(unittest.TestCase):
    def setUp(self):
        self.events, self.asked = [], []
        self.c = SimpleNamespace(a={'skills': {}}, steward=object(), loop=SimpleNamespace(event=lambda k, **d: self.events.append(k), save=lambda: None))
        self.world = {'overdue': 1, 'here': 0, 'merchants': 8, 'goods': 153, 'depot': DEPOT}

    def day(self, d):
        def ask(steward, snapshot, mode, **more):
            self.asked.append((mode, more.get('at')))
            return dict(self.world, **({'done': 'marked'} if mode == 'down' else {'placed': True} if mode == 'up' else {}))
        with mock.patch.object(fc, 'ask', ask), mock.patch.object(fc, 'idle', return_value=False):
            return fc.step(self.c, {'year': 1, 'tick': 1200 * d, 'save': 's', 'site': 1})

    def test_the_depot_goes_down_and_up_again(self):
        self.day(1)
        self.day(7)
        self.assertEqual(self.events, ['caravan_overdue'])
        self.assertIn('taken down', self.day(9))
        self.assertTrue(fc.depot_is_down(self.c.a['skills']))
        self.day(10)                                          # the masons have not come yet
        self.world.update(depot=None)
        self.day(11)                                          # the merchants are on their way
        self.assertNotIn('up', [m for m, _ in self.asked])
        self.world.update(merchants=0, overdue=0)
        self.assertIn('built again', self.day(12))
        self.assertEqual(self.asked[-1], ('up', {'x': 122, 'y': 130, 'z': 47}))
        self.assertFalse(fc.depot_is_down(self.c.a['skills']))

    def test_merchants_who_are_still_welcome(self):
        self.world['here'] = 1                                # another caravan is trading
        for d in range(1, 30, 2):
            self.day(d)
        self.assertEqual(self.events, [])
        self.world.update(here=0, merchants=0)                # and those who left are gone
        self.day(40), self.day(50)
        self.assertEqual({m for m, _ in self.asked}, {'look'})


class Corner(unittest.TestCase):
    def test_built_from_its_corner(self):
        """0.100.480: the middle was given, and two walls stood in the way."""
        self.assertIn('x=p.at.x-2,y=p.at.y-2', fc.SOURCE)


if __name__ == '__main__':
    unittest.main()
