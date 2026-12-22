import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
import unittest.mock

import fortress_memorial as fm


class Controller:
    def __init__(self, last):
        self.a = {'skills': {'memorial': {'last': last}}}


class MemorialTests(unittest.TestCase):
    def test_slabs_for_waiting_ghosts(self):
        last = {'ghosts': [{'hf': 1, 'queued': False}, {'hf': 2, 'queued': False}, {'hf': 3, 'queued': True}], 'blank': 0}
        self.assertEqual(fm.wants(Controller(last)), {'slab': 2})
        self.assertEqual(fm.wants(Controller(dict(last, blank=2))), {})

    def test_slabs_for_the_unrested_dead_too(self):
        # 0.100.170: a ghost rose from the unburied dead and killed a dyer before its slab was carved.
        self.assertEqual(fm.wants(Controller({'ghosts': [], 'unrested': 44, 'blank': 1})), {'slab': 2})
        self.assertEqual(fm.wants(Controller({'ghosts': [], 'unrested': 0, 'blank': 0})), {})
        self.assertIn('unrested', fm.SOURCE)
        self.assertIn('corpse_parts', fm.SOURCE)
        self.assertIn('attachJobItem', fm.SOURCE)   # 0.100.171: its own blank slab, never a carved one.

    def test_great_hall_lines_its_walls(self):
        hall = {'tiles': [{'x': 0, 'y': 0, 'z': 5, 'dig': 'UpDownStair'}] + [{'x': x, 'y': y, 'z': 5} for x in range(10) for y in range(10)]}
        import fortress_quarter, fortress_rooms
        skills = {'rooms': {'quarter': True, 'quarter_top': 5, 'rooms': {'hall3': {'status': 'done'}}}, 'quarry': {'plan': {'start': [1, 1]}}}
        with unittest.mock.patch.object(fortress_quarter, 'quarter_of', return_value=unittest.mock.Mock(records=lambda *a: {'hall3': hall})), \
                unittest.mock.patch.object(fortress_rooms, 'quarter_stair_top', return_value=5):
            got = fm.elsewhere(skills)
        self.assertTrue(got)
        self.assertFalse([g for g in got if g['x'] <= 1 and g['y'] <= 1])      # Never beside the stair.
        self.assertFalse([g for g in got if 0 < g['x'] < 9 and 0 < g['y'] < 9])  # Only along the walls.

    def test_places_in_the_hall(self):
        skills = {'city': {'site': {'top_z': 128}, 'style': {'plan': 'ring'}}, 'quarry': {'plan': {'start': {'x': 10, 'y': 50}}},
                  'character': {'profile': {'leanings': {'splendour': 90}}}}
        where = fm.places(skills)
        self.assertTrue(where and all(p['z'] == 131 for p in where))
        self.assertNotIn({'x': 62, 'y': 50, 'z': 131}, where)  # The stair is kept clear.


if __name__ == '__main__':
    unittest.main()
