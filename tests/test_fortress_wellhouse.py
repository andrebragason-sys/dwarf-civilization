import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.87: a well house dug from inside the fort, the room above the aquifer, the stair opposite the door."""
import tempfile
import unittest
from unittest import mock
from pathlib import Path
from types import SimpleNamespace

import fortress_wellhouse as wh

SKILLS = {'core': {'plan': {'start': {'x': 49, 'y': 46, 'z': 129}, 'dir': [1, 0], 'z': 128}},
          'quarry': {'plan': {'sealed': [126, 125], 'quarry_z': 123,
                              'log': ['aquifer at level 126', 'sealed level 126', 'aquifer at level 125']}}}


class NoHold(unittest.TestCase):
    """The tests run as if no hold file were in the fort's folder."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._root = wh.ROOT
        wh.ROOT = Path(self._tmp.name)

    def tearDown(self):
        wh.ROOT = self._root
        self._tmp.cleanup()


class Loop:
    def __init__(self):
        self.events = []

    def event(self, kind, **kw):
        self.events.append((kind, kw))

    def save(self):
        pass


class WellHouse(NoHold):
    def setUp(self):
        super().setUp()
        self.plan = wh.plan_for(SKILLS)

    def test_room_one_level_above_the_aquifer(self):
        self.assertEqual((self.plan['aquifer_top'], self.plan['W']), (126, 127))
        self.assertTrue(all(t['z'] == 127 for t in self.plan['room']))
        shallow = {k: dict(v) for k, v in SKILLS.items()}
        shallow['quarry'] = {'plan': {'sealed': [128]}}
        self.assertIsNone(wh.plan_for(shallow))            # No room for a well above the aquifer.

    def test_the_owners_comb_and_sump_are_the_template(self):
        self.assertEqual(len(self.plan['comb']), len(wh.TEMPLATE['aquifer']))
        self.assertTrue(all(t['z'] == 126 for t in self.plan['comb']))
        self.assertEqual([(t['x'], t['y'], t['z']) for t in self.plan['sump']], [(32, 63, 125), (33, 63, 125), (34, 63, 125)])
        self.assertEqual(self.plan['well'], {'x': 33, 'y': 63})   # Raptorpicks: the well over the sump.
        st = self.plan['stair']
        d = [abs(t['x'] - st['x']) + abs(t['y'] - st['y']) for t in self.plan['comb']]
        self.assertEqual(d, sorted(d))                              # Dug from the stair outward.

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
        stairs = [(t['x'], t['y'], t['z'], t['dig']) for t in access if t.get('dig')]
        self.assertEqual(stairs, [(33, 57, 128, 'DownStair'), (33, 57, 127, 'UpStair')])  # As dug on Raptorpicks.
        self.assertEqual(access[-1], self.plan['door'])

    def test_no_plan_without_an_aquifer_or_a_core(self):
        self.assertIsNone(wh.plan_for({'core': SKILLS['core'], 'quarry': {'plan': {'log': ['stone at level 124']}}}))
        self.assertIsNone(wh.plan_for({'quarry': SKILLS['quarry']}))

    def test_phases_follow_the_owners_order(self):
        p = wh.PHASES
        self.assertEqual(p[:3], ['access', 'room', 'comb'])
        self.assertLess(p.index('sump_stair'), p.index('sump'))
        self.assertLess(p.index('well'), p.index('floor'))
        self.assertLess(p.index('floor'), p.index('smooth'))

    def test_step_plans_then_advances_and_the_old_rule_stands_down(self):
        answers = iter([{'done': True, 'water': 0}])
        real = wh.run
        wh.run = lambda steward, snapshot, plan, phase, act, started=False: next(answers)
        try:
            c = SimpleNamespace(a={'skills': {k: dict(v) for k, v in SKILLS.items()}}, loop=Loop(), steward=None, dry_run=False)
            snap = lambda t: {'year': 250, 'tick': t, 'save': 's', 'site': 2188}
            self.assertIn('level -2', wh.step(c, snap(1000)))  # Counted from the surface (owner 2026-12-13).
            self.assertTrue(wh.active(c.a['skills']))
            self.assertIn('next, the well room', wh.step(c, snap(1500)))
            self.assertEqual(c.a['skills']['wellhouse']['phase'], 'room')
        finally:
            wh.run = real


if __name__ == '__main__':
    unittest.main()


class OldPlan(NoHold):
    def test_a_dug_v2_chamber_goes_straight_to_the_well(self):
        real = wh.run
        wh.run = lambda *a, **k: {'done': False}
        try:
            skills = {k: dict(v) for k, v in SKILLS.items()}
            skills['wellhouse'] = {'plan': {'v': 2, 'W': 128}, 'phase': 'deep_1'}
            c = SimpleNamespace(a={'skills': skills}, loop=Loop(), steward=None, dry_run=False)
            wh.step(c, {'year': 256, 'tick': 5000, 'save': 's', 'site': 2188})
            self.assertEqual((skills['wellhouse']['plan']['W'], skills['wellhouse']['phase']), (127, 'well'))
        finally:
            wh.run = real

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


class Levels(unittest.TestCase):
    def test_levels_are_counted_from_the_surface(self):
        from fortress_rules import level_name
        import fortress_rules
        with mock.patch.object(fortress_rules, 'ELEVATION_OFFSET', None):   # before the game has been asked
            self.assertEqual(level_name(128, 129), 'level -1')
            self.assertEqual(level_name(129, 129), 'level 0')
        with mock.patch.object(fortress_rules, 'ELEVATION_OFFSET', -129):   # 0.100.295: the game's Elevation
            self.assertEqual(level_name(115, 151), 'elevation -14')
