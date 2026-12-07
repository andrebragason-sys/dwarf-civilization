import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fortress_training import PATTERNS, choices, configured, step
from test_fortress_military import kit


def squad(*, squad_id=7, current_routine=0, training_months=(), schedule_known=True,
          minimums=(10, 10, 10, 10, 10, 10), members=None,
          barracks_usable=True, direct_orders=0, rest_options=(0,),
          routine_index=1, months=None):
    return {
        'id': squad_id,
        'members': members if members is not None else [
            {'unit_id': 11, 'equipped': kit()},
            {'unit_id': 12, 'equipped': kit()},
        ],
        'leader_present': True, 'membership_unresolved': False,
        'barracks_usable': barracks_usable, 'direct_orders': direct_orders,
        'current_routine': current_routine, 'training_months': list(training_months),
        'schedule_known': schedule_known,
        'training_options': [{'routine_index': routine_index,
                              'months': list(PATTERNS[0] if months is None else months),
                              'minimums': list(minimums), 'min_count': 2}],
        'rest_options': list(rest_options),
    }


def observation(*, drink=120, squads=None, signature='training-signature'):
    return {'citizens': 12, 'adults': 12, 'drink': drink,
            'protected_ids': [], 'signature': signature,
            'squads': [squad()] if squads is None else squads}


class TrainingServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root_patch = patch('fortress_training.ROOT', Path(self.tmp.name))
        root_patch.start()
        self.addCleanup(root_patch.stop)
        self.snapshot = {'save': 'save-one', 'site': 1, 'versions': {'df': 'test'},
                         'year': 250, 'tick': 1000}
        self.controller = SimpleNamespace(
            a={'deep_city': {'started': True}}, dry_run=False, loop=Mock(),
            steward=Mock(), take_model_turn=Mock(return_value=True))
        self.controller.steward.interface_lock = threading.RLock()
        self.controller.steward._run.return_value = 'ADMIN_PAUSED'
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'choice_id': '7:1'})

    def test_only_checked_staggered_schedule_is_offered(self):
        obs = observation()
        self.assertEqual(choices(obs), [{
            'id': '7:1', 'squad_id': 7, 'routine_index': 1, 'months': list(PATTERNS[0])}])
        bad_equipment = kit()
        bad_equipment['armor'] = 0
        bad_kit = observation(squads=[squad(members=[
            {'unit_id': 11, 'equipped': bad_equipment},
            {'unit_id': 12, 'equipped': kit()}])])
        protected = observation(squads=[squad(members=[
            {'unit_id': 11, 'equipped': kit()},
            {'unit_id': 12, 'equipped': kit()}])])
        protected['protected_ids'] = [12]
        low_drink = observation(drink=119)
        constant = observation(squads=[squad(months=tuple(range(12)))])
        for bad in (bad_kit, protected, low_drink, constant):
            with self.subTest(observation=bad):
                self.assertEqual(choices(bad), [])

    def test_dry_run_never_pauses_or_configures(self):
        self.controller.dry_run = True
        with patch('fortress_training.run', return_value=observation()) as native:
            result = step(self.controller, self.snapshot)
        self.assertIn('DRY RUN', result)
        native.assert_called_once()
        self.controller.steward._run.assert_not_called()
        self.assertNotIn('operation', self.controller.a.get('training', {}))

    def test_configured_reconciliation_requires_pattern_all_two_minimums_and_current_id(self):
        record = {'routine_index': 1, 'months': list(PATTERNS[0],)}
        good = squad(current_routine=1, minimums=[2] * 6)
        self.assertTrue(configured(good, record))
        cases = (
            squad(current_routine=0, minimums=[2] * 6),
            squad(current_routine=1, minimums=[2, 2, 2, 2, 2, 10]),
            squad(current_routine=1, minimums=[2] * 6, months=tuple(range(12))),
        )
        for bad in cases:
            with self.subTest(squad=bad):
                self.assertFalse(configured(bad, record))

    def test_timed_out_training_reconciles_only_from_independent_configuration(self):
        initial = observation()
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'choice_id': '7:1'})
        with patch('fortress_training.run', side_effect=[initial, initial,
                RuntimeError('configuration receipt lost')]):
            with self.assertRaisesRegex(RuntimeError, 'receipt lost'):
                step(self.controller, self.snapshot)
        record = self.controller.a['training']['operations']['7']
        self.assertEqual(record['status'], 'uncertain')

        for configured_squad in (
            squad(current_routine=0, minimums=[2] * 6),
            squad(current_routine=1, minimums=[2, 2, 2, 2, 10, 2]),
            squad(current_routine=1, minimums=[2] * 6, months=tuple(range(12))),
        ):
            current = observation(squads=[configured_squad])
            with patch('fortress_training.run', return_value=current):
                self.assertIsNone(step(self.controller, self.snapshot))
            self.assertEqual(record['status'], 'uncertain')

        verified = observation(squads=[squad(current_routine=1, minimums=[2] * 6,
                                             training_months=PATTERNS[0])])
        with patch('fortress_training.run', return_value=verified) as native:
            result = step(self.controller, self.snapshot)
        self.assertIsNone(result)
        self.assertEqual(record['status'], 'configuration_verified')
        native.assert_called_once()
        self.controller.steward._run.assert_called_once()

    def test_stale_signature_withholds_training_change(self):
        initial = observation(signature='before')
        changed = observation(signature='after')
        with patch('fortress_training.run', side_effect=[initial, changed]) as native:
            result = step(self.controller, self.snapshot)
        self.assertIn('context changed', result)
        self.assertEqual(native.call_count, 2)
        self.controller.steward._run.assert_called_once()
        self.assertEqual(self.controller.a['training']['operations'], {})

    def test_shortage_after_verified_training_uses_guarded_rest_preset(self):
        record = {'squad_id': 7, 'routine_index': 1, 'months': list(PATTERNS[0]),
                  'mode': 'train', 'status': 'configuration_verified'}
        self.controller.a['training'] = {'operation': record, 'operations': {'7': record}}
        shortage = observation(drink=100, squads=[squad(current_routine=1,
            training_months=PATTERNS[0], minimums=[2] * 6)])
        rested = observation(drink=100, squads=[squad(current_routine=0,
            training_months=(), minimums=[2] * 6)])
        with patch('fortress_training.run', side_effect=[shortage, shortage,
                {'status': 'rest_configured'}, rested]) as native:
            result = step(self.controller, self.snapshot)
        self.assertIn('rest_verified', result)
        active_record = self.controller.a['training']['operations']['7']
        self.assertEqual(active_record['mode'], 'rest')
        self.assertEqual(active_record['status'], 'rest_verified')
        self.assertEqual([call.args[2] if len(call.args) > 2 else 'inspect'
                          for call in native.call_args_list], ['inspect', 'inspect', 'rest', 'inspect'])
        rest_call = native.call_args_list[2]
        self.assertEqual(rest_call.kwargs['routine_index'], 0)
        self.assertEqual(rest_call.kwargs['source_routine'], 1)
        self.assertEqual(rest_call.kwargs['months'], list(PATTERNS[0]))

    def test_pending_rest_intent_does_not_retry_while_training_schedule_remains(self):
        record = {'squad_id': 7, 'routine_index': 1, 'months': list(PATTERNS[0]),
                  'mode': 'rest', 'rest_index': 0, 'status': 'intent'}
        self.controller.a['training'] = {'operation': record, 'operations': {'7': record}}
        still_training = observation(squads=[squad(current_routine=1,
            training_months=PATTERNS[0], minimums=[2] * 6)])
        with patch('fortress_training.run', return_value=still_training) as native:
            result = step(self.controller, self.snapshot)
            self.assertIsNone(result)
        self.assertEqual(record['status'], 'intent')
        native.assert_called_once()
        self.controller.take_model_turn.assert_not_called()
        self.controller.steward._run.assert_not_called()

    def test_unknown_training_outcome_is_not_retried(self):
        initial = observation()
        with patch('fortress_training.run', side_effect=[initial, initial,
                RuntimeError('unknown outcome')]):
            with self.assertRaisesRegex(RuntimeError, 'unknown outcome'):
                step(self.controller, self.snapshot)
        record = self.controller.a['training']['operations']['7']
        self.assertEqual(record['status'], 'uncertain')
        self.controller.take_model_turn.reset_mock()
        with patch('fortress_training.run', return_value=initial) as native:
            step(self.controller, self.snapshot)
        native.assert_called_once()
        self.controller.take_model_turn.assert_not_called()

    def test_manual_change_to_verified_training_is_preserved_as_superseded(self):
        record = {'squad_id': 7, 'routine_index': 1, 'months': list(PATTERNS[0]),
                  'mode': 'train', 'status': 'configuration_verified'}
        self.controller.a['training'] = {'operation': record, 'operations': {'7': record}}
        changed = observation(squads=[squad(current_routine=0, minimums=[10] * 6)])
        with patch('fortress_training.run', return_value=changed) as native:
            step(self.controller, self.snapshot)
        self.assertEqual(record['status'], 'superseded')
        native.assert_called_once()
        self.controller.take_model_turn.assert_not_called()

    def test_equipment_loss_during_active_rotation_is_reported_without_rewriting_schedule(self):
        record = {'squad_id': 7, 'routine_index': 1, 'months': list(PATTERNS[0]),
                  'mode': 'train', 'status': 'configuration_verified'}
        self.controller.a['training'] = {'operation': record, 'operations': {'7': record}}
        worn = kit()
        worn['armor'] = 0
        active = squad(current_routine=1, training_months=PATTERNS[0], minimums=[2] * 6,
                       members=[{'unit_id': 11, 'equipped': worn},
                                {'unit_id': 12, 'equipped': kit()}])
        with patch('fortress_training.run', return_value=observation(squads=[active])) as native:
            self.assertIsNone(step(self.controller, self.snapshot))
        self.assertEqual(record['status'], 'configuration_verified')
        self.assertFalse(record['equipment_complete'])
        native.assert_called_once()
        self.controller.steward._run.assert_not_called()
        self.controller.take_model_turn.assert_not_called()

    def test_healthy_first_squad_does_not_block_training_second_squad(self):
        first = squad(squad_id=7, current_routine=1, training_months=PATTERNS[0],
                      minimums=[2] * 6)
        second = squad(squad_id=8, current_routine=0)
        initial = observation(squads=[first, second])
        initial['citizens'] = initial['adults'] = 20
        initial['drink'] = 200
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'choice_id': '8:1'})
        configured_obs = observation(squads=[squad(squad_id=8, current_routine=1,
            training_months=PATTERNS[0], minimums=[2] * 6)])
        configured_obs['citizens'] = configured_obs['adults'] = 20
        configured_obs['drink'] = 200
        with patch('fortress_training.run', side_effect=[initial, initial,
                {'status': 'configured'}, configured_obs]) as native:
            result = step(self.controller, self.snapshot)
        self.assertIn('configuration_verified', result)
        record = self.controller.a['training']['operations']['8']
        self.assertEqual(record['squad_id'], 8)
        self.assertEqual([call.args[2] if len(call.args) > 2 else 'inspect'
                          for call in native.call_args_list], ['inspect', 'inspect', 'train', 'inspect'])


if __name__ == '__main__':
    unittest.main()
