import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
"""0.100.416 (the owner, 2026-12-22 21:15): twenty bedrooms ahead, and the first dormitory and offices given up."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import fortress_quarter as fq
import fortress_retire as fr
import fortress_rooms as rooms


def fort(**skills):
    events = []
    base = {'rooms': {'quarter_top': 44, 'quarter_mode': True, 'rooms': {}}}
    base.update(skills)
    c = SimpleNamespace(a={'skills': base}, steward=None, dry_run=False, events=events,
                        loop=SimpleNamespace(event=lambda k, **d: events.append((k, d)), save=lambda: None))
    return c


def snap(day, **more):
    return dict({'save': 's', 'site': 1, 'year': 1, 'tick': 1200 * day, 'citizens': 44}, **more)


class Retire(unittest.TestCase):
    def test_the_dormitory_goes_when_there_are_bedrooms_to_spare(self):
        c = fort(housing={'last': {'rooms': 51, 'free': 4, 'without': 0}})
        calls = []

        def run(steward, snapshot, top, dorm, offices, act):
            calls.append((dorm, offices))
            return {'officers': 7, 'below': 2, 'moved': {}, 'old_offices': 1, 'old_dorms': 0 if dorm else 1, 'taken_down': 14}
        with patch.object(fr, 'run', side_effect=run), patch.object(fr, 'idle', return_value=False):
            self.assertIsNone(fr.step(c, snap(1)))
            c.a['skills']['housing']['last']['free'] = 12
            self.assertIn('dormitory is given up', fr.step(c, snap(2)))
            c.a['skills']['housing']['last']['free'] = 0             # a wave of newcomers: it is not laid out again
            self.assertIsNone(fr.step(c, snap(3)))
        self.assertEqual(calls, [(False, False), (True, False), (True, False)])
        self.assertEqual(c.a['skills']['rooms']['given_up'], ['dorm'])

    def test_the_offices_go_when_every_officer_sits_below(self):
        c = fort(housing={'last': {'rooms': 80, 'free': 30, 'without': 0}})
        got = {'officers': 7, 'below': 7, 'moved': ['Onget, manager'], 'old_offices': 1, 'old_dorms': 0}
        with patch.object(fr, 'run', side_effect=[got, dict(got, old_offices=0, moved=[])]) as run, patch.object(fr, 'idle', return_value=False):
            said = fr.step(c, snap(1))
            self.assertIn('Onget moved', said)
            self.assertIn('first offices are given up', said)
            self.assertTrue(c.a['skills']['retire']['finished'])
            self.assertIsNone(fr.step(c, snap(2)))
        self.assertEqual(run.call_count, 2)

    def wanted(self, citizens, records, **memory):
        c = fort(quarry={'status': 'done', 'plan': {'quarry_z': 44, 'start': {'x': 1, 'y': 1, 'z': 46}}}, core={'status': 'ready'})
        m = c.a['skills']['rooms']
        m['rooms'] = records
        m.update(memory)
        return rooms.wanted(c, dict(snap(1), citizens=citizens, officers=[{'id': i} for i in range(5)]), m)

    def test_twenty_bedrooms_more_than_dwarves(self):
        done = {n: {'status': 'done', 'slots': 32, 'missing': []} for n in ('deep_hall', 'homes1', 'homes2', 'cross', 'hall2', 'hall3', 'dorm2')}
        done.update(homes3={'status': 'done', 'slots': 52, 'missing': []})                          # 8 + 8 + 13 = 29 bedrooms
        self.assertNotIn('homes4', self.wanted(9, dict(done)))
        self.assertIn('homes4', self.wanted(10, dict(done)))

    def test_an_office_for_every_officer_and_nothing_given_up_comes_back(self):
        done = {n: {'status': 'done', 'slots': 32, 'missing': []} for n in ('deep_hall', 'homes1', 'cross', 'hall2', 'hall3', 'dorm2', 'offices', 'offices2')}
        want = self.wanted(30, dict(done), officer_offices={'office1': 3})
        self.assertTrue({'offices', 'offices2', 'offices3', 'office1', 'dorm2'} <= set(want))
        self.assertNotIn('offices4', want)                                   # one after the other
        want = self.wanted(30, dict(done), officer_offices={'office1': 3}, given_up=['dorm', 'offices'])
        self.assertFalse({'office1', 'dorm2'} & set(want))

    def test_an_office_room_is_taken_before_a_bedroom(self):
        q = fq.quarter_of({'quarter': {'levels': [], 'given': {}, 'cores': True}})
        for name in ('deep_hall', 'hall3', 'offices') + fq.MORE_OFFICES[:3]:
            self.assertTrue(q.give(name, lambda k: ('A', 't', 'L')), name)
        kinds = [next(s['kind'] for s in q.slots(k) if s['id'] == i) for n in fq.MORE_OFFICES[:3] for k, i in q.m['given'][n]['rooms']]
        self.assertEqual(kinds, ['O', 'O', 'O'])


if __name__ == '__main__':
    unittest.main()
