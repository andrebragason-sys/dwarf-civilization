"""The way down to the deep quarries, round and under a cavern (0.100.471)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_quarryway as qw
import fortress_stonestore as fs

SITES = [{'x': 112, 'y': 40, 'cx': 112, 'cy': 34, 'far': 29}, {'x': 112, 'y': 213, 'cx': 112, 'cy': 219, 'far': 32}]


def fort():
    return {'quarry': {'plan': {'start': {'x': 112, 'y': 119, 'z': 46}}}, 'quarryway': {'sites': SITES, 'at': 0, 'z0': 39, 'bottom': 30, 'open': False},
            'rooms': {'quarter_top': 44, 'rooms': {}}}


class QuarryWay(unittest.TestCase):
    def test_a_tunnel_then_a_level_at_a_time_then_the_hatch(self):
        sk = fort()
        way, recs = sk['quarryway'], sk['rooms']['rooms']
        rooms = qw.rooms_of(way)
        self.assertEqual([(t['x'], t['y'], t['z']) for t in rooms['quarryway0_0']['tiles']][-1], (112, 34, 39))
        self.assertEqual(max(int(n.rsplit('_', 1)[1]) for n in rooms if not n.endswith('hatch')), 9)
        self.assertEqual(qw.wanted(way, recs), ['quarryway0_0'])
        recs['quarryway0_0'] = {'status': 'done'}
        self.assertEqual(qw.wanted(way, recs), ['quarryway0_0', 'quarryway0_1'])
        recs['quarryway0_1'] = {'status': 'done'}
        self.assertEqual(qw.wanted(way, recs)[1:], ['quarryway0_1', 'quarryway0_hatch'])    # the hatch before the second level
        recs['quarryway0_hatch'] = {'status': 'done'}
        self.assertEqual(qw.wanted(way, recs)[-2:], ['quarryway0_2', 'quarryway0_hatch'])
        recs['quarryway0_1'] = {'status': 'breached'}
        self.assertEqual(qw.wanted(way, recs), ['quarryway0_0', 'quarryway0_hatch'])

    def test_the_quarries_open_off_its_stair(self):
        sk = fort()
        self.assertEqual(fs.quarry_place(sk)[1], {'x': 112, 'y': 119})
        sk['rooms']['rooms']['quarryway0_5'] = {'status': 'done'}
        self.assertEqual(fs.quarry_place(sk), (34, {'x': 112, 'y': 34}))

    def test_a_way_that_meets_the_cavern_is_locked_and_the_next_place_begun(self):
        sk = fort()
        recs = sk['rooms']['rooms']
        recs.update({'quarryway0_%d' % k: {'status': 'done'} for k in range(8)}, quarryway0_hatch={'status': 'done'})
        events = []
        c = SimpleNamespace(a={'skills': sk}, steward=SimpleNamespace(_run=lambda *a: 'QUARRYWAY_RESULT:{"cavern": true, "locked": true}'),
                            loop=SimpleNamespace(event=lambda k, **d: events.append(k), save=lambda: None))
        with mock.patch.object(qw, 'idle', return_value=False):
            said = qw.step(c, {'year': 1, 'tick': 5000, 'save': 's', 'site': 1})
        self.assertIn('next place', said)
        self.assertEqual(events, ['quarryway_opened', 'quarryway_moved'])
        self.assertEqual((sk['quarryway']['at'], sk['quarryway']['closed'][0]['x']), (1, 112))

    def test_a_bare_stair_past_the_cavern_and_a_second_survey(self):
        """0.100.478."""
        sk = fort()
        way, recs = sk['quarryway'], sk['rooms']['rooms']
        way['quarries_from'] = 34
        rooms = qw.rooms_of(way)
        self.assertEqual([len(rooms['quarryway0_%d' % k]['tiles']) for k in (1, 4, 5)], [2, 5, 6 + 16])
        way['at'] = 2                                              # both places ended
        recs.update(quarryway0_1={'status': 'digging'}, quarryway1_2={'status': 'digging'}, quarryway1_1={'status': 'done'})
        events = []
        c = SimpleNamespace(a={'skills': sk}, steward=None, loop=SimpleNamespace(event=lambda k, **d: events.append(k), save=lambda: None))
        with mock.patch.object(qw, 'idle', return_value=False):
            qw.step(c, {'year': 1, 'tick': 5000, 'save': 's', 'site': 1, 'citizens': 50})
            self.assertEqual(events, ['quarryway_survey_again'])
            self.assertEqual((way['sites'], way['first'], way['at']), ([], 2, 0))
            self.assertEqual([recs[n]['status'] for n in ('quarryway0_1', 'quarryway1_2', 'quarryway1_1')], ['skipped', 'skipped', 'done'])
            way['sites'] = SITES
            self.assertIn('quarryway2_0', qw.rooms_of(way))        # new names: the old places keep theirs
            way.update(at=2, checked_at=0)
            qw.step(c, {'year': 1, 'tick': 9000, 'save': 's', 'site': 1, 'citizens': 50})
        self.assertEqual(events, ['quarryway_survey_again'])       # not without end

    def test_not_begun_where_the_mine_leads_deep_enough(self):
        sk = fort()
        sk['quarryway'] = {}
        c = SimpleNamespace(a={'skills': sk}, steward=None, loop=SimpleNamespace(event=lambda *a, **k: self.fail(a), save=lambda: None))
        with mock.patch.object(qw, 'idle', return_value=False):
            self.assertIsNone(qw.step(c, {'year': 1, 'tick': 5000, 'save': 's', 'site': 1, 'citizens': 50}))


if __name__ == '__main__':
    unittest.main()
