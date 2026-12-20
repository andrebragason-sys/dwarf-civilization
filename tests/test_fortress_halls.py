import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.174: dining halls get food and drink piles and goblet chests; halls get staff; squads get a roll call."""
import unittest
from pathlib import Path

import fortress_rooms as fr
import fortress_staff as fs

ROOT = Path(__file__).resolve().parent.parent


def hall(boxes=0):
    tiles = [{'x': x, 'y': y, 'z': 5} for x in range(10, 15) for y in range(10, 17)]
    furniture = [{'x': 12, 'y': 9, 'z': 5, 'type': 'Door'}] + [{'x': 12, 'y': y, 'z': 5, 'type': 'Table'} for y in (12, 14)]
    furniture += [{'x': 10, 'y': 16, 'z': 5, 'type': 'Box'}] * boxes
    return {'tiles': tiles, 'furniture': furniture, 'zones': [{'x': 10, 'y': 10, 'z': 5, 'w': 5, 'h': 7, 'type': 'DiningHall', 'code': 'h'}]}


class HallTests(unittest.TestCase):
    def test_dining_hall_gets_piles_and_chests(self):
        room = fr.dining_supplies(hall())
        piles = room['stockpiles']
        self.assertEqual([p['code'].split(':')[1] for p in piles], ['+preparedmeals', '+booze'])
        self.assertTrue(all(p['optional'] and p['area']['w'] == 5 for p in piles))
        used = {(f['x'], f['y']) for f in room['furniture']}
        for p in piles:
            cells = {(p['x'] + i, p['y'] + j) for i in range(p['w']) for j in range(p['h'])}
            self.assertFalse(cells & used)
            self.assertFalse([c for c in cells if abs(c[0] - 12) <= 1 and abs(c[1] - 9) <= 1])  # Not at the door.
        self.assertEqual(sum(1 for f in room['furniture'] if f['type'] == 'Box'), 2)
        self.assertEqual(fr.dining_supplies(room), room)   # Once only.

    def test_other_rooms_untouched(self):
        room = {'tiles': [], 'zones': [{'type': 'MeetingHall', 'x': 0, 'y': 0, 'z': 0}]}
        self.assertIs(fr.dining_supplies(room), room)

    def test_temples_and_brewers(self):
        self.assertEqual(fs.wanted(50)['TEMPLE'], {'PERFORMER': 2})
        self.assertNotIn('labors.BREWER', fs.SOURCE)
        self.assertIn('b.occupations:insert', fs.SOURCE)

    def test_roll_call_in_defence(self):
        src = (ROOT / 'harness' / 'fortress_skills.py').read_text(encoding='utf-8')
        self.assertIn("roll = 'losses'", src)
        self.assertIn("roll = 'new year'", src)
        self.assertIn("'squad_roll_call'", src)

    def test_polish_walls_alone(self):
        src = (ROOT / 'harness' / 'fortress_rooms.py').read_text(encoding='utf-8')
        self.assertIn('polishing=True', src)
        self.assertEqual((ROOT / 'lua' / 'rooms.lua').read_text(encoding='utf-8').count('if not room.polishing then'), 2)


if __name__ == '__main__':
    unittest.main()
