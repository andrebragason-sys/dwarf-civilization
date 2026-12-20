import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.85: every officer gets an office as soon as they hold a post."""
import unittest

import fortress_rooms as fr

PLAN = {'start': {'x': 50, 'y': 40, 'z': 128}, 'dir': [0, 1]}


class OfficerOffices(unittest.TestCase):
    def test_each_officer_without_an_office_gets_one(self):
        memory = {}
        snap = {'officers': [{'id': 1, 'code': 'MANAGER'}, {'id': 2, 'code': 'BOOKKEEPER'}, {'id': 3, 'code': 'BROKER'},
                             {'id': 3, 'code': 'CHIEF_MEDICAL_DWARF'}, {'id': 4, 'code': 'SHERIFF'}],
                'owned_offices': [{'unit_id': 1, 'zone_id': 25}]}
        held = fr.assign_offices(memory, snap)
        self.assertEqual({k: v for k, v in held.items() if v is not None}, {'office1': 2, 'office2': 3, 'office3': 4})

    def test_a_replaced_officer_frees_the_office_for_the_next(self):
        memory = {'officer_offices': {'office1': 2, 'office2': 3}}
        held = fr.assign_offices(memory, {'officers': [{'id': 3, 'code': 'BROKER'}, {'id': 9, 'code': 'BOOKKEEPER'}],
                                          'owned_offices': [{'unit_id': 2, 'zone_id': 70}]})
        self.assertEqual((held['office1'], held['office2']), (9, 3))

    def test_old_snapshot_without_officers_changes_nothing(self):
        memory = {'officer_offices': {'office1': 2}}
        self.assertEqual(fr.assign_offices(memory, {}), {'office1': 2})

    def test_layout_walls_doors_owner_and_no_corridor_on_wall_lines(self):
        rooms = fr.office_layout(PLAN, {'office1': 7})
        self.assertEqual(len(rooms), 10)
        self.assertEqual(rooms['kitchen0']['furniture'][-1]['subtype'], 'Kitchen')
        zone = rooms['office1']['zones'][0]
        self.assertEqual((zone['type'], zone['w'] * zone['h'], zone['owner']), ('Office', 9, 7))
        self.assertNotIn('owner', rooms['office2']['zones'][0])
        self.assertTrue(rooms['office1']['urgent'])
        # Interiors of different offices never touch, and no dug tile sits on another office's wall ring
        # except its own door.
        inner = {n: {(t['x'], t['y']) for t in fr.office_layout(PLAN, {})[n]['tiles'][-(15 if n == 'kitchen0' else 9):]} for n in rooms}
        for a in inner:
            for b in inner:
                if a < b:
                    near = {(x + dx, y + dy) for x, y in inner[a] for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
                    self.assertFalse(near & inner[b], (a, b))
        # Row 9 (the wall of the wing's far rooms) is dug at the passage only.
        s = PLAN['start']
        row9 = {(t['x'], t['y']) for r in rooms.values() for t in r['tiles'] if t['y'] == s['y'] - 9}
        self.assertEqual(row9, {(s['x'], s['y'] - 9)})

    def test_offices_come_right_after_the_hatch(self):
        self.assertEqual(fr.ORDER[1:10], list(fr.OFFICES))
        self.assertEqual(fr.ORDER[10:13], ['dorm2', 'pantry', 'kitchen0'])


if __name__ == '__main__':
    unittest.main()
