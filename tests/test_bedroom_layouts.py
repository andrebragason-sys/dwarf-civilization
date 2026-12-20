import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import copy
import unittest

from bedroom_layouts import bedroom_tasks
from excavation_layouts import build_block


class BedroomLayoutTests(unittest.TestCase):
    def make_node(self, direction, room_width=5, room_depth=5, node_id='node-1'):
        access = {'x1': 100, 'y1': 200, 'x2': 108, 'y2': 208, 'z': 9}
        block = build_block(access, direction, room_width=room_width, room_depth=room_depth)
        return {'id': node_id, 'status': 'complete', 'block': block,
                'room_bounds': dict(block['room_bounds'])}

    def test_each_direction_has_three_furniture_tasks_and_one_room_zone(self):
        for direction in ('north', 'east', 'south', 'west'):
            with self.subTest(direction=direction):
                node = self.make_node(direction)
                tasks = bedroom_tasks(node)
                self.assertEqual(len(tasks), 4)
                self.assertEqual([t['kind'] for t in tasks], ['bed', 'chest', 'cabinet', 'bedroom'])
                self.assertEqual([t['action'] for t in tasks],
                                 ['place_furniture'] * 3 + ['create_zone'])
                self.assertTrue(all((t['width'], t['height']) == (1, 1) for t in tasks[:3]))
                zone = tasks[3]
                bounds = node['room_bounds']
                self.assertEqual((zone['x'], zone['y'], zone['z']),
                                 (bounds['x1'], bounds['y1'], bounds['z']))
                self.assertEqual((zone['width'], zone['height']),
                                 (bounds['x2'] - bounds['x1'] + 1,
                                  bounds['y2'] - bounds['y1'] + 1))

    def test_room_sizes_five_through_fifteen_keep_three_distinct_corner_tiles(self):
        for direction in ('north', 'east', 'south', 'west'):
            for width, depth in ((5, 5), (7, 9), (15, 15)):
                with self.subTest(direction=direction, width=width, depth=depth):
                    node = self.make_node(direction, width, depth)
                    tasks = bedroom_tasks(node)
                    furniture = tasks[:3]
                    points = {(t['x'], t['y'], t['z']) for t in furniture}
                    self.assertEqual(len(points), 3)
                    block = node['block']
                    forbidden = {(q['x'], q['y'], q['z'])
                                 for q in block['portal'] + block['corridor']}
                    self.assertFalse(points & forbidden)
                    bounds = node['room_bounds']
                    for x, y, z in points:
                        self.assertTrue(bounds['x1'] <= x <= bounds['x2'])
                        self.assertTrue(bounds['y1'] <= y <= bounds['y2'])
                        self.assertEqual(z, bounds['z'])

    def test_center_three_wide_path_stays_clear_for_all_rotations(self):
        for direction in ('north', 'east', 'south', 'west'):
            for width, depth in ((5, 5), (9, 7), (15, 15)):
                with self.subTest(direction=direction, width=width, depth=depth):
                    node = self.make_node(direction, width, depth)
                    furniture = {(t['x'], t['y'], t['z']) for t in bedroom_tasks(node)[:3]}
                    bounds = node['room_bounds']
                    if direction in ('north', 'south'):
                        center = (bounds['x1'] + bounds['x2']) // 2
                        path = {(x, y, bounds['z']) for x in range(center - 1, center + 2)
                                for y in range(bounds['y1'], bounds['y2'] + 1)}
                    else:
                        center = (bounds['y1'] + bounds['y2']) // 2
                        path = {(x, y, bounds['z']) for x in range(bounds['x1'], bounds['x2'] + 1)
                                for y in range(center - 1, center + 2)}
                    self.assertFalse(path & furniture)

    def test_pending_node_is_rejected(self):
        node = self.make_node('north')
        node['status'] = 'intent'
        with self.assertRaisesRegex(ValueError, 'completed'):
            bedroom_tasks(node)

    def test_altered_room_bounds_or_geometry_are_rejected(self):
        node = self.make_node('east')
        altered_bounds = copy.deepcopy(node)
        altered_bounds['room_bounds']['x1'] += 1
        with self.assertRaisesRegex(ValueError, 'Room bounds'):
            bedroom_tasks(altered_bounds)
        altered_geometry = copy.deepcopy(node)
        altered_geometry['block']['targets'][0]['x'] += 1
        with self.assertRaisesRegex(ValueError, 'altered'):
            bedroom_tasks(altered_geometry)

    def test_ids_are_unique_and_derived_from_bounded_node_id(self):
        node = self.make_node('west', node_id='expansion:west')
        tasks = bedroom_tasks(node)
        self.assertEqual([t['id'] for t in tasks], [
            'expansion:west:bed', 'expansion:west:chest',
            'expansion:west:cabinet', 'expansion:west:bedroom'])
        self.assertEqual(len({t['id'] for t in tasks}), 4)
        for bad_id in ('', 'x' * 201):
            invalid = self.make_node('north', node_id=bad_id)
            with self.subTest(node_id=bad_id), self.assertRaisesRegex(ValueError, 'ID'):
                bedroom_tasks(invalid)


if __name__ == '__main__':
    unittest.main()
