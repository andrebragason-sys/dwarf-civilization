import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.182: stone stores beside the stone workshops."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import fortress_stonestore as fs

ROOT = Path(__file__).resolve().parent.parent
STORE = {'x': 10, 'y': 20, 'z': 140, 'w': 11, 'h': 11, 'door': {'x': 21, 'y': 25, 'z': 140}, 'shops': [{'x': 30, 'y': 25, 'z': 140}]}


class StoneStoreTests(unittest.TestCase):
    def test_room_spec(self):
        r = fs.rooms_of([STORE])['stonestore140']
        self.assertEqual(len(r['tiles']), 122)
        self.assertEqual(r['furniture'], [{'x': 21, 'y': 25, 'z': 140, 'type': 'Door'}])
        self.assertEqual(r['stockpiles'][0]['code'], 's')
        self.assertEqual((r['stockpiles'][0]['w'], r['stockpiles'][0]['h']), (11, 8))
        self.assertEqual(r['zones'][0]['type'], 'Dump')
        self.assertEqual((r['zones'][0]['y'], r['zones'][0]['h']), (28, 3))

    def test_found_once_then_linked(self):
        events = []
        c = SimpleNamespace(a={'skills': {'rooms': {'rooms': {}}}}, steward=None,
                            loop=SimpleNamespace(event=lambda k, **d: events.append(k), save=lambda: None))
        calls = []
        def run(st, snap, act, have, keep, last_quarry=None, quarry_stale=False):
            calls.append(have)
            return {'found': [STORE] if not have else [], 'levels': [140], 'linked': 1 if have else 0}
        with mock.patch.object(fs, 'run', side_effect=run), mock.patch.object(fs, 'idle', return_value=False):
            self.assertIn('1 stone store planned', fs.step(c, {'year': 1, 'tick': 1000, 'save': 'x', 'site': 1}))
            c.a['skills']['stonestore']['checked_at'] = -9999
            fs.step(c, {'year': 1, 'tick': 3000, 'save': 'x', 'site': 1})
        self.assertEqual(calls[1][0]['shops'], STORE['shops'])
        self.assertEqual(events, ['stone_stores_planned', 'stone_stores_linked'])

    def test_lost_store_is_looked_for_again(self):
        c = SimpleNamespace(a={'skills': {'rooms': {'stonestores': [STORE], 'rooms': {'stonestore140': {'status': 'flooded'}}}}},
                            steward=None, loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        seen = {}
        def run(st, snap, act, have, keep, last_quarry=None, quarry_stale=False):
            seen['have'], seen['keep'] = have, keep
            return {'found': [], 'levels': [140], 'linked': 0}
        with mock.patch.object(fs, 'run', side_effect=run), mock.patch.object(fs, 'idle', return_value=False):
            fs.step(c, {'year': 1, 'tick': 1000, 'save': 'x', 'site': 1})
        self.assertEqual(seen['have'], [])
        self.assertEqual(len(seen['keep']), 121)
        self.assertEqual(c.a['skills']['rooms']['stonestores'], [])

    def test_wired(self):
        self.assertIn('give_to_workshop', fs.SOURCE)
        self.assertIn('rooms_of', (ROOT / 'harness' / 'fortress_rooms.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()


class QuarryTests(unittest.TestCase):
    def test_quarry_when_stone_runs_out(self):
        import fortress_stonestore as fs
        self.assertIn('quarry_below', fs.SOURCE)
        self.assertIn("search(z,shops[z],7)", fs.SOURCE)
        self.assertEqual(fs.QUARRY_BELOW, 40)
