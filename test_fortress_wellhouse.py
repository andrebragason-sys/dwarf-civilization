"""0.100.87: a well house dug from inside the fort, the room above the aquifer, the stair opposite the door."""
import unittest
from types import SimpleNamespace

import fortress_wellhouse as wh

SKILLS = {'core': {'plan': {'start': {'x': 49, 'y': 46, 'z': 129}, 'dir': [1, 0], 'z': 128}},
          'quarry': {'plan': {'sealed': [126, 125], 'quarry_z': 123,
                              'log': ['aquifer at level 126', 'sealed level 126', 'aquifer at level 125']}}}


class Loop:
    def __init__(self):
        self.events = []

    def event(self, kind, **kw):
        self.events.append((kind, kw))

    def save(self):
        pass


class WellHouse(unittest.TestCase):
    def setUp(self):
        self.plan = wh.plan_for(SKILLS)

    def test_room_two_levels_above_the_aquifer_where_the_fort_allows(self):
        self.assertEqual((self.plan['aquifer_top'], self.plan['W']), (126, 128))
        self.assertTrue(all(t['z'] == 128 for t in self.plan['room']))
        deeper = {k: dict(v) for k, v in SKILLS.items()}
        deeper['quarry'] = {'plan': {'sealed': [120, 119]}}
        self.assertEqual(wh.plan_for(deeper)['W'], 122)     # A stair down to it from the main level.
        shallow = {k: dict(v) for k, v in SKILLS.items()}
        shallow['quarry'] = {'plan': {'sealed': [127]}}
        self.assertEqual(wh.plan_for(shallow)['W'], 128)    # One above when that is all there is.
        self.assertEqual(len(self.plan['room']), 9)

    def test_stair_outside_the_room_opposite_the_door(self):
        room = {(t['x'], t['y']) for t in self.plan['room']}
        door, stair = self.plan['door'], self.plan['stair']
        self.assertNotIn((stair['x'], stair['y']), room)
        cx = sum(x for x, _ in room) / 9
        cy = sum(y for _, y in room) / 9
        # Door and stair on opposite sides of the room's centre, on one line through it.
        self.assertEqual((door['x'] - cx) * (stair['x'] - cx) + (door['y'] - cy) * (stair['y'] - cy) < 0, True)

    def test_lines_far_middle_near_from_the_stair(self):
        stair = self.plan['stair']
        dist = [min(abs(t['x'] - stair['x']) + abs(t['y'] - stair['y']) for t in line) for line in self.plan['lines']]
        self.assertEqual(dist, sorted(dist, reverse=True))
        self.assertEqual(self.plan['well'], self.plan['lines'][0][1])

    def test_way_in_starts_inside_the_fort(self):
        access = self.plan['access']
        self.assertTrue(all(t['z'] <= 128 for t in access))       # Nothing on the surface (129).
        self.assertEqual(access[0]['z'], 128)                       # From the fort's main level.
        self.assertFalse([t for t in access if t.get('dig')])       # Room on the main level: no stair.
        self.assertEqual(access[-1], self.plan['door'])
        deeper = {k: dict(v) for k, v in SKILLS.items()}
        deeper['quarry'] = {'plan': {'sealed': [120]}}
        stairs = [(t['z'], t['dig']) for t in wh.plan_for(deeper)['access'] if t.get('dig')]
        self.assertEqual(stairs[0], (128, 'DownStair'))
        self.assertEqual(stairs[-1], (122, 'UpStair'))

    def test_no_plan_without_an_aquifer_or_a_core(self):
        self.assertIsNone(wh.plan_for({'core': SKILLS['core'], 'quarry': {'plan': {'log': ['stone at level 124']}}}))
        self.assertIsNone(wh.plan_for({'quarry': SKILLS['quarry']}))

    def test_phases_follow_the_owners_order(self):
        p = wh.PHASES
        self.assertEqual(p[:3], ['access', 'room', 'dry'])
        self.assertEqual(p[3:6], ['aq_0', 'aq_1', 'aq_2'])           # Far, middle, near.
        self.assertLess(p.index('stair_down'), p.index('deep_0'))
        self.assertLess(p.index('well'), p.index('smooth'))

    def test_step_plans_then_advances_and_the_old_rule_stands_down(self):
        answers = iter([{'done': True, 'water': 0}])
        real = wh.run
        wh.run = lambda steward, snapshot, plan, phase, act, started=False: next(answers)
        try:
            c = SimpleNamespace(a={'skills': {k: dict(v) for k, v in SKILLS.items()}}, loop=Loop(), steward=None, dry_run=False)
            snap = lambda t: {'year': 250, 'tick': t, 'save': 's', 'site': 2188}
            self.assertIn('level 128', wh.step(c, snap(1000)))
            self.assertTrue(wh.active(c.a['skills']))
            self.assertIn('next, the well room', wh.step(c, snap(1500)))
            self.assertEqual(c.a['skills']['wellhouse']['phase'], 'room')
        finally:
            wh.run = real


if __name__ == '__main__':
    unittest.main()


class OldPlan(unittest.TestCase):
    def test_a_0_100_87_plan_is_planned_again(self):
        real = wh.run
        wh.run = lambda *a, **k: {'done': False}
        try:
            skills = {k: dict(v) for k, v in SKILLS.items()}
            skills['wellhouse'] = {'plan': {'W': 127}, 'phase': 'f1_0'}
            c = SimpleNamespace(a={'skills': skills}, loop=Loop(), steward=None, dry_run=False)
            wh.step(c, {'year': 255, 'tick': 5000, 'save': 's', 'site': 2188})
            self.assertEqual((skills['wellhouse']['plan']['v'], skills['wellhouse']['phase']), (wh.PLAN_VERSION, 'access'))
        finally:
            wh.run = real
