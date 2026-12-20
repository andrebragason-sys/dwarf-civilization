import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import copy
import unittest

from excavation_layouts import build_block
from office_layouts import office_tasks


class OfficeLayoutTests(unittest.TestCase):
    def make_node(self, direction, room_width=5, room_depth=5, node_id='office-node'):
        access = {'x1': 100, 'y1': 200, 'x2': 108, 'y2': 208, 'z': 9}
        block = build_block(access, direction, room_width=room_width, room_depth=room_depth)
        return {'id': node_id, 'status': 'complete', 'purpose': 'office',
                'office_for': 42, 'block': block,
                'room_bounds': dict(block['room_bounds'])}

    def test_each_orientation_returns_chair_table_and_full_room_office_zone(self):
        for direction in ('north', 'east', 'south', 'west'):
            with self.subTest(direction=direction):
                node = self.make_node(direction)
                tasks = office_tasks(node)
                self.assertEqual([task['kind'] for task in tasks], ['chair', 'table', 'office'])
                self.assertEqual([task['action'] for task in tasks],
                                 ['place_furniture', 'place_furniture', 'create_zone'])
                self.assertTrue(all((task['width'], task['height']) == (1, 1)
                                    for task in tasks[:2]))
                zone = tasks[-1]
                bounds = node['room_bounds']
                self.assertEqual((zone['x'], zone['y'], zone['z']),
                                 (bounds['x1'], bounds['y1'], bounds['z']))
                self.assertEqual((zone['width'], zone['height']),
                                 (bounds['x2'] - bounds['x1'] + 1,
                                  bounds['y2'] - bounds['y1'] + 1))
                self.assertEqual(zone['office_for'], 42)

    def test_furniture_corners_are_distinct_inside_room_and_keep_center_path_clear(self):
        for direction in ('north', 'east', 'south', 'west'):
            for width, depth in ((5, 5), (9, 7), (15, 15)):
                with self.subTest(direction=direction, width=width, depth=depth):
                    node = self.make_node(direction, width, depth)
                    tasks = office_tasks(node)
                    furniture = tasks[:2]
                    points = {(task['x'], task['y'], task['z']) for task in furniture}
                    self.assertEqual(len(points), 2)
                    bounds = node['room_bounds']
                    for x, y, z in points:
                        self.assertTrue(bounds['x1'] <= x <= bounds['x2'])
                        self.assertTrue(bounds['y1'] <= y <= bounds['y2'])
                        self.assertEqual(z, bounds['z'])
                    forbidden = {(q['x'], q['y'], q['z'])
                                 for q in node['block']['portal'] + node['block']['corridor']}
                    self.assertFalse(points & forbidden)
                    if direction in ('north', 'south'):
                        center = (bounds['x1'] + bounds['x2']) // 2
                        path = {(x, y, bounds['z']) for x in range(center - 1, center + 2)
                                for y in range(bounds['y1'], bounds['y2'] + 1)}
                    else:
                        center = (bounds['y1'] + bounds['y2']) // 2
                        path = {(x, y, bounds['z']) for x in range(bounds['x1'], bounds['x2'] + 1)
                                for y in range(center - 1, center + 2)}
                    self.assertFalse(points & path)

    def test_node_must_be_complete_office_and_have_valid_citizen_id(self):
        node = self.make_node('north')
        node['status'] = 'intent'
        with self.assertRaisesRegex(ValueError, 'completed'):
            office_tasks(node)
        node = self.make_node('north')
        node['purpose'] = 'bedroom'
        with self.assertRaisesRegex(ValueError, 'purpose'):
            office_tasks(node)
        for value in (True, -1, None, '42'):
            invalid = self.make_node('east')
            invalid['office_for'] = value
            with self.subTest(office_for=value), self.assertRaisesRegex(ValueError, 'office_for'):
                office_tasks(invalid)

    def test_altered_geometry_or_bounds_are_rejected(self):
        node = self.make_node('west')
        altered_bounds = copy.deepcopy(node)
        altered_bounds['room_bounds']['x1'] += 1
        with self.assertRaisesRegex(ValueError, 'Room bounds'):
            office_tasks(altered_bounds)
        altered_block = copy.deepcopy(node)
        altered_block['block']['targets'][0]['x'] += 1
        with self.assertRaisesRegex(ValueError, 'altered'):
            office_tasks(altered_block)

    def test_task_ids_are_unique_and_derived_from_node_identity(self):
        tasks = office_tasks(self.make_node('south', node_id='expansion:south'))
        self.assertEqual([task['id'] for task in tasks], [
            'expansion:south:chair', 'expansion:south:table', 'expansion:south:office'])
        self.assertEqual(len({task['id'] for task in tasks}), 3)
        for node_id in ('', 'x' * 201):
            with self.subTest(node_id=node_id), self.assertRaisesRegex(ValueError, 'ID'):
                office_tasks(self.make_node('north', node_id=node_id))


if __name__ == '__main__':
    unittest.main()
