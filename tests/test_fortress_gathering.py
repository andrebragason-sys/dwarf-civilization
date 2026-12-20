import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fortress_survival import gathering_targets, reconcile_gathering, step


class GatheringReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.targets = [{'x': 10, 'y': 20, 'z': 5}, {'x': 11, 'y': 20, 'z': 5}]

    def state_for(self, states):
        return {'gather_observations': [
            {**target, 'state': state} for target, state in zip(self.targets, states)
        ]}

    def test_targets_reject_invalid_duplicate_boolean_and_over_limit_values(self):
        invalid = (
            None,
            [],
            [{'x': 1, 'y': 2, 'z': -1}],
            [{'x': True, 'y': 2, 'z': 3}],
            [self.targets[0], dict(self.targets[0])],
            [{'x': i, 'y': 2, 'z': 3} for i in range(9)],
        )
        for targets in invalid:
            with self.subTest(targets=targets), self.assertRaises(ValueError):
                gathering_targets(targets)

    def test_uncertain_receipt_reconciles_to_queued_for_same_designated_targets(self):
        record = {'action': 'gather_plants', 'status': 'uncertain', 'targets': self.targets}
        reconcile_gathering(record, self.state_for(['designated', 'designated']))
        self.assertEqual(record['status'], 'queued')
        self.assertIn('not verified', record['evidence'])

    def test_missing_or_hidden_target_observations_leave_uncertain(self):
        record = {'action': 'gather_plants', 'status': 'uncertain', 'targets': self.targets}
        reconcile_gathering(record, {'gather_observations': [
            {**self.targets[0], 'state': 'designated'}]})
        self.assertEqual(record['status'], 'uncertain')

        reconcile_gathering(record, self.state_for(['designated', 'unknown']))
        self.assertEqual(record['status'], 'uncertain')

    def test_all_targets_absent_clears_unverified_without_claiming_harvest(self):
        record = {'action': 'gather_plants', 'status': 'uncertain', 'targets': self.targets}
        reconcile_gathering(record, self.state_for(['absent', 'absent']))
        self.assertEqual(record['status'], 'cleared_unverified')
        self.assertIn('harvest', record['evidence'].lower())
        self.assertNotEqual(record['status'], 'verified')

    def test_mix_of_absent_and_designated_targets_remains_queued(self):
        record = {'action': 'gather_plants', 'status': 'uncertain', 'targets': self.targets}
        reconcile_gathering(record, self.state_for(['absent', 'designated']))
        self.assertEqual(record['status'], 'queued')
        self.assertIn('not verified', record['evidence'])

    def test_undesigned_observed_target_remains_uncertain(self):
        record = {'action': 'gather_plants', 'status': 'uncertain', 'targets': self.targets}
        reconcile_gathering(record, self.state_for(['designated', 'undesignated']))
        self.assertEqual(record['status'], 'uncertain')
        self.assertIn('do not blindly repeat', record['evidence'])

    def test_legacy_record_without_targets_is_unchanged(self):
        record = {'action': 'gather_plants', 'status': 'uncertain', 'receipt': {'count': 2}}
        original = dict(record)
        reconcile_gathering(record, self.state_for(['absent', 'absent']))
        self.assertEqual(record, original)


class GatheringStepRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root_patch = patch('fortress_survival.ROOT', Path(self.tmp.name))
        root_patch.start()
        self.addCleanup(root_patch.stop)
        self.snapshot = {'save': 'test-save', 'site': 1, 'year': 250, 'tick': 10,
                         'versions': {'df': 'test'}}
        self.targets = [{'x': 10, 'y': 20, 'z': 5}, {'x': 11, 'y': 20, 'z': 5}]
        self.controller = SimpleNamespace(
            a={}, dry_run=False, loop=Mock(), steward=Mock(), remember=Mock(),
            recall=Mock(return_value=[]), take_model_turn=Mock(return_value=True))
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'action': 'gather_plants', 'reason': 'Gather brewing ingredients'})

    def test_timeout_saves_targets_and_next_observation_reconciles_without_duplicate(self):
        before = {'drink': 0, 'minimum_drink_reserve': 2, 'choices': [
            {'id': 'gather_plants', 'reason': 'Gather plants'}],
            'gather_candidates': self.targets, 'gather_observations': []}
        after = {'drink': 0, 'minimum_drink_reserve': 2, 'choices': [
            {'id': 'gather_plants', 'reason': 'Gather plants'}],
            'gather_candidates': [], 'gather_observations': [
                {**q, 'state': 'designated'} for q in self.targets]}
        with patch('fortress_survival.run', side_effect=[before, TimeoutError()]) as run:
            with self.assertRaises(TimeoutError):
                step(self.controller, self.snapshot)
        record = self.controller.a['survival']['actions'][0]
        self.assertEqual(record['status'], 'uncertain')
        self.assertEqual(record['targets'], self.targets)
        execute_calls = [call for call in run.call_args_list if call.args[2] == 'execute']
        self.assertEqual(len(execute_calls), 1)
        self.assertEqual(execute_calls[0].kwargs['targets'], self.targets)

        with patch('fortress_survival.run', return_value=after) as run:
            message = step(self.controller, self.snapshot)
        self.assertIn('reconciliation', message)
        self.assertEqual(record['status'], 'queued')
        inspect_call = run.call_args
        self.assertEqual(inspect_call.args[2], 'inspect')
        self.assertEqual(inspect_call.kwargs['targets'], self.targets)
        self.assertFalse(any(call.args[2] == 'execute' for call in run.call_args_list))


if __name__ == '__main__':
    unittest.main()
