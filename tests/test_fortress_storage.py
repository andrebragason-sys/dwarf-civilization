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
        self.assertIn("plan[name] = overflow_store(quarry_plan, kind, slot, memory['quarter_top'])", src)
        auto = (fr.ROOT / 'harness' / 'fortress_autonomy.py').read_text(encoding='utf-8')
        self.assertIn("service('storage', lambda: storage_step(self, s))", auto)


if __name__ == '__main__':
    unittest.main()
