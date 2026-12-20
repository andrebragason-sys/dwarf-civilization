import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
from collections import deque
import unittest

from excavation_layouts import build_block, candidates


class ExcavationLayoutTests(unittest.TestCase):
    def setUp(self):
        self.access = {'x1': 100, 'y1': 200, 'x2': 108, 'y2': 208, 'z': 10}

    @staticmethod
    def cells(points):
        return {(p['x'], p['y'], p['z']) for p in points}

    def test_default_shape_and_return_contract(self):
        block = build_block(self.access, 'north')
        self.assertEqual(block['access'], self.access)
        self.assertEqual(block['direction'], 'north')
        self.assertEqual((block['length'], block['room_width'], block['room_depth']), (4, 5, 5))
        self.assertEqual(block['corridor_width'], 3)
        self.assertEqual(len(block['portal']), 3)
        self.assertEqual(len(block['corridor']), 12)
        self.assertEqual(len(block['room']), 25)
        self.assertEqual(block['targets'], block['corridor'] + block['room'])
        self.assertEqual(len(block['targets']), 37)
        self.assertEqual(block['room_bounds'],
                         {'x1': 102, 'y1': 191, 'x2': 106, 'y2': 195, 'z': 10})

    def test_all_cardinal_directions_connect_by_four_neighbor_paths(self):
        access_cells = self._access_cells(self.access)
        for direction in ('north', 'east', 'south', 'west'):
            with self.subTest(direction=direction):
                block = build_block(self.access, direction)
                all_cells = access_cells | self.cells(block['targets'])
                reached = self._flood(all_cells, self.cells(block['portal']))
                self.assertTrue(self.cells(block['targets']).issubset(reached))

    def test_every_corridor_cross_section_remains_three_tiles_wide(self):
        for direction in ('north', 'south'):
            block = build_block(self.access, direction, length=7)
            by_y = {}
            for p in block['corridor']:
                by_y.setdefault(p['y'], set()).add(p['x'])
            self.assertEqual(len(by_y), 7)
            self.assertTrue(all(len(xs) == 3 for xs in by_y.values()))
        for direction in ('east', 'west'):
            block = build_block(self.access, direction, length=7)
            by_x = {}
            for p in block['corridor']:
                by_x.setdefault(p['x'], set()).add(p['y'])
            self.assertEqual(len(by_x), 7)
            self.assertTrue(all(len(ys) == 3 for ys in by_x.values()))

    def test_room_does_not_overlap_corridor_or_access_and_connects_at_end(self):
        access_cells = self._access_cells(self.access)
        for direction in ('north', 'east', 'south', 'west'):
            block = build_block(self.access, direction, room_width=9, room_depth=7)
            corridor = self.cells(block['corridor'])
            room = self.cells(block['room'])
            targets = self.cells(block['targets'])
            self.assertFalse(corridor & room)
            self.assertFalse(targets & access_cells)
            self.assertEqual(len(targets), len(block['targets']))
            graph = access_cells | targets
            reached = self._flood(graph, self.cells(block['portal']))
            self.assertTrue(room.issubset(reached))

    def test_room_dimensions_rotate_with_direction(self):
        north = build_block(self.access, 'north', room_width=9, room_depth=7)
        east = build_block(self.access, 'east', room_width=9, room_depth=7)
        self.assertEqual(north['room_bounds']['x2'] - north['room_bounds']['x1'] + 1, 9)
        self.assertEqual(north['room_bounds']['y2'] - north['room_bounds']['y1'] + 1, 7)
        self.assertEqual(east['room_bounds']['y2'] - east['room_bounds']['y1'] + 1, 9)
        self.assertEqual(east['room_bounds']['x2'] - east['room_bounds']['x1'] + 1, 7)

    def test_candidates_have_direction_ids_and_skip_out_of_bounds_directions(self):
        all_candidates = candidates(self.access)
        self.assertEqual([c['id'] for c in all_candidates], ['north', 'east', 'south', 'west'])
        edge_access = {'x1': 100, 'y1': 4, 'x2': 108, 'y2': 12, 'z': 0}
        available = candidates(edge_access)
        self.assertNotIn('north', [c['id'] for c in available])
        self.assertEqual({c['id'] for c in available}, {'east', 'south', 'west'})

    def test_rejects_invalid_access_rectangles_and_boolean_coordinates(self):
        invalid = (
            {'x1': 0, 'y1': 0, 'x2': 4, 'y2': 5, 'z': 0},  # even height
            {'x1': 0, 'y1': 0, 'x2': 2, 'y2': 4, 'z': 0},  # too narrow
            {'x1': 5, 'y1': 0, 'x2': 3, 'y2': 4, 'z': 0},  # reversed
            {'x1': True, 'y1': 0, 'x2': 6, 'y2': 6, 'z': 0},
            {'x1': 0, 'y1': 0, 'x2': 30, 'y2': 4, 'z': 0},  # even width
            {'x1': 0, 'y1': 0, 'x2': 32, 'y2': 32, 'z': 0},  # exceeds 31
            {'x1': 0, 'y1': 0, 'x2': 4, 'y2': 4, 'z': 10000},
        )
        for access in invalid:
            with self.subTest(access=access), self.assertRaises(ValueError):
                build_block(access, 'north')

    def test_rejects_invalid_direction_parameters_and_target_cap(self):
        invalid = (
            ('up', 4, 5, 5),
            ('north', 2, 5, 5),
            ('north', 13, 5, 5),
            ('north', True, 5, 5),
            ('north', 4, 4, 5),
            ('north', 4, 16, 5),
            ('north', 4, 5, 16),
        )
        for direction, length, room_width, room_depth in invalid:
            with self.subTest(args=(direction, length, room_width, room_depth)), self.assertRaises(ValueError):
                build_block(self.access, direction, length, room_width, room_depth)
        with self.assertRaisesRegex(ValueError, '240'):
            build_block(self.access, 'north', length=6, room_width=15, room_depth=15)

    @staticmethod
    def _access_cells(access):
        return {(x, y, access['z'])
                for x in range(access['x1'], access['x2'] + 1)
                for y in range(access['y1'], access['y2'] + 1)}

    @staticmethod
    def _flood(cells, starts):
        seen = set(starts) & cells
        queue = deque(seen)
        while queue:
            x, y, z = queue.popleft()
            for nxt in ((x + 1, y, z), (x - 1, y, z),
                        (x, y + 1, z), (x, y - 1, z)):
                if nxt in cells and nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        return seen


if __name__ == '__main__':
    unittest.main()
