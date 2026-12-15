"""0.100.111: a room of the shallow wing lost to water has its job done in the main fortress."""
import unittest
from types import SimpleNamespace

import fortress_rooms as fr


class Loop:
    def __init__(self):
        self.events = []

    def event(self, kind, **kw):
        self.events.append((kind, kw))


def controller(records):
    skills = {'quarry': {'status': 'quarried', 'plan': {'quarry_z': 146}}, 'core': {'status': 'ready'},
              'rooms': {'rooms': records}}
    return SimpleNamespace(a={'skills': skills}, loop=Loop()), skills


class StandIns(unittest.TestCase):
    def test_main_fortress_starts_though_the_wing_is_flooded(self):
        records = {'dorm2': {'status': 'flooded'}, 'dining': {'status': 'flooded'}, 'pantry': {'status': 'flooded'},
                   'kitchen0': {'status': 'flooded'}}
        c, skills = controller(records)
        memory = skills['rooms']
        names = fr.wanted(c, {'citizens': 8, 'year': 253, 'tick': 1000}, memory)
        self.assertIn('deep_hall', names)
        records['deep_hall'] = {'status': 'done'}
        names = fr.wanted(c, {'citizens': 8, 'year': 253, 'tick': 1000}, memory)
        for n in ('homes1', 'larder', 'tavern', 'kitchens'):
            self.assertIn(n, names)
        self.assertEqual(memory['stand_ins']['larder'], 'pantry')

    def test_no_stand_in_while_the_wing_stands(self):
        c, skills = controller({'dorm2': {'status': 'done'}, 'deep_hall': {'status': 'done'}, 'pantry': {'status': 'done'}})
        names = fr.wanted(c, {'citizens': 8, 'year': 253, 'tick': 1000}, skills['rooms'])
        self.assertNotIn('larder', names)
        self.assertNotIn('tavern', names)


if __name__ == '__main__':
    unittest.main()
