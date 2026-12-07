import copy
import unittest

from barracks_layouts import barracks_task
from excavation_layouts import build_block


class BarracksLayoutTests(unittest.TestCase):
    def make_node(self, direction, node_id='room:north', squad_id=4):
        block = build_block({'x1': 100, 'y1': 200, 'x2': 108, 'y2': 208, 'z': 9}, direction)
        return {'id': node_id, 'status': 'complete', 'purpose': 'barracks',
                'squad_id': squad_id, 'block': block,
                'room_bounds': dict(block['room_bounds'])}

    def test_all_orientations_return_only_one_full_room_barracks_zone(self):
        for direction in ('north', 'east', 'south', 'west'):
            with self.subTest(direction=direction):
                node = self.make_node(direction)
                task = barracks_task(node)
                bounds = node['room_bounds']
                self.assertEqual(task, {
                    'id': 'room:north:barracks', 'action': 'create_zone', 'kind': 'barracks',
                    'x': bounds['x1'], 'y': bounds['y1'], 'z': bounds['z'],
                    'width': bounds['x2'] - bounds['x1'] + 1,
                    'height': bounds['y2'] - bounds['y1'] + 1,
                })
                self.assertNotIn('place_furniture', task['action'])

    def test_rejects_incomplete_or_wrong_purpose_nodes(self):
        pending = self.make_node('north')
        pending['status'] = 'intent'
        with self.assertRaisesRegex(ValueError, 'completed'):
            barracks_task(pending)
        wrong_purpose = self.make_node('east')
        wrong_purpose['purpose'] = 'bedroom'
        with self.assertRaisesRegex(ValueError, 'purpose'):
            barracks_task(wrong_purpose)

    def test_rejects_invalid_squad_id_and_node_identity(self):
        for squad_id in (True, -1, None, '4'):
            with self.subTest(squad_id=squad_id), self.assertRaisesRegex(ValueError, 'squad_id'):
                barracks_task(self.make_node('west', squad_id=squad_id))
        for node_id in ('', 'x' * 201):
            with self.subTest(node_id=node_id), self.assertRaisesRegex(ValueError, 'ID'):
                barracks_task(self.make_node('south', node_id=node_id))

    def test_rejects_tampered_canonical_geometry_or_room_bounds(self):
        altered_bounds = self.make_node('north')
        altered_bounds['room_bounds']['x1'] += 1
        with self.assertRaisesRegex(ValueError, 'Room bounds'):
            barracks_task(altered_bounds)
        altered_geometry = copy.deepcopy(self.make_node('east'))
        altered_geometry['block']['targets'][0]['x'] += 1
        with self.assertRaisesRegex(ValueError, 'altered'):
            barracks_task(altered_geometry)


if __name__ == '__main__':
    unittest.main()
