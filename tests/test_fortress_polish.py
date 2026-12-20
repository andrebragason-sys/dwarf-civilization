import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_polish as fp

SNAP = {'save': 'x', 'site': 1, 'year': 264, 'tick': 10000}


def room(n, x=10, y=10, z=100):
    return {'tiles': [{'x': x + i, 'y': y, 'z': z} for i in range(n)] + [{'x': x, 'y': y, 'z': z + 1, 'dig': 'UpStair'}]}


class PolishTests(unittest.TestCase):
    def test_ranks_and_backlog(self):
        self.assertGreater(fp.rank('city_rulers1'), fp.rank('city_temple'))
        self.assertGreater(fp.rank('city_temple'), fp.rank('homes3'))
        self.assertEqual(fp.rank('mine5'), 0)
        self.assertEqual(fp.rank('city_streets1'), 0)
        plan = {'homes1': room(9), 'temple': room(20), 'offices': room(30), 'tavern': room(5), 'mine3': room(4)}
        recs = {n: {'status': 'done'} for n in plan}
        self.assertEqual(fp.backlog(plan, recs, {}), ['offices', 'tavern', 'temple', 'homes1'])
        self.assertEqual(fp.backlog(plan, recs, {'done': ['offices']})[0], 'tavern')
        self.assertEqual(len(fp.inside(plan['temple'])), 20)   # Stairs are not the inside.

    def test_one_room_through_its_phases(self):
        events = []
        c = SimpleNamespace(a={'skills': {}}, steward=None,
                            loop=SimpleNamespace(event=lambda k, **d: events.append(k), save=lambda: None))
        plan = {'temple': room(4)}
        recs = {'temple': {'status': 'done'}}
        ring = [{'x': 9, 'y': 9, 'z': 100}, {'x': 10, 'y': 9, 'z': 100}]
        answers = {'plan': {'ring': ring, 'mat': {'type': 0, 'index': 5, 'name': 'granite'}},
                   'dig': {'standing': 0}, 'build': {'walls': 2, 'of': 2}, 'engrave': {'engraved': 2, 'of': 2}}
        with mock.patch.object(fp, 'run', side_effect=lambda st, sn, phase, **k: answers[phase]), \
                mock.patch.object(fp, 'label', side_effect=lambda n, p: n):
            self.assertIn('temple is next', fp.step(c, SNAP, plan, recs))
            snap = dict(SNAP, tick=SNAP['tick'] + 700)
            self.assertIn('temple is finished: 2 walls of granite blocks, 2 engraved', fp.step(c, snap, plan, recs))
        self.assertEqual(events, ['polish_begun', 'polish_walled', 'polish_done'])
        self.assertEqual(c.a['skills']['polish']['done'], ['temple'])

    def test_too_few_blocks_asks_the_masons(self):
        c = SimpleNamespace(a={'skills': {}}, steward=None, loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        plan = {'temple': room(4)}
        with mock.patch.object(fp, 'run', return_value={'ring': [{'x': 1, 'y': 1, 'z': 1}] * 300, 'mat': None, 'most': 200}):
            self.assertIsNone(fp.step(c, SNAP, plan, {'temple': {'status': 'done'}}))
        self.assertEqual(c.a['skills']['polish']['blocks_wanted'], 300)

    def test_corner_pockets_count_as_done(self):
        # 0.100.169: two dug corners suspendmanager would never let be built held the offices in 'build' for hours.
        c = SimpleNamespace(a={'skills': {'polish': {'current': {'room': 'offices', 'ring': [{'x': 1, 'y': 1, 'z': 1}] * 4,
                                                                  'mat': {'name': 'gypsum'}, 'phase': 'build', 'since': 0}}}},
                            steward=None, loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        answers = {'build': {'walls': 2, 'corners': 2, 'of': 4}, 'engrave': {'engraved': 2, 'corners': 2, 'of': 4}}
        with mock.patch.object(fp, 'run', side_effect=lambda st, sn, phase, **k: answers[phase]), \
                mock.patch.object(fp, 'label', side_effect=lambda n, p: n):
            fp.step(c, SNAP, {'offices': room(4)}, {'offices': {'status': 'done'}})
        self.assertEqual(c.a['skills']['polish']['done'], ['offices'])
        self.assertIn('pocket(t.x,t.y,t.z)', fp.SOURCE)
        self.assertIn('{{1,0},{-1,0},{0,1},{0,-1}}', fp.SOURCE)
        self.assertIn('canWalkBetween', fp.SOURCE)   # 0.100.173: only blocks a builder can reach.
        self.assertIn('out.redo', fp.SOURCE)

    def test_open_sides_closed_with_a_door_each(self):
        # 0.100.176: the city tavern's open sides (owner: "feels like it is missing walls").
        self.assertIn('gap=true', fp.SOURCE)
        self.assertIn('door=true', fp.SOURCE)
        self.assertIn('building_type.Door', fp.SOURCE)
        plan = {'tavern': {'tiles': [{'x': x, 'y': 0, 'z': 1} for x in range(5)]},
                'streets1': {'tiles': [{'x': 0, 'y': 0, 'z': 1}, {'x': 0, 'y': 1, 'z': 1}]},
                'mine9': {'tiles': [{'x': 2, 'y': 0, 'z': 1}, {'x': 2, 'y': 1, 'z': 1}]}}
        room, keep = fp.own_inside(plan, 'tavern')
        self.assertEqual(sorted(t['x'] for t in room), [1, 2, 3, 4])   # Shared with the street: not the room's.
        self.assertIn({'x': 0, 'y': 1, 'z': 1}, keep)                  # The street is never walled across.
        self.assertNotIn({'x': 2, 'y': 1, 'z': 1}, keep)               # A mine's gallery may get a door.


if __name__ == '__main__':
    unittest.main()
