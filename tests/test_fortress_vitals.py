import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_vitals as vitals


class Loop:
    def __init__(self):
        self.events = []

    def event(self, kind, **fields):
        self.events.append((kind, fields))

    def save(self):
        pass


def reading(**more):
    state = {'jobs': 1400, 'worked': 300, 'kinds': [{'kind': 'StoreItemInLocation', 'count': 160}], 'copies': 0,
             'dropped': 0, 'items': 90000, 'units': 400, 'animals': 120, 'flows': 20, 'citizens': 100,
             'year': 261, 'tick': 1000, 'paused': False}
    state.update(more)
    return state


class VitalsTests(unittest.TestCase):
    def setUp(self):
        self.c = SimpleNamespace(a={'skills': {}}, loop=Loop(), steward=None, dry_run=False)
        self.snap = {'save': 's', 'site': 1, 'year': 261, 'tick': 1000, 'citizens': 100}
        self.clock = [1000.0]
        patches = [mock.patch('fortress_vitals.idle', return_value=False),
                   mock.patch('fortress_vitals.time.time', side_effect=lambda: self.clock[0])]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def run_with(self, state, advance=300):
        self.clock[0] += advance
        with mock.patch('fortress_vitals.read', return_value=state) as read:
            message = vitals.step(self.c, self.snap)
        return message, read

    def test_a_flooded_job_list_is_told_once_then_hourly_then_when_over(self):
        flood = reading(jobs=266667, kinds=[{'kind': 'SmoothFloor', 'count': 190272}], copies=250000, dropped=250000)
        message, read = self.run_with(flood)
        self.assertIn('266667 jobs', message)
        self.assertIn('SmoothFloor 190272', message)
        self.assertIn('copies', message)
        self.assertTrue(read.call_args.kwargs['act'])  # The first reading drops copies.
        message, _ = self.run_with(dict(flood, dropped=0, tick=7000))
        self.assertIsNone(message)  # Still flooded, already told.
        message, _ = self.run_with(dict(flood, dropped=0, tick=80000), advance=3600)
        self.assertIn('266667 jobs', message)
        message, read = self.run_with(reading(tick=86000))
        self.assertIn('back within bounds (jobs)', message)
        self.assertIn('vitals_recovered', [e[0] for e in self.c.loop.events])

    def test_workshop_jobs_without_a_workshop_are_dropped_and_told(self):
        message, read = self.run_with(reading(orphans=215, orphans_dropped=215))
        self.assertIn('215 workshop jobs queued against no workshop', message)
        self.assertTrue(read.call_args.kwargs['act'])

    def test_things_left_in_workshops_are_told(self):
        message, read = self.run_with(reading(released=465))
        self.assertIn('465 things left sitting in workshops', message)

    def test_only_every_five_minutes(self):
        self.run_with(reading())
        message, read = self.run_with(reading(), advance=60)
        self.assertFalse(read.called)

    def test_a_crawling_game_is_seen(self):
        self.run_with(reading(tick=1000))
        message, _ = self.run_with(reading(tick=1000 + 1500), advance=300)  # 300 steps a minute.
        self.assertIn('crawling', message)
        self.assertEqual(self.c.a['skills']['vitals']['last']['speed'], 300)
        message, _ = self.run_with(reading(tick=1000 + 1500 + 7500), advance=300)  # 1500 a minute now.
        self.assertIn('back within bounds (speed)', message)

    def test_a_paused_game_is_not_crawling(self):
        self.run_with(reading(tick=1000, paused=True))
        message, _ = self.run_with(reading(tick=1000, paused=True))
        self.assertIsNone(message)

    def test_bounds_grow_with_the_fort(self):
        self.assertEqual(vitals.bounds(100)['jobs'], 3000)
        self.assertEqual(vitals.bounds(200)['jobs'], 6000)

    def test_workshop_products_and_filled_containers_are_set_down(self):
        # 0.100.343: lye in buckets sat in the ashery where it was made; mechanisms, chains and crowns in theirs.
        lua = (vitals.ROOT / 'lua' / 'vitals.lua').read_text(encoding='utf-8')
        self.assertIn('(#loose>=5 or filled)', lua)
        self.assertIn('#dfhack.items.getContainedItems(it)>0 then filled=true', lua)


if __name__ == '__main__':
    unittest.main()
