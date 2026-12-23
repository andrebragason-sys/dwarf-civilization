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
        def run(st, snap, act, have, keep, last_quarry=None, quarry_stale=False, flux_below=20, quarry_rests=None, **k):
            calls.append(have)
            return {'found': [STORE] if not have else [], 'levels': [140], 'linked': 1 if have else 0}
        with mock.patch.object(fs, 'run', side_effect=run), mock.patch.object(fs, 'idle', return_value=False):
            self.assertIn('1 stone store planned', fs.step(c, {'year': 1, 'tick': 1000, 'save': 'x', 'site': 1}))
            c.a['skills']['stonestore']['checked_at'] = -9999
            fs.step(c, {'year': 1, 'tick': 3000, 'save': 'x', 'site': 1})
        self.assertEqual(calls[1][0]['shops'], STORE['shops'])
        self.assertEqual(events, ['stone_stores_planned', 'stone_stores_linked'])

    def test_the_dumps_are_used_by_turns(self):
        """0.100.426: with the refuse pit open beside the stores' dumps a hundred boulders went down it."""
        seen = []
        skills = {'rooms': {'rooms': {'stonestore140': {'status': 'done'}}, 'stonestores': [dict(STORE)]},
                  'refusepit': {'phase': 'ready', 'last': {'zone': 7, 'raised': True}}}
        c = SimpleNamespace(a={'skills': skills}, steward=None, loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        with mock.patch.object(fs, 'run', side_effect=lambda *a, **k: seen.append((k.get('turn'), k.get('pit_zone'))) or {}), \
                mock.patch.object(fs, 'idle', return_value=False):
            for day in range(3):
                fs.step(c, {'year': 1, 'tick': 1000 + day * 1300, 'save': 'x', 'site': 1})
        self.assertEqual(seen, [('stone', 7), ('refuse', 7), ('stone', 7)])
        self.assertEqual(fs.turn_of(skills), 'stone')

    def test_one_flux_quarry_a_month(self):
        c = SimpleNamespace(a={'skills': {'rooms': {'rooms': {}}}}, steward=None, loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        asked = []
        def run(st, snap, act, have, keep, last_quarry=None, quarry_stale=False, flux_below=20, quarry_rests=None, **k):
            asked.append(flux_below)
            return {'levels': [], 'quarry': {'x': 1, 'y': 1, 'z': 144, 'w': 7, 'h': 7, 'flux': True} if flux_below else None}
        with mock.patch.object(fs, 'run', side_effect=run), mock.patch.object(fs, 'idle', return_value=False):
            for day in (1, 3, 20, 30):
                fs.step(c, {'year': 1, 'tick': day * 1200, 'save': 'x', 'site': 1})
        self.assertEqual(asked, [fs.FLUX_BELOW, 0, 0, fs.FLUX_BELOW])
        self.assertIn('economic_stone[ix]=1', fs.SOURCE)

    def test_lost_store_is_looked_for_again(self):
        c = SimpleNamespace(a={'skills': {'rooms': {'stonestores': [STORE], 'rooms': {'stonestore140': {'status': 'flooded'}}}}},
                            steward=None, loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        seen = {}
        def run(st, snap, act, have, keep, last_quarry=None, quarry_stale=False, flux_below=20, quarry_rests=None, **k):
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
    def test_no_quarry_in_soil(self):
        """0.100.388: ten quarries in clay gave Hallcages not one boulder; the first hall in the rock is its quarry."""
        self.assertIn('soil(q.door.x,q.door.y,z)', fs.SOURCE)
        self.assertTrue(fs.stone_wanted({'stonestore': {'last': {'soil': True, 'reachable_stone': 0}}}))
        self.assertFalse(fs.stone_wanted({'stonestore': {'last': {'soil': True, 'reachable_stone': 90}}}))
        self.assertFalse(fs.stone_wanted({}))

    def test_flux_is_kept_only_where_there_is_other_stone(self):
        """0.100.391: Hallcages' rock is dolomite; kept for the smelters it would have left the masons nothing."""
        self.assertIn('out.other_stone>=p.quarry_below', fs.SOURCE)
        self.assertIn('out.flux_freed', fs.SOURCE)
        from pathlib import Path
        jobs = (Path(fs.ROOT) / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8')
        self.assertIn('add=math.max(0,math.min(add,stone_left))', jobs)

    def test_a_jail_on_shallow_ground(self):
        import fortress_justice as fj
        deep = fj.jail_levels({'rooms': {'gate': {'z': 142}}})
        self.assertEqual((deep[0], deep[-1]), (136, 121))
        here = fj.jail_levels({'rooms': {'gate': {'z': 47}, 'quarter': {'cores': True}, 'quarter_top': 44}, 'quarry': {'plan': {'mine_z': 38}}})
        self.assertTrue(here and max(here) < 38 and min(here) > 2, here)

    def test_no_jail_in_the_cavern(self):
        """0.100.400: Hallcages' jail had been given a level five under the cavern's roof."""
        import fortress_justice as fj
        import fortress_quarter as fq
        skills = {'rooms': {'gate': {'z': 47}, 'quarter': {'cores': True}, 'quarter_top': 44, 'rooms': {'mine1': {'status': 'breached', 'breach': 'open ground'}}},
                  'quarry': {'plan': {'mine_z': 38, 'quarry_z': 44, 'start': {'x': 112, 'y': 119, 'z': 46}}}}
        self.assertEqual(fj.jail_levels(skills), [])          # nothing left between the halls and the cavern
        memory = {'quarter': {'cores': True}}
        q = fq.quarter_of(memory, 0, {'x': 112, 'y': 119, 'z': 46}, 240)
        self.assertTrue(q.give('deep_hall', lambda k: ('A', 't', 'L')) and q.give('jail_hall', lambda k: ('A', 't', 'L')))
        jail = q.records({'x': 112, 'y': 119, 'z': 46}, 44, 45)['jail_hall']
        self.assertEqual(jail['zones'][0]['type'], 'Dungeon')
        self.assertGreaterEqual(sum(f['type'] == 'Chain' for f in jail['furniture']), 5)

    def test_quarry_when_stone_runs_out(self):
        import fortress_stonestore as fs
        self.assertIn('quarry_below', fs.SOURCE)
        self.assertIn('local q=deep_quarry(function(z,q) return not soil', fs.SOURCE)
        self.assertNotIn('search(z,shops[z],7)', fs.SOURCE)

    def test_quarries_lie_five_levels_under_the_fort(self):
        """0.100.463 (the owner, 2026-12-23)."""
        skills = {'rooms': {'quarter_top': 44}, 'quarry': {'plan': {'start': {'x': 112, 'y': 119, 'z': 46}}}}
        self.assertEqual(fs.quarry_place(skills), (34, {'x': 112, 'y': 119}))     # the lowest floor is z39
        self.assertEqual(fs.quarry_place({}), (None, None))
        self.assertEqual(fs.QUARRY_BELOW, 15)

    def test_quarries_are_not_dug_without_end(self):
        """0.100.461 (the owner, 2026-12-23): 83 rooms of 7x7 for blocks nobody needed."""
        self.assertIn('out.digging<20 and not p.quarry_rests', fs.SOURCE)
        self.assertEqual(fs.QUARRY_REST, 28 * 1200)
        import fortress_masonry as fm
        self.assertIn('local want=(out.done or over<=0) and 0 or', fm.SOURCE)
        self.assertLess(fm.SOURCE.index('out.surplus=over'), fm.SOURCE.index('local want=(out.done'))
