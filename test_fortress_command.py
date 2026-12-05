import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fortress_command import (commander_vacancy, filtered_chooser, reconcile,
                              step, workforce_ready)
from fortress_ui import code as ui_code


def observation(*, adults=12, citizens=12, drink=120, unit_id=-1,
                candidates=(22,), protected=(11,), member_ids=(),
                assignment_id=44, squad_id=7, leader_link=None,
                leader_position=None, unresolved=False, schedule_known=True,
                training=(), direct_orders=0):
    assignments = [{'id': assignment_id, 'role': 'MILITIA_COMMANDER',
                    'unit_id': unit_id, 'squad_id': squad_id}]
    members = []
    for idx, uid in enumerate(member_ids):
        position = idx if leader_position is None else leader_position if idx == 0 else idx
        members.append({'unit_id': uid, 'position': position})
    return {
        'adults': adults, 'citizens': citizens, 'drink': drink,
        'command_assignments': assignments,
        'protected_ids': list(protected),
        'candidates': [{'id': uid, 'axe_skill': 2, 'armor_skill': 1} for uid in candidates],
        'squads': [{'id': squad_id, 'members': members,
                    'leader_assignment': leader_link,
                    'membership_unresolved': unresolved,
                    'direct_orders': direct_orders,
                    'schedule_known': schedule_known,
                    'training_months': list(training)}],
    }


def chooser(candidates=(22,), role='MILITIA_COMMANDER'):
    return {'administrator': {'role': role, 'candidates': [
        {'unit_id': uid, 'name': f'Unit {uid}', 'skill_evidence': 'Observed'}
        for uid in candidates]}}


class CommanderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root_patch = patch('fortress_command.ROOT', Path(self.tmp.name))
        root_patch.start()
        self.addCleanup(root_patch.stop)
        self.snapshot = {'save': 'save-one', 'site': 1, 'versions': {'df': 'test'},
                         'year': 250, 'tick': 1000, 'citizens': 12}
        self.controller = SimpleNamespace(
            a={'deep_city': {'started': True}}, dry_run=False, loop=Mock(),
            steward=Mock(), take_model_turn=Mock(return_value=True))
        self.controller.steward.interface_lock = threading.RLock()
        self.controller.steward._run.return_value = 'ADMIN_PAUSED'

    def test_filtered_chooser_excludes_protected_and_unobserved_units(self):
        native = chooser(candidates=(11, 22, 99))
        filtered = filtered_chooser(native, observation(candidates=(22,), protected=(11,)))
        self.assertEqual([c['unit_id'] for c in filtered['administrator']['candidates']], [22])
        self.assertEqual(len(native['administrator']['candidates']), 3)

    def test_vacancy_requires_one_explicit_unfilled_commander_assignment(self):
        self.assertEqual(commander_vacancy(observation())['id'], 44)
        self.assertIsNone(commander_vacancy({'command_assignments': []}))
        ambiguous = observation()
        ambiguous['command_assignments'].append(dict(ambiguous['command_assignments'][0], id=45))
        self.assertIsNone(commander_vacancy(ambiguous))
        self.assertIsNone(commander_vacancy(observation(unit_id=11)))

    def test_linked_commander_vacancy_requires_empty_resolved_off_duty_squad(self):
        self.assertIsNotNone(commander_vacancy(observation()))
        for obs in (
            observation(member_ids=(11,)),
            observation(unresolved=True),
            observation(direct_orders=1),
            observation(schedule_known=False),
            observation(training=(3,)),
        ):
            with self.subTest(squad=obs['squads'][0]):
                self.assertIsNone(commander_vacancy(obs))
        missing = observation()
        missing['squads'] = []
        self.assertIsNone(commander_vacancy(missing))

    def test_workforce_requires_eight_adults_drink_and_quarter_capacity(self):
        self.assertFalse(workforce_ready(observation(adults=7)))
        self.assertFalse(workforce_ready(observation(drink=119)))
        # Existing squad already has two ordinary members; adding one reaches 3/12.
        self.assertTrue(workforce_ready(observation(member_ids=(11, 12))))
        self.assertFalse(workforce_ready(observation(member_ids=(11, 12, 13))))
        self.assertFalse(workforce_ready(observation(unresolved=True)))

    def test_role_or_receipt_alone_is_not_leader_verification(self):
        record = {'status': 'intent', 'assignment_id': 44, 'unit_id': 22}
        role_only = observation(unit_id=22, leader_link=None, member_ids=(11, 22),
                                leader_position=1)
        reconcile(record, role_only)
        self.assertEqual(record['status'], 'role_only')
        self.assertEqual(record['squad_id'], 7)

        record = {'status': 'uncertain', 'assignment_id': 44, 'unit_id': 22}
        assignment_mismatch = observation(unit_id=22, assignment_id=45,
                                          leader_link=44, member_ids=(22,), leader_position=0)
        reconcile(record, assignment_mismatch)
        self.assertEqual(record['status'], 'uncertain')

    def test_leader_verification_requires_assignment_squad_and_actual_position_zero(self):
        record = {'status': 'intent', 'assignment_id': 44, 'unit_id': 22}
        wrong_squad = observation(unit_id=22, squad_id=8, leader_link=44,
                                  member_ids=(22,), leader_position=0)
        wrong_squad['squads'][0]['id'] = 7
        reconcile(record, wrong_squad)
        self.assertEqual(record['status'], 'role_only')

        record = {'status': 'uncertain', 'assignment_id': 44, 'unit_id': 22}
        linked = observation(unit_id=22, leader_link=44, member_ids=(22,), leader_position=0)
        reconcile(record, linked)
        self.assertEqual(record['status'], 'verified')
        self.assertIn('position-zero', record['evidence'])

    def test_timeout_retains_intent_then_fresh_reconcile_does_not_repeat(self):
        vacant = observation()
        current_ui = {'focus': ['dwarfmode/Info/ADMINISTRATORS/Candidates'],
                      'administrator': {'role': 'MILITIA_COMMANDER',
                                        'candidates': [{'unit_id': 22}]},
                      'signature': 'fresh-sig'}
        with patch('fortress_command.census', side_effect=[vacant, vacant, vacant]), \
             patch('fortress_command.ui_run', side_effect=[
                 {'focus': ['dwarfmode/Default']}, current_ui,
                 RuntimeError('appointment timed out')]) as ui, \
             patch('fortress_command.inspect_candidates', return_value=chooser()), \
             patch('fortress_command.choose_candidate', return_value={'unit_id': 22, 'reason': 'Visible'}), \
             patch('fortress_command.close_inspection'):
            with self.assertRaisesRegex(RuntimeError, 'timed out'):
                step(self.controller, self.snapshot)
        record = self.controller.a['command']['appointment']
        self.assertEqual(record['status'], 'uncertain')
        self.assertEqual(record['assignment_id'], 44)

        role_only = observation(unit_id=22, member_ids=(11, 22), leader_position=1)
        with patch('fortress_command.census', return_value=role_only), \
             patch('fortress_command.ui_run') as ui:
            result = step(self.controller, self.snapshot)
        self.assertIn('role_only', result)
        self.assertEqual(record['status'], 'role_only')
        ui.assert_not_called()

        linked = observation(unit_id=22, leader_link=44, member_ids=(22,), leader_position=0)
        with patch('fortress_command.census', return_value=linked), \
             patch('fortress_command.ui_run') as ui:
            step(self.controller, self.snapshot)
        self.assertEqual(record['status'], 'verified')
        ui.assert_not_called()

    def test_stale_role_or_candidate_after_model_withholds_appointment(self):
        vacant = observation()
        occupied = observation(unit_id=33)
        with patch('fortress_command.census', side_effect=[vacant, occupied]), \
             patch('fortress_command.ui_run', return_value={'focus': ['dwarfmode/Default']}), \
             patch('fortress_command.inspect_candidates', return_value=chooser()), \
             patch('fortress_command.choose_candidate') as choose, \
             patch('fortress_command.close_inspection'):
            result = step(self.controller, self.snapshot)
        self.assertIn('context changed', result)
        choose.assert_not_called()
        self.assertNotIn('appointment', self.controller.a.get('command', {}))

        changed_candidate = observation(candidates=(23,))
        current_ui = {'focus': ['dwarfmode/Info/ADMINISTRATORS/Candidates'],
                      'administrator': {'role': 'MILITIA_COMMANDER',
                                        'candidates': [{'unit_id': 22}]},
                      'signature': 'fresh-sig'}
        with patch('fortress_command.census', side_effect=[vacant, vacant, changed_candidate]), \
             patch('fortress_command.ui_run', side_effect=[
                 {'focus': ['dwarfmode/Default']}, current_ui]) as ui, \
             patch('fortress_command.inspect_candidates', return_value=chooser()), \
             patch('fortress_command.choose_candidate', return_value={'unit_id': 22, 'reason': 'Visible'}), \
             patch('fortress_command.close_inspection'):
            result = step(self.controller, self.snapshot)
        self.assertIn('candidate changed', result)
        self.assertEqual(ui.call_count, 2)
        self.assertNotIn('appointment', self.controller.a.get('command', {}))

    def test_stop_dry_run_and_deep_city_gates(self):
        stop = Path(self.tmp.name) / 'autonomy-runtime' / 'stop'
        stop.parent.mkdir()
        stop.write_text('stop')
        with patch('fortress_command.census') as census, patch('fortress_command.ui_run') as ui:
            self.assertIsNone(step(self.controller, self.snapshot))
        census.assert_not_called()
        ui.assert_not_called()
        stop.unlink()

        self.controller.a['deep_city'] = {}
        with patch('fortress_command.census', return_value=observation()) as census, \
             patch('fortress_command.ui_run') as ui:
            self.assertIsNone(step(self.controller, self.snapshot))
        census.assert_called_once()
        ui.assert_not_called()

        self.controller.a['deep_city'] = {'started': True}
        self.controller.dry_run = True
        with patch('fortress_command.census', return_value=observation()) as census, \
             patch('fortress_command.ui_run') as ui:
            result = step(self.controller, self.snapshot)
        self.assertIn('DRY RUN', result)
        census.assert_called_once()
        ui.assert_not_called()
        self.controller.steward._run.assert_not_called()

    def test_commander_ui_code_adds_native_guard_and_manager_path_is_unchanged(self):
        commander = ui_code(self.snapshot, 'appoint', signature='sig',
                            role='MILITIA_COMMANDER', unit_id=22,
                            allow_appointments=True)
        self.assertTrue(commander.startswith('local military_before='))
        self.assertIn('inspect_return', commander)
        self.assertIn('Commander candidate is protected', commander)

        manager = ui_code(self.snapshot, 'appoint', signature='sig',
                          role='MANAGER', unit_id=22, allow_appointments=True)
        self.assertFalse(manager.startswith('local military_before='))
        self.assertIn('expected_signature', manager)
        with self.assertRaisesRegex(ValueError, 'Invalid administrator appointment'):
            ui_code(self.snapshot, 'appoint', signature='sig', role='OTHER',
                    unit_id=22, allow_appointments=True)


if __name__ == '__main__':
    unittest.main()
