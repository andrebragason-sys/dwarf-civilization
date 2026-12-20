import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fortress_workdetails import TEMPLATES, apply, code, matches


class WorkDetailTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root_patch = patch('fortress_workdetails.ROOT', Path(self.tmp.name))
        root_patch.start()
        self.addCleanup(root_patch.stop)
        self.snapshot = {'save': 'save-one', 'site': 2}
        self.units = [101, 102]
        self.record = {'template': 'food', 'unit_ids': self.units, 'status': 'intent'}
        self.observation = {'signature': 'frame-1', 'details': [], 'candidates': []}
        self.controller = SimpleNamespace(
            a={}, dry_run=False, loop=Mock(), steward=Mock())

    def valid_apply_kwargs(self):
        return {'template': 'food', 'unit_ids': self.units,
                'signature': 'frame-1', 'owned': False, 'allow_changes': True}

    def matching_observation(self, unit_ids=None):
        name, labors = TEMPLATES['food']
        selected = list(self.units if unit_ids is None else unit_ids)
        return {'signature': 'fresh-frame', 'details': [{
            'name': name, 'labors': sorted(labors), 'assigned': selected,
            'locked': False, 'selected_only': True,
        }], 'enabled': [
            {'id': unit_id, 'labors': {labor: True for labor in labors}}
            for unit_id in selected
        ]}

    def test_apply_mutation_is_disabled_by_default(self):
        with self.assertRaisesRegex(ValueError, 'disabled'):
            code(self.snapshot, 'apply', template='food', unit_ids=self.units,
                 signature='frame-1')

    def test_unknown_template_and_invalid_worker_ids_are_rejected(self):
        kwargs = self.valid_apply_kwargs()
        with self.assertRaisesRegex(ValueError, 'template'):
            code(self.snapshot, 'apply', **{**kwargs, 'template': 'mining'})
        for ids in ([], [-1], [True], ['101'], [101, 101], [1, 2, 3]):
            with self.subTest(ids=ids), self.assertRaisesRegex(ValueError, 'worker'):
                code(self.snapshot, 'apply', **{**kwargs, 'unit_ids': ids})

    def test_missing_signature_rejected_and_inspect_never_requests_apply(self):
        kwargs = self.valid_apply_kwargs()
        for signature in ('', None):
            with self.subTest(signature=signature), self.assertRaisesRegex(ValueError, 'signature'):
                code(self.snapshot, 'apply', **{**kwargs, 'signature': signature})
        with patch('fortress_workdetails.lua_string', side_effect=lambda value: value):
            source = code(self.snapshot, 'inspect')
        encoded_payload = source.split('decode(', 1)[1].split(');', 1)[0]
        payload = json.loads(encoded_payload)
        self.assertEqual(payload['mode'], 'inspect')
        self.assertNotIn('allow_changes', payload)
        self.assertNotIn('template', payload)

    def test_matches_requires_exact_name_labors_ids_unlocked_selected_only(self):
        record = {'template': 'food', 'unit_ids': self.units}
        correct = self.matching_observation()
        self.assertTrue(matches(record, correct))
        variants = (
            {'name': 'foreign name'},
            {'labors': ['CARPENTER']},
            {'assigned': [101]},
            {'locked': True},
            {'selected_only': False},
        )
        for change in variants:
            with self.subTest(change=change):
                altered = {'details': [{**correct['details'][0], **change}]}
                self.assertFalse(matches(record, altered))
        self.assertFalse(matches(record, {'details': [correct['details'][0], correct['details'][0]]}))

    def test_dry_run_and_stop_request_do_not_call_native_executor(self):
        self.controller.dry_run = True
        with patch('fortress_workdetails.run') as native:
            self.assertIn('DRY RUN', apply(self.controller, self.snapshot,
                                          self.observation, 'food', self.units))
        native.assert_not_called()
        self.assertNotIn('food', self.controller.a.get('workdetails', {}))

        self.controller.dry_run = False
        (Path(self.tmp.name) / 'autonomy-runtime').mkdir()
        (Path(self.tmp.name) / 'autonomy-runtime' / 'stop').write_text('stop')
        with patch('fortress_workdetails.run') as native:
            self.assertIn('Stopped', apply(self.controller, self.snapshot,
                                           self.observation, 'food', self.units))
        native.assert_not_called()
        self.assertNotIn('food', self.controller.a.get('workdetails', {}))

    def test_uncertain_prior_reconciles_without_duplicate_submission(self):
        self.controller.a = {'workdetails': {'food': {**self.record, 'status': 'uncertain'}}}
        with patch('fortress_workdetails.run') as native:
            result = apply(self.controller, self.snapshot,
                           self.matching_observation(), 'food', self.units)
        self.assertIn('reconciled', result)
        self.assertEqual(self.controller.a['workdetails']['food']['status'], 'verified')
        native.assert_not_called()

    def test_uncertain_prior_requires_effective_labor_confirmation(self):
        self.controller.a = {'workdetails': {'food': {**self.record, 'status': 'uncertain'}}}
        observation = self.matching_observation()
        observation['enabled'][0]['labors']['BREWER'] = False
        with patch('fortress_workdetails.run') as native:
            result = apply(self.controller, self.snapshot, observation, 'food', self.units)
        self.assertIn('still uncertain', result)
        self.assertEqual(self.controller.a['workdetails']['food']['status'], 'uncertain')
        native.assert_not_called()

    def test_human_changed_previously_verified_detail_is_preserved(self):
        self.controller.a = {'workdetails': {'food': {
            **self.record, 'status': 'verified', 'unit_ids': [101]}}}
        changed = self.matching_observation(unit_ids=[101, 999])
        with patch('fortress_workdetails.run') as native:
            result = apply(self.controller, self.snapshot, changed, 'food', self.units)
        self.assertIn('preserve external changes', result)
        native.assert_not_called()

    def test_native_blocked_receipt_is_persisted_as_blocked(self):
        with patch('fortress_workdetails.run', return_value={
                'status': 'blocked', 'reason': 'locked'}) as native:
            result = apply(self.controller, self.snapshot, self.observation, 'food', self.units)
        self.assertIn('blocked', result)
        self.assertEqual(self.controller.a['workdetails']['food']['status'], 'blocked')
        native.assert_called_once()
        self.controller.loop.save.assert_called()

    def test_timeout_persists_uncertain_intent(self):
        with patch('fortress_workdetails.run', side_effect=TimeoutError('lost receipt')):
            with self.assertRaises(TimeoutError):
                apply(self.controller, self.snapshot, self.observation, 'food', self.units)
        record = self.controller.a['workdetails']['food']
        self.assertEqual(record['status'], 'uncertain')
        self.assertEqual(record['unit_ids'], self.units)
        self.assertGreaterEqual(self.controller.loop.save.call_count, 2)

    def test_independent_fresh_mismatch_stays_uncertain(self):
        mismatch = self.matching_observation(unit_ids=[101])
        with patch('fortress_workdetails.run', side_effect=[
                {'status': 'applied', 'enabled': []}, mismatch]):
            result = apply(self.controller, self.snapshot, self.observation, 'food', self.units)
        self.assertIn('uncertain', result)
        self.assertEqual(self.controller.a['workdetails']['food']['status'], 'uncertain')

    def test_labor_enabled_false_stays_uncertain(self):
        checks = [{'id': unit_id, 'labors': {labor: False for labor in TEMPLATES['food'][1]}}
                  for unit_id in self.units]
        with patch('fortress_workdetails.run', side_effect=[
                {'status': 'applied', 'enabled': checks}, self.matching_observation()]):
            result = apply(self.controller, self.snapshot, self.observation, 'food', self.units)
        self.assertIn('uncertain', result)
        self.assertEqual(self.controller.a['workdetails']['food']['status'], 'uncertain')

    def test_fresh_effective_labor_false_or_missing_stays_uncertain(self):
        receipt_checks = [{'id': unit_id, 'labors': {labor: True for labor in TEMPLATES['food'][1]}}
                          for unit_id in self.units]
        for enabled in (False, None):
            with self.subTest(enabled=enabled):
                fresh = self.matching_observation()
                if enabled is False:
                    fresh['enabled'][0]['labors']['BREWER'] = False
                else:
                    fresh.pop('enabled')
                with patch('fortress_workdetails.run', side_effect=[
                        {'status': 'applied', 'enabled': receipt_checks}, fresh]):
                    result = apply(self.controller, self.snapshot, self.observation, 'food', self.units)
                self.assertIn('uncertain', result)
                self.assertEqual(self.controller.a['workdetails']['food']['status'], 'uncertain')
                self.controller.a['workdetails'].clear()

    def test_fresh_match_and_enabled_labor_checks_verify(self):
        checks = [{'id': unit_id, 'labors': {labor: True for labor in TEMPLATES['food'][1]}}
                  for unit_id in self.units]
        with patch('fortress_workdetails.run', side_effect=[
                {'status': 'applied', 'enabled': checks}, self.matching_observation()]):
            result = apply(self.controller, self.snapshot, self.observation, 'food', self.units)
        self.assertIn('verified', result)
        self.assertEqual(self.controller.a['workdetails']['food']['status'], 'verified')


if __name__ == '__main__':
    unittest.main()
