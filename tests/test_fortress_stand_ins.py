import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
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


class QuarterStairTests(unittest.TestCase):
    def test_quarter_laid_below_the_shaft_takes_the_stair_from_the_shaft(self):
        from fortress_rooms import quarter_stair_top
        # Brassvessels: shaft stair ends on 146, quarter laid on 145.
        self.assertEqual(quarter_stair_top({'quarry_z': 145, 'stair_from': 146}, 145), 146)
        self.assertEqual(quarter_stair_top({'quarry_z': 145}, 145), 145)
        self.assertEqual(quarter_stair_top({'quarry_z': 145, 'stair_from': 140}, 145), 145)

    def test_first_level_gets_a_stair_down_from_the_shaft(self):
        from fortress_quarter import Quarter
        q = Quarter({})
        col = q.stairs({'x': 95, 'y': 86}, 145, 0, 146)
        self.assertEqual([(t['z'], t['dig']) for t in col], [(146, 'DownStair'), (145, 'UpStair')])
