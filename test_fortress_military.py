import json
import threading
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fortress_military import code, options, readiness, step


def kit():
    return {'armor': 1, 'helm': 1, 'pants': 1, 'gloves': 2,
            'shoes': 2, 'shield': 1, 'battle_axe': 1}


def observation(*, drink=120, member_ids=(111,), candidates=(102,),
                unresolved=False, leader=True, orders=0, training=(),
                schedule_known=True, barracks=False, signature='stable'):
    members = [{'unit_id': uid, 'position': pos, 'equipped': kit()}
               for pos, uid in enumerate(member_ids)]
    return {
        'citizens': 12, 'adults': 12, 'drink': drink,
        'squads': [{'id': 7, 'members': members, 'open_positions': [1, 2, 3],
                    'training_months': list(training), 'schedule_known': schedule_known,
                    'barracks_verified': barracks, 'barracks_ids': [],
                    'leader_present': leader, 'direct_orders': orders,
                    'membership_unresolved': unresolved}],
        'protected_ids': [101],
        'candidates': [{'id': uid, 'axe_skill': 3, 'armor_skill': 2}
                       for uid in candidates],
        'citizen_equipment': [], 'signature': signature, 'paused': True,
    }


class MilitaryServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root_patch = patch('fortress_military.ROOT', Path(self.tmp.name))
        root_patch.start()
        self.addCleanup(root_patch.stop)
        self.snapshot = {'save': 'save-one', 'site': 1, 'versions': {'df': 'test'},
                         'citizens': 12, 'year': 250, 'tick': 1000}
        self.controller = SimpleNamespace(
            a={'deep_city': {'started': True}}, dry_run=False, loop=Mock(),
            steward=Mock(), take_model_turn=Mock(return_value=True))
        self.controller.steward.interface_lock = threading.RLock()
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'choice_id': '7:1:102'})

    def test_stop_and_dry_run_do_not_write(self):
        stop = Path(self.tmp.name) / 'autonomy-runtime' / 'stop'
        stop.parent.mkdir()
        stop.write_text('stop')
        with patch('fortress_military.run') as native:
            self.assertIsNone(step(self.controller, self.snapshot))
        native.assert_not_called()
        self.controller.steward._run.assert_not_called()

        stop.unlink()
        self.controller.dry_run = True
        with patch('fortress_military.run', return_value=observation()) as native:
            result = step(self.controller, self.snapshot)
        self.assertIn('DRY RUN', result)
        self.assertEqual(native.call_count, 1)
        self.controller.steward._run.assert_not_called()
        self.assertNotIn('recruitment', self.controller.a.get('military', {}))

    def test_deep_city_not_started_only_runs_diagnostics(self):
        self.controller.a['deep_city'] = {}
        with patch('fortress_military.run', return_value=observation()) as native:
            self.assertIsNone(step(self.controller, self.snapshot))
        native.assert_called_once()
        self.controller.take_model_turn.assert_not_called()
        self.controller.steward._run.assert_not_called()

    def test_zero_or_low_drinks_never_recruit(self):
        for drink in (0, 119):
            with self.subTest(drink=drink):
                self.controller.take_model_turn.reset_mock()
                self.controller.steward._run.reset_mock()
                with patch('fortress_military.run', return_value=observation(drink=drink)) as native:
                    self.assertIsNone(step(self.controller, self.snapshot))
                native.assert_called_once()
                self.controller.take_model_turn.assert_not_called()
                self.controller.steward._run.assert_not_called()

    def test_protected_worker_is_excluded_from_recruitment_choices(self):
        obs = observation(candidates=(101, 102))
        choices = options(obs)
        self.assertEqual([choice['unit_id'] for choice in choices], [102])
        self.assertNotIn(101, [choice['unit_id'] for choice in choices])

    def test_unresolved_members_leader_orders_schedule_and_quarter_capacity_gate(self):
        cases = (
            observation(unresolved=True),
            observation(leader=False),
            observation(orders=1),
            observation(training=(4,)),
            observation(member_ids=(111, 112, 113)),
        )
        for obs in cases:
            with self.subTest(squad=obs['squads'][0]):
                self.assertEqual(options(obs), [])
        self.assertTrue(options(observation(member_ids=(111, 112))))

    def test_unknown_schedule_and_unverified_barracks_cannot_be_ready(self):
        obs = observation(schedule_known=False, barracks=False)
        result = readiness(obs)
        self.assertFalse(result['ready'])
        self.assertIn('schedule_incomplete', result['blockers'])
        self.assertIn('barracks_unverified', result['blockers'])
        self.assertFalse(result['squads'][0]['barracks_verified'])
        self.assertIn('not demonstrated training', result['boundary'])

    def test_wrong_model_choice_id_is_rejected_before_pause_or_recruitment(self):
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'choice_id': 'invented:1:999'})
        with patch('fortress_military.run', return_value=observation()):
            with self.assertRaisesRegex(ValueError, 'Unlisted'):
                step(self.controller, self.snapshot)
        self.controller.steward._run.assert_not_called()
        self.assertNotIn('recruitment', self.controller.a.get('military', {}))

    def test_changed_signature_after_inference_withholds_recruitment(self):
        initial = observation(signature='before')
        changed = observation(signature='after')
        self.controller.steward._run.return_value = 'ADMIN_PAUSED'
        with patch('fortress_military.run', side_effect=[initial, changed]) as native:
            result = step(self.controller, self.snapshot)
        self.assertIn('context changed', result)
        self.assertEqual([call.args[2] if len(call.args) > 2 else 'inspect'
                          for call in native.call_args_list], ['inspect', 'inspect'])
        self.controller.steward._run.assert_called_once()
        self.assertNotIn('recruitment', self.controller.a.get('military', {}))

    def test_timeout_intent_reconciles_only_from_independent_membership_observation(self):
        initial = observation()
        assigned = observation(member_ids=(111, 102), candidates=())
        # Position 1 appears only in the later observed squad membership.
        self.controller.steward._run.return_value = 'ADMIN_PAUSED'
        with patch('fortress_military.run', side_effect=[initial, initial,
                RuntimeError('lost recruit receipt')]):
            with self.assertRaisesRegex(RuntimeError, 'lost recruit receipt'):
                step(self.controller, self.snapshot)
        record = self.controller.a['military']['recruitment']
        self.assertEqual(record['status'], 'uncertain')

        with patch('fortress_military.run', return_value=assigned) as native:
            result = step(self.controller, self.snapshot)
        self.assertIn('unresolved', result) if result else None
        self.assertEqual(record['status'], 'verified')
        native.assert_called_once()
        self.controller.steward._run.assert_called_once()

    def test_mutation_code_rejects_leader_position_zero_and_missing_gate(self):
        with self.assertRaisesRegex(ValueError, 'disabled'):
            code(self.snapshot, 'recruit', signature='sig', unit_id=102,
                 squad_id=7, position=1)
        with self.assertRaisesRegex(ValueError, 'position'):
            code(self.snapshot, 'recruit', signature='sig', unit_id=102,
                 squad_id=7, position=0, allow_changes=True)


if __name__ == '__main__':
    unittest.main()
