"""Room in the stores (0.100.344)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_storage as fs
import fortress_rooms as fr

LIVE = {"armor": {"free": 13, "piles": 1, "tiles": 25}, "bars_blocks": {"free": 0, "piles": 1, "tiles": 25},
        "finished_goods": {"free": 0, "piles": 2, "tiles": 50}, "food": {"free": 40, "piles": 17, "tiles": 105},
        "furniture": {"free": 0, "piles": 1, "tiles": 25}, "gems": {"free": 14, "piles": 1, "tiles": 25},
        "leather": {"free": 0, "piles": 1, "tiles": 25}, "stone": {"free": 320, "piles": 5, "tiles": 377},
        "wood": {"free": 0, "piles": 1, "tiles": 25}}


class Storage(unittest.TestCase):
    def test_full_and_missing_kinds_are_wanted(self):
        got = fs.wanted({'storage': {'kinds': LIVE}})
        self.assertEqual(got[:3], ['furniture', 'finished_goods', 'cloth'])
        for k in ('leather', 'bars_blocks', 'wood', 'weapons', 'ammo', 'sheet'):
            self.assertIn(k, got)
        for k in ('food', 'armor', 'gems', 'stone'):
            self.assertNotIn(k, got)

    def test_planned_rooms_stay_first(self):
        self.assertEqual(fs.wanted({'storage': {'kinds': LIVE, 'rooms': ['wood']}})[0], 'wood')

    def test_spent_quarries_become_storerooms(self):
        """0.100.461 (the owner, 2026-12-23): 83 empty 7x7 rooms while 395 pieces of furniture lay about."""
        q = [{'x': x, 'y': 10, 'z': 43, 'w': 7, 'h': 7} for x in (50, 20)]
        sk = {'rooms': {'gate': {'x': 20, 'y': 10, 'z': 47}, 'rooms': {}},
              'storage': {'kinds': LIVE, 'loose': {'furniture': 395, 'wood': 20}, 'quarries': q, 'hollow': q}}
        first = fs.quarry_store(sk)
        self.assertEqual((first['x'], first['kind']), (20, 'furniture'))
        sk['rooms']['quarry_stores'].append(first)
        self.assertEqual(fs.quarry_store(sk)['kind'], 'wood')     # the furniture's is still to be laid
        spec = fs.quarry_rooms([first])['qstore_20_10_43']
        self.assertEqual((len(spec['tiles']), spec['stockpiles'][0]['code']), (49, 'u'))
        sk['storage']['hollow'] = []
        self.assertIsNone(fs.quarry_store(sk))

    def test_the_service_reports_once(self):
        c = SimpleNamespace(a={'skills': {}}, steward=MagicMock(), loop=MagicMock(), dry_run=False)
        c.steward._run.return_value = 'STORAGE_RESULT:{"kinds": {"furniture": {"free": 0, "piles": 1, "tiles": 25}}, "piles": 1}'
        with patch.object(fs, 'idle', return_value=False), patch.object(fs, 'due', return_value=True):
            msg = fs.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': 1})
            again = fs.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': 2})
        self.assertIn('furniture', msg)
        self.assertIsNone(again)

    def test_overflow_store_is_a_stockpile_room(self):
        q = {'start': {'x': 100, 'y': 100, 'z': 129}, 'quarry_z': 123, 'mine_z': 117}
        rec = fr.overflow_store(q, 'furniture', (1, 1, -1), 123)
        self.assertEqual(rec['name'], 'ostore_furniture')
        self.assertEqual(len(rec['tiles']), 90)
        pile = rec['stockpiles'][0]
        self.assertEqual((pile['code'], pile['w'], pile['h']), ('u', 9, 9))
        inside = {(t['x'], t['y']) for t in rec['tiles']}
        self.assertTrue(all((x, y) in inside for x in range(pile['x'], pile['x'] + 9) for y in range(pile['y'], pile['y'] + 9)))

    def test_planner_and_service_are_wired(self):
        src = (fr.ROOT / 'harness' / 'fortress_rooms.py').read_text(encoding='utf-8')
        self.assertIn("plan[name] = dict(overflow_store(quarry_plan, kind_of(entry), slot, memory['quarter_top']), name=name)", src)
        auto = (fr.ROOT / 'harness' / 'fortress_autonomy.py').read_text(encoding='utf-8')
        self.assertIn("service('storage', lambda: storage_step(self, s))", auto)

    def test_a_full_kind_gets_another_room_once_its_rooms_are_dug(self):
        skills = {'storage': {'kinds': {'furniture': {'free': 0, 'piles': 2, 'tiles': 106}, 'food': {'free': 0, 'piles': 2, 'tiles': 60},
                                        **{k: {'free': 50, 'piles': 1, 'tiles': 50} for k in fs.KINDS if k not in ('furniture', 'food')}},
                              'rooms': ['furniture', 'cloth']}}
        digging = {'ostore_furniture': {'status': 'digging'}}
        self.assertEqual(fs.rooms_to_plan(skills, digging), ['furniture', 'cloth', 'food'])
        done = {'ostore_furniture': {'status': 'done'}, 'ostore_cloth': {'status': 'done'}}
        self.assertEqual(fs.rooms_to_plan(skills, done), ['furniture', 'cloth', 'furniture2', 'food'])
        self.assertEqual(fs.kind_of('furniture2'), 'furniture')

    def test_small_corners_are_not_stores(self):
        lua = (fs.ROOT / 'lua' / 'storage.lua').read_text(encoding='utf-8')
        self.assertIn('if v==true and tiles>=5 then', lua)

    def test_storerooms_reach_below_level_four_but_not_beside_a_cavern(self):
        taken = {'a%d%d%d' % (n, x, y): [n, x, y] for n in range(1, 5) for x in (1, -1) for y in (1, -1)}
        records = {fr.MINES[i]: {'status': 'done'} for i in range(7)}
        records[fr.MINES[7]] = {'status': 'breached'}
        memory = {'overflow_slots': dict(taken)}
        self.assertIsNone(fr.overflow_slot(memory, records, 'x'))
        got = [fr.overflow_slot(memory, records, 's%d' % i, deepest=7) for i in range(9)]
        self.assertEqual(sorted({g[0] for g in got if g}), [5, 6])   # level 7 lies over the cavern of level 8
        self.assertEqual(sum(1 for g in got if g), 8)

    def test_a_flooded_storeroom_does_not_hold_up_its_kind_and_its_level_is_left(self):
        skills = {'storage': {'kinds': {'furniture': {'free': 0, 'piles': 2, 'tiles': 106},
                                        **{k: {'free': 50, 'piles': 1, 'tiles': 50} for k in fs.KINDS if k != 'furniture'}},
                              'rooms': ['furniture', 'furniture2']}}
        recs = {'ostore_furniture': {'status': 'done'}, 'ostore_furniture2': {'status': 'flooded'}}
        self.assertEqual(fs.rooms_to_plan(skills, recs), ['furniture', 'furniture2', 'furniture3'])
        records = {fr.MINES[i]: {'status': 'done'} for i in range(7)}
        memory = {'overflow_slots': {'a%d%d%d' % (n, x, y): [n, x, y] for n in range(1, 5) for x in (1, -1) for y in (1, -1)}}
        self.assertEqual(fr.overflow_slot(memory, records, 's', deepest=7, skip={5})[0], 6)


if __name__ == '__main__':
    unittest.main()
