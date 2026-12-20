import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from bedroom_layouts import bedroom_tasks
from excavation_layouts import build_block
from fortress_bedrooms import code, ready_tasks, step


class BedroomServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root_patch = patch('fortress_bedrooms.ROOT', Path(self.tmp.name))
        root_patch.start()
        self.addCleanup(root_patch.stop)
        access = {'x1': 100, 'y1': 200, 'x2': 108, 'y2': 208, 'z': 9}
        block = build_block(access, 'east')
        self.node = {'id': 'starter:east', 'status': 'complete',
                     'block': block, 'room_bounds': dict(block['room_bounds'])}
        self.entrance = {'x': 100, 'y': 100, 'z': 10}
        self.snapshot = {'save': 'save-one', 'site': 1, 'versions': {'df': 'test'},
                         'citizens': 2, 'supplies': {'DRINK': 40}}
        self.tasks = bedroom_tasks(self.node)
        self.states = {t['id']: {'status': 'ready'} for t in self.tasks}
        self.room = {'safe': True, 'zone_id': -1, 'owner_id': -1,
                     'owner_current_citizen': False, 'furnished': False,
                     'ready_to_assign': False, 'candidates': []}
        self.controller = SimpleNamespace(
            a={'expansion': {'entrance': self.entrance,
                             'nodes': [{'id': 'starter', 'status': 'complete'}, self.node]}},
            dry_run=False, loop=Mock(), steward=Mock(), take_model_turn=Mock(return_value=True))
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'task_id': self.tasks[0]['id'], 'reason': 'Place the bed'})

    @staticmethod
    def modes(calls):
        return [call.args[4] if len(call.args) > 4 else 'inspect' for call in calls]

    def test_no_completed_expansion_nodes_or_stop_means_no_calls(self):
        self.controller.a['expansion']['nodes'] = [{'id': 'starter', 'status': 'complete'}]
        with patch('fortress_bedrooms.run') as native, patch('fortress_bedrooms.inspect_many') as inspect:
            self.assertIsNone(step(self.controller, self.snapshot))
        native.assert_not_called()
        inspect.assert_not_called()

        stop = Path(self.tmp.name) / 'autonomy-runtime' / 'stop'
        stop.parent.mkdir()
        stop.write_text('stop')
        with patch('fortress_bedrooms.run') as native, patch('fortress_bedrooms.inspect_many') as inspect:
            self.assertIsNone(step(self.controller, self.snapshot))
        native.assert_not_called()
        inspect.assert_not_called()

    def test_ready_tasks_block_unsafe_rooms_and_zone_until_all_furniture_exists(self):
        ready = ready_tasks(self.tasks, self.states, {'safe': False, 'furnished': False})
        self.assertEqual(ready, [])
        ready = ready_tasks(self.tasks, self.states, {'safe': True, 'furnished': False})
        self.assertEqual({t['kind'] for t in ready}, {'bed', 'chest', 'cabinet'})
        furnished = {'safe': True, 'furnished': True}
        ready = ready_tasks(self.tasks, self.states, furnished)
        self.assertEqual([t['kind'] for t in ready], ['bedroom'])
        self.assertNotIn('bedroom', [t['kind'] for t in ready_tasks(
            self.tasks, self.states, {'safe': True, 'furnished': False})])

    def test_assignment_mutation_requires_explicit_gate_and_valid_ids(self):
        with self.assertRaisesRegex(ValueError, 'disabled'):
            code(self.snapshot, self.node, self.entrance, 'assign', zone_id=10, unit_id=11)
        for zone_id, unit_id in ((True, 11), (10, True), (-1, 11), (10, -1), (None, 11)):
            with self.subTest(ids=(zone_id, unit_id)), self.assertRaisesRegex(ValueError, 'ID'):
                code(self.snapshot, self.node, self.entrance, 'assign', zone_id=zone_id,
                     unit_id=unit_id, allow_changes=True)

    def test_dry_run_never_places_furniture_or_assigns_owner(self):
        self.controller.dry_run = True
        with patch('fortress_bedrooms.run', return_value=self.room), \
             patch('fortress_bedrooms.inspect_many', return_value=self.states), \
             patch('fortress_bedrooms.choose', return_value={
                 'task_id': self.tasks[0]['id'], 'reason': 'Bed first'}), \
             patch('fortress_bedrooms.facility_run') as place:
            result = step(self.controller, self.snapshot)
        self.assertIn('DRY RUN', result)
        place.assert_not_called()

    def test_zero_drinks_only_observes_and_never_places_or_assigns(self):
        self.snapshot['supplies']['DRINK'] = 0
        with patch('fortress_bedrooms.run', return_value=self.room) as native, \
             patch('fortress_bedrooms.inspect_many', return_value=self.states) as inspect, \
             patch('fortress_bedrooms.choose') as choose, \
             patch('fortress_bedrooms.facility_run') as place:
            self.assertIsNone(step(self.controller, self.snapshot))
        self.assertEqual(self.modes(native.call_args_list), ['inspect'])
        inspect.assert_called_once()
        choose.assert_not_called()
        place.assert_not_called()
        self.controller.steward._run.assert_not_called()

    def test_existing_owner_is_preserved(self):
        owned = {**self.room, 'zone_id': 70, 'owner_id': 800,
                 'owner_current_citizen': True, 'furnished': True}
        with patch('fortress_bedrooms.run', return_value=owned), \
             patch('fortress_bedrooms.inspect_many') as inspect, \
             patch('fortress_bedrooms.choose') as choose, \
             patch('fortress_bedrooms.facility_run') as place:
            self.assertIsNone(step(self.controller, self.snapshot))
        self.assertEqual(self.controller.a['bedrooms'][self.node['id']]['status'], 'existing_owner')
        inspect.assert_not_called()
        choose.assert_not_called()
        place.assert_not_called()

    def test_lost_assignment_is_reconciled_from_fresh_owner_without_duplicate(self):
        self.controller.a['bedrooms'] = {self.node['id']:{
            'assignment': {'status': 'uncertain', 'unit_id': 800, 'zone_id': 70}}}
        observed = {**self.room, 'zone_id': 70, 'owner_id': 800,
                    'owner_current_citizen': True, 'furnished': True}
        with patch('fortress_bedrooms.run', return_value=observed) as native, \
             patch('fortress_bedrooms.choose') as choose, \
             patch('fortress_bedrooms.facility_run') as place:
            self.assertIsNone(step(self.controller, self.snapshot))
        record = self.controller.a['bedrooms'][self.node['id']]
        self.assertEqual(record['status'], 'verified')
        self.assertEqual(record['assignment']['status'], 'verified')
        self.assertEqual(self.modes(native.call_args_list), ['inspect'])
        choose.assert_not_called()
        place.assert_not_called()

    def test_assignment_needs_independent_fresh_matching_observation(self):
        pre = {**self.room, 'zone_id': 70, 'furnished': True,
               'ready_to_assign': True, 'candidates': [{'id': 800, 'profession': 'Peasant'}]}
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'unit_id': 800, 'reason': 'Observed candidate'})
        fresh_mismatch = {**pre, 'owner_id': -1}
        states = {**self.states, self.tasks[-1]['id']: {'status': 'blocked'}}
        with patch('fortress_bedrooms.run', side_effect=[pre, {
                'status': 'assigned', 'owner_id': 800}, fresh_mismatch]) as native, \
             patch('fortress_bedrooms.inspect_many', return_value=states):
            result = step(self.controller, self.snapshot)
        assignment = self.controller.a['bedrooms'][self.node['id']]['assignment']
        self.assertIn('uncertain', result)
        self.assertEqual(assignment['status'], 'uncertain')
        self.assertEqual(self.modes(native.call_args_list), ['inspect', 'assign', 'inspect'])
        self.assertTrue(native.call_args_list[1].kwargs['allow_changes'])

    def test_assignment_prompt_hides_professions_and_rejects_nonminimum_id(self):
        pre = {**self.room, 'zone_id': 70, 'furnished': True,
               'ready_to_assign': True,
               'candidates': [{'id': 800, 'profession': 'Peasant'},
                              {'id': 700, 'profession': 'Miner'}]}
        states = {**self.states, self.tasks[-1]['id']: {'status': 'blocked'}}
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'unit_id': 800, 'reason': 'Selected'})
        with patch('fortress_bedrooms.run', return_value=pre), \
             patch('fortress_bedrooms.inspect_many', return_value=states):
            with self.assertRaisesRegex(ValueError, 'neutral tie-break'):
                step(self.controller, self.snapshot)
        call = self.controller.steward.client().chat.call_args
        messages = call.kwargs['messages']
        self.assertNotIn('profession', messages[1]['content'])
        self.assertIn('smallest listed unit_id as a neutral tie-break', messages[0]['content'])
        self.assertNotIn('profession', messages[0]['content'])

    def test_fresh_furniture_loss_withholds_zone_creation(self):
        furnished = {**self.room, 'zone_id': 70, 'furnished': True}
        unfurnished = {**furnished, 'furnished': False}
        states = {**self.states, self.tasks[-1]['id']: {'status': 'ready'}}
        with patch('fortress_bedrooms.run', side_effect=[furnished, unfurnished]), \
             patch('fortress_bedrooms.inspect_many', return_value=states), \
             patch('fortress_bedrooms.choose', return_value={
                 'task_id': self.tasks[-1]['id'], 'reason': 'Create the zone'}), \
             patch('fortress_bedrooms.facility_run') as place:
            result = step(self.controller, self.snapshot)
        self.assertIn('furniture changed', result)
        place.assert_not_called()

    def test_changed_room_after_model_turn_withholds_furniture_placement(self):
        changed_room = {**self.room, 'safe': False, 'reason': 'Room changed'}
        with patch('fortress_bedrooms.run', side_effect=[self.room, changed_room]), \
             patch('fortress_bedrooms.inspect_many', return_value=self.states), \
             patch('fortress_bedrooms.choose', return_value={
                 'task_id': self.tasks[0]['id'], 'reason': 'Bed first'}), \
             patch('fortress_bedrooms.facility_run') as place:
            result = step(self.controller, self.snapshot)
        self.assertIn('context changed', result)
        place.assert_not_called()


if __name__ == '__main__':
    unittest.main()
