import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from barracks_layouts import barracks_task
from excavation_layouts import build_block
from fortress_barracks import code, step
from fortress_expansion import room_demand


class BarracksServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root_patch = patch('fortress_barracks.ROOT', Path(self.tmp.name))
        root_patch.start()
        self.addCleanup(root_patch.stop)
        entrance = {'x': 100, 'y': 100, 'z': 10}
        block = build_block({'x1': 100, 'y1': 200, 'x2': 108, 'y2': 208, 'z': 9}, 'east')
        self.node = {'id': 'starter:east', 'status': 'complete', 'purpose': 'barracks',
                     'squad_id': 7, 'block': block,
                     'room_bounds': dict(block['room_bounds'])}
        self.task = barracks_task(self.node)
        self.snapshot = {'save': 'save-one', 'site': 1, 'versions': {'df': 'test'},
                         'citizens': 12, 'supplies': {'DRINK': 120}}
        self.observed = {'safe': True, 'squad_exists': True, 'zone_id': -1,
                         'assigned': False, 'assignable': False,
                         'existing_barracks': False}
        self.controller = SimpleNamespace(
            a={'expansion': {'entrance': entrance,
                             'nodes': [{'id': 'starter', 'status': 'complete'}, self.node]}},
            dry_run=False, loop=Mock(), steward=Mock(), take_model_turn=Mock(return_value=True))
        self.controller.steward.interface_lock = threading.RLock()
        self.controller.steward._run.return_value = 'ADMIN_PAUSED'
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'action': 'create_zone'})

    @staticmethod
    def modes(calls):
        return [call.args[4] if len(call.args) > 4 else 'inspect' for call in calls]

    def test_missing_versions_stop_and_dry_run_never_mutate(self):
        no_versions = {k: v for k, v in self.snapshot.items() if k != 'versions'}
        with patch('fortress_barracks.run') as native:
            self.assertIsNone(step(self.controller, no_versions))
        native.assert_not_called()

        stop = Path(self.tmp.name) / 'autonomy-runtime' / 'stop'
        stop.parent.mkdir()
        stop.write_text('stop')
        with patch('fortress_barracks.run') as native:
            self.assertIsNone(step(self.controller, self.snapshot))
        native.assert_not_called()
        stop.unlink()

        self.controller.dry_run = True
        with patch('fortress_barracks.run', return_value=self.observed) as native, \
             patch('fortress_barracks.facility_run', return_value={'status': 'ready'}) as facility:
            result = step(self.controller, self.snapshot)
        self.assertIn('DRY RUN', result)
        self.assertEqual(self.modes(native.call_args_list), ['inspect'])
        self.assertEqual([call.args[2] for call in facility.call_args_list], ['inspect'])
        self.controller.steward._run.assert_not_called()
        self.assertNotIn('placement', self.controller.a.get('barracks', {}).get(self.node['id'], {}))

    def test_zero_drinks_only_observes(self):
        snapshot = {**self.snapshot, 'supplies': {'DRINK': 0}}
        with patch('fortress_barracks.run', return_value=self.observed) as native, \
             patch('fortress_barracks.facility_run') as facility:
            self.assertIsNone(step(self.controller, snapshot))
        native.assert_called_once()
        facility.assert_not_called()
        self.controller.take_model_turn.assert_not_called()
        self.controller.steward._run.assert_not_called()

    def test_unsafe_room_missing_squad_and_existing_barracks_are_holds(self):
        cases = (
            ({**self.observed, 'safe': False}, 'blocked'),
            ({**self.observed, 'squad_exists': False}, 'obsolete'),
            ({**self.observed, 'existing_barracks': True}, 'existing_barracks'),
        )
        for result, status in cases:
            with self.subTest(status=status):
                self.controller.a.pop('barracks', None)
                with patch('fortress_barracks.run', return_value=result), \
                     patch('fortress_barracks.facility_run') as facility:
                    step(self.controller, self.snapshot)
                self.assertEqual(self.controller.a['barracks'][self.node['id']]['status'], status)
                facility.assert_not_called()
                self.controller.take_model_turn.assert_not_called()

    def test_zone_change_after_model_withholds_create(self):
        changed = {**self.observed, 'zone_id': 90}
        with patch('fortress_barracks.run', side_effect=[self.observed, changed]) as native, \
             patch('fortress_barracks.facility_run', return_value={'status': 'ready'}) as facility:
            result = step(self.controller, self.snapshot)
        self.assertIn('context changed', result)
        self.assertEqual(self.modes(native.call_args_list), ['inspect', 'inspect'])
        self.assertEqual([call.args[2] for call in facility.call_args_list], ['inspect'])

    def test_assignment_receipt_alone_does_not_verify_reciprocal_assignment(self):
        zoned = {**self.observed, 'zone_id': 90, 'assignable': True}
        not_assigned = {**zoned, 'assigned': False}
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'action': 'assign'})
        with patch('fortress_barracks.run', side_effect=[zoned, zoned,
                {'status': 'submitted'}, not_assigned]) as native:
            result = step(self.controller, self.snapshot)
        record = self.controller.a['barracks'][self.node['id']]
        self.assertIn('uncertain', result)
        self.assertEqual(record['assignment']['status'], 'uncertain')
        self.assertEqual(self.modes(native.call_args_list), ['inspect', 'inspect', 'assign', 'inspect'])
        self.assertNotEqual(record['status'], 'assignment_verified')

    def test_independent_safe_zone_observation_verifies_assignment(self):
        assigned = {**self.observed, 'zone_id': 90, 'assigned': True}
        self.controller.a['barracks'] = {self.node['id']:{
            'assignment': {'status': 'uncertain', 'zone_id': 90}}}
        with patch('fortress_barracks.run', return_value=assigned) as native, \
             patch('fortress_barracks.facility_run') as facility:
            self.assertIsNone(step(self.controller, self.snapshot))
        self.assertEqual(self.controller.a['barracks'][self.node['id']]['status'],
                         'assignment_verified')
        self.assertEqual(self.controller.a['barracks'][self.node['id']]['assignment']['status'],
                         'verified')
        native.assert_called_once()
        facility.assert_not_called()
        self.controller.take_model_turn.assert_not_called()

    def test_assignment_timeout_reconciles_later_without_retry(self):
        zoned = {**self.observed, 'zone_id': 90, 'assignable': True}
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'action': 'assign'})
        with patch('fortress_barracks.run', side_effect=[zoned, zoned,
                RuntimeError('lost assignment receipt')]):
            with self.assertRaisesRegex(RuntimeError, 'lost assignment receipt'):
                step(self.controller, self.snapshot)
        record = self.controller.a['barracks'][self.node['id']]
        self.assertEqual(record['assignment']['status'], 'uncertain')

        assigned = {**zoned, 'assigned': True}
        with patch('fortress_barracks.run', return_value=assigned) as native, \
             patch('fortress_barracks.facility_run') as facility:
            self.assertIsNone(step(self.controller, self.snapshot))
        self.assertEqual(record['status'], 'assignment_verified')
        self.assertEqual(record['assignment']['status'], 'verified')
        native.assert_called_once()
        facility.assert_not_called()
        self.controller.take_model_turn.assert_called_once()

    def test_active_schedule_without_assignable_flag_never_prompts_or_mutates(self):
        zoned = {**self.observed, 'zone_id': 90, 'assignable': False}
        with patch('fortress_barracks.run', return_value=zoned) as native, \
             patch('fortress_barracks.facility_run') as facility:
            self.assertIsNone(step(self.controller, self.snapshot))
        self.assertEqual(self.controller.a['barracks'][self.node['id']]['status'],
                         'awaiting_off_duty')
        native.assert_called_once()
        facility.assert_not_called()
        self.controller.take_model_turn.assert_not_called()
        self.controller.steward._run.assert_not_called()

    def test_assignment_intent_for_different_zone_is_not_marked_verified(self):
        assigned = {**self.observed, 'zone_id': 90, 'assigned': True}
        self.controller.a['barracks'] = {self.node['id']:{
            'assignment': {'status': 'uncertain', 'zone_id': 91}}}
        with patch('fortress_barracks.run', return_value=assigned):
            self.assertIsNone(step(self.controller, self.snapshot))
        record = self.controller.a['barracks'][self.node['id']]
        self.assertEqual(record['status'], 'assignment_verified')
        self.assertEqual(record['assignment']['status'], 'uncertain')

    def test_room_demand_selects_populated_unassigned_squad_and_skips_reserved(self):
        graph = {'nodes': [{'id': 'starter', 'status': 'complete'}]}
        snapshot = {'citizens': 12, 'military_squads': [
            {'id': 7, 'members': 2, 'leader_present': True, 'training_room_assigned': False},
            {'id': 8, 'members': 1, 'leader_present': True, 'training_room_assigned': False}]}
        self.assertEqual(room_demand(graph, snapshot), {'purpose': 'barracks', 'squad_id': 7})
        graph['nodes'].append({'id': 'barracks-7', 'purpose': 'barracks', 'squad_id': 7})
        self.assertEqual(room_demand(graph, snapshot), {'purpose': 'barracks', 'squad_id': 8})
        snapshot['military_squads'][1]['training_room_assigned'] = True
        self.assertNotEqual(room_demand(graph, snapshot), {'purpose': 'barracks', 'squad_id': 8})
        snapshot['military_squads'][1].update(training_room_assigned=False,leader_present=False)
        self.assertNotEqual(room_demand(graph,snapshot), {'purpose':'barracks','squad_id':8})

    def test_assignment_code_requires_gate_and_valid_zone_ids(self):
        entrance = self.controller.a['expansion']['entrance']
        with self.assertRaisesRegex(ValueError, 'disabled'):
            code(self.snapshot, self.node, entrance, 'assign', zone_id=90)
        for zone_id in (True, -1, None, '90'):
            with self.subTest(zone_id=zone_id), self.assertRaisesRegex(ValueError, 'zone ID'):
                code(self.snapshot, self.node, entrance, 'assign', zone_id=zone_id,
                     allow_changes=True)


if __name__ == '__main__':
    unittest.main()
