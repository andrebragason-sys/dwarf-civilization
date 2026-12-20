import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from excavation_layouts import build_block
from fortress_expansion import room_demand
from fortress_offices import step
from office_layouts import office_tasks


class OfficeServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root_patch = patch('fortress_offices.ROOT', Path(self.tmp.name))
        root_patch.start()
        self.addCleanup(root_patch.stop)
        entrance = {'x': 100, 'y': 100, 'z': 10}
        block = build_block({'x1': 100, 'y1': 200, 'x2': 108, 'y2': 208, 'z': 9}, 'east')
        self.node = {'id': 'starter:east', 'status': 'complete', 'purpose': 'office',
                     'office_for': 900, 'block': block,
                     'room_bounds': dict(block['room_bounds'])}
        self.tasks = office_tasks(self.node)
        self.snapshot = {'save': 'save-one', 'site': 1, 'versions': {'df': 'test'},
                         'citizens': 2, 'supplies': {'DRINK': 40}}
        self.room = {'safe': True, 'target_current_administrator': True,
                     'target_has_other_office': False, 'zone_id': -1, 'owner_id': -1,
                     'owner_current_citizen': False, 'furnished': False,
                     'ready_to_assign': False, 'candidates': []}
        self.states = {task['id']: {'status': 'ready'} for task in self.tasks}
        self.controller = SimpleNamespace(
            a={'expansion': {'entrance': entrance,
                             'nodes': [{'id': 'starter', 'status': 'complete'}, self.node]}},
            dry_run=False, loop=Mock(), steward=Mock(), take_model_turn=Mock(return_value=True))
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'task_id': self.tasks[0]['id'], 'reason': 'Place chair'})

    @staticmethod
    def modes(calls):
        return [call.args[4] if len(call.args) > 4 else 'inspect' for call in calls]

    def test_stop_and_dry_run_do_not_mutate(self):
        stop = Path(self.tmp.name) / 'autonomy-runtime' / 'stop'
        stop.parent.mkdir()
        stop.write_text('stop')
        with patch('fortress_offices.run') as native:
            self.assertIsNone(step(self.controller, self.snapshot))
        native.assert_not_called()

        stop.unlink()
        self.controller.dry_run = True
        with patch('fortress_offices.run', return_value=self.room), \
             patch('fortress_offices.inspect_many', return_value=self.states), \
             patch('fortress_offices.choose', return_value={
                 'task_id': self.tasks[0]['id'], 'reason': 'Chair first'}), \
             patch('fortress_offices.facility_run') as place:
            result = step(self.controller, self.snapshot)
        self.assertIn('DRY RUN', result)
        place.assert_not_called()
        self.assertNotIn('placement', self.controller.a.get('offices', {}).get(self.node['id'], {}))

    def test_unsafe_observation_without_role_evidence_is_blocked(self):
        unsafe = {'safe': False, 'reason': 'Wet room'}
        with patch('fortress_offices.run', return_value=unsafe), \
             patch('fortress_offices.inspect_many') as inspect:
            step(self.controller, self.snapshot)
        self.assertEqual(self.controller.a['offices'][self.node['id']]['status'], 'blocked')
        inspect.assert_not_called()

    def test_observed_role_change_makes_office_obsolete(self):
        no_longer_manager = {**self.room, 'target_current_administrator': False}
        with patch('fortress_offices.run', return_value=no_longer_manager), \
             patch('fortress_offices.inspect_many') as inspect:
            step(self.controller, self.snapshot)
        self.assertEqual(self.controller.a['offices'][self.node['id']]['status'], 'obsolete')
        inspect.assert_not_called()

    def test_same_manager_and_bookkeeper_role_holder_has_one_office_demand(self):
        graph = {'nodes': [{'id': 'starter', 'status': 'complete'}]}
        snapshot = {'citizens': 1, 'administrator_roles': {
            'MANAGER': [900], 'BOOKKEEPER': [900]}, 'owned_offices': []}
        demand = room_demand(graph, snapshot)
        self.assertEqual(demand, {'purpose': 'office', 'office_for': 900})
        graph['nodes'].append({'id': 'office-1', 'purpose': 'office', 'office_for': 900})
        self.assertNotEqual(room_demand(graph, snapshot), {'purpose': 'office', 'office_for': 900})

    def test_existing_office_elsewhere_is_preserved(self):
        elsewhere = {**self.room, 'target_has_other_office': True}
        with patch('fortress_offices.run', return_value=elsewhere), \
             patch('fortress_offices.inspect_many') as inspect, \
             patch('fortress_offices.facility_run') as place:
            step(self.controller, self.snapshot)
        self.assertEqual(self.controller.a['offices'][self.node['id']]['status'], 'existing_office')
        inspect.assert_not_called()
        place.assert_not_called()

    def test_foreign_room_owner_is_preserved(self):
        foreign = {**self.room, 'zone_id': 70, 'owner_id': 901,
                   'owner_current_citizen': True, 'furnished': True}
        with patch('fortress_offices.run', return_value=foreign), \
             patch('fortress_offices.inspect_many') as inspect, \
             patch('fortress_offices.facility_run') as place:
            step(self.controller, self.snapshot)
        self.assertEqual(self.controller.a['offices'][self.node['id']]['status'], 'existing_owner')
        inspect.assert_not_called()
        place.assert_not_called()

    def test_model_cannot_assign_office_to_another_id(self):
        assignable = {**self.room, 'zone_id': 70, 'furnished': True,
                      'ready_to_assign': True, 'candidates': [{'id': 901}, {'id': 900}]}
        states = {**self.states, self.tasks[-1]['id']: {'status': 'blocked'}}
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'unit_id': 901, 'reason': 'Choose another'})
        with patch('fortress_offices.run', return_value=assignable), \
             patch('fortress_offices.inspect_many', return_value=states):
            with self.assertRaisesRegex(ValueError, 'intended administrator'):
                step(self.controller, self.snapshot)

    def test_fresh_role_change_prevents_furniture_placement(self):
        role_changed = {**self.room, 'target_current_administrator': False}
        with patch('fortress_offices.run', side_effect=[self.room, role_changed]), \
             patch('fortress_offices.inspect_many', return_value=self.states), \
             patch('fortress_offices.choose', return_value={
                 'task_id': self.tasks[0]['id'], 'reason': 'Place chair'}), \
             patch('fortress_offices.facility_run') as place:
            result = step(self.controller, self.snapshot)
        self.assertIn('context changed', result)
        place.assert_not_called()

    def test_fresh_furniture_loss_prevents_office_zone_creation(self):
        furnished = {**self.room, 'zone_id': 70, 'furnished': True}
        furniture_lost = {**furnished, 'furnished': False}
        states = {**self.states, self.tasks[-1]['id']: {'status': 'ready'}}
        with patch('fortress_offices.run', side_effect=[furnished, furniture_lost]), \
             patch('fortress_offices.inspect_many', return_value=states), \
             patch('fortress_offices.choose', return_value={
                 'task_id': self.tasks[-1]['id'], 'reason': 'Create office zone'}), \
             patch('fortress_offices.facility_run') as place:
            result = step(self.controller, self.snapshot)
        self.assertIn('furniture changed', result)
        place.assert_not_called()

    def test_assignment_receipt_alone_does_not_verify_owner(self):
        assignable = {**self.room, 'zone_id': 70, 'furnished': True,
                      'ready_to_assign': True, 'candidates': [{'id': 900}]}
        mismatch = {**assignable, 'owner_id': -1}
        states = {**self.states, self.tasks[-1]['id']: {'status': 'blocked'}}
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'unit_id': 900, 'reason': 'Observed administrator'})
        with patch('fortress_offices.run', side_effect=[assignable,
                {'status': 'assigned', 'owner_id': 900}, mismatch]) as native, \
             patch('fortress_offices.inspect_many', return_value=states):
            result = step(self.controller, self.snapshot)
        record = self.controller.a['offices'][self.node['id']]
        self.assertIn('uncertain', result)
        self.assertEqual(record['assignment']['status'], 'uncertain')
        self.assertEqual(self.modes(native.call_args_list), ['inspect', 'assign', 'inspect'])

    def test_timed_out_assignment_intent_reconciles_from_observation_without_duplicate(self):
        self.controller.a['offices'] = {self.node['id']: {
            'assignment': {'status': 'intent', 'unit_id': 900, 'zone_id': 70}}}
        owned = {**self.room, 'zone_id': 70, 'owner_id': 900,
                 'owner_current_citizen': True, 'furnished': True}
        with patch('fortress_offices.run', return_value=owned) as native, \
             patch('fortress_offices.inspect_many') as inspect, \
             patch('fortress_offices.facility_run') as place:
            step(self.controller, self.snapshot)
        record = self.controller.a['offices'][self.node['id']]
        self.assertEqual(record['status'], 'verified')
        self.assertEqual(record['assignment']['status'], 'verified')
        self.assertEqual(self.modes(native.call_args_list), ['inspect'])
        inspect.assert_not_called()
        place.assert_not_called()


if __name__ == '__main__':
    unittest.main()
