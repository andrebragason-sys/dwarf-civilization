import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from fortress_management import PlayMonitor


def result(*citizen_ids, year=250, tick=120, needs=None, **extra):
    return {
        'changes': [], 'paused': True,
        'survival_safety': {
            'year': year, 'tick': tick, 'citizen_ids': list(citizen_ids),
            'needs': needs or [{'unit_id': unit_id, 'dire_hunger': False, 'dire_thirst': False}
                               for unit_id in citizen_ids],
            'safe': True,
        },
        **extra,
    }


class PlayMonitorSurvivalJournalTests(unittest.TestCase):
    def test_successful_survival_sample_appends_full_status_jsonl(self):
        with tempfile.TemporaryDirectory() as directory:
            snapshot = {'save': 'save-a', 'site': 4}
            monitor = PlayMonitor(Mock(), snapshot, directory, strict_safety=True,
                                  baseline_ids=[101])
            sample = result(101, 202, year=251, tick=500,
                            needs=[{'unit_id': 101, 'dire_hunger': False, 'dire_thirst': True},
                                   {'unit_id': 202, 'dire_hunger': True, 'dire_thirst': False}],
                            emergency_hold=True)
            monitor.stopping = Mock(side_effect=[False, True])
            monitor.stop_event.wait = Mock()
            with patch('fortress_management.maintain', return_value=sample):
                monitor.run()
            path = Path(directory, 'survival-observations.jsonl')
            rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['fortress'], ['save-a', 4])
            self.assertEqual(rows[0]['year'] if 'year' in rows[0] else rows[0]['survival_safety']['year'], 251)
            self.assertEqual(rows[0]['survival_safety'], sample['survival_safety'])
            self.assertTrue(rows[0]['emergency_hold'])
            self.assertEqual(monitor.baseline_ids, [101, 202])
            self.assertFalse(any(key in rows[0] for key in ('population_events', 'trial_complete', 'accepted')))

    def test_observed_ids_extend_baseline_before_next_check(self):
        with tempfile.TemporaryDirectory() as directory:
            monitor = PlayMonitor(Mock(), {'save': 's', 'site': 1}, directory,
                                  strict_safety=True, baseline_ids=[1])
            monitor.stopping = Mock(side_effect=[False, False, True])
            monitor.stop_event.wait = Mock()
            with patch('fortress_management.maintain', side_effect=[result(1, 2), result(1, 2)]) as call:
                monitor.run()
            self.assertEqual(call.call_args_list[0].kwargs['baseline_ids'], [1])
            self.assertEqual(call.call_args_list[1].kwargs['baseline_ids'], [1, 2])
            lines = Path(directory, 'survival-observations.jsonl').read_text(encoding='utf-8').splitlines()
            self.assertEqual(len(lines), 2)

    def test_journal_rotates_past_its_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, 'survival-observations.jsonl')
            path.write_text('x' * 200, encoding='utf-8')
            monitor = PlayMonitor(Mock(), {'save': 's', 'site': 1}, directory,
                                  strict_safety=True, baseline_ids=[1])
            monitor.stopping = Mock(side_effect=[False, True])
            monitor.stop_event.wait = Mock()
            with patch('fortress_management.JOURNAL_MAX', 100), \
                    patch('fortress_management.maintain', return_value=result(1)):
                monitor.run()
            self.assertEqual(Path(directory, 'survival-observations.old.jsonl').read_text(encoding='utf-8'), 'x' * 200)
            self.assertEqual(len(path.read_text(encoding='utf-8').splitlines()), 1)

    def test_regular_monitor_does_not_create_survival_journal(self):
        with tempfile.TemporaryDirectory() as directory:
            monitor = PlayMonitor(Mock(), {'save': 's', 'site': 1}, directory)
            monitor.stopping = Mock(side_effect=[False, True])
            monitor.stop_event.wait = Mock()
            with patch('fortress_management.maintain', return_value={'paused': True, 'changes': []}):
                monitor.run()
            self.assertFalse(Path(directory, 'survival-observations.jsonl').exists())

    def test_missing_safety_evidence_is_not_journaled_as_success(self):
        with tempfile.TemporaryDirectory() as directory:
            monitor = PlayMonitor(Mock(), {'save': 's', 'site': 1}, directory,
                                  strict_safety=True, baseline_ids=[1])
            monitor.stopping = Mock(side_effect=[False, True])
            monitor.stop_event.wait = Mock()
            with patch('fortress_management.maintain', return_value={'paused': True, 'changes': []}):
                monitor.run()
            self.assertFalse(Path(directory, 'survival-observations.jsonl').exists())
            saved = json.loads(Path(directory, 'play-status.json').read_text(encoding='utf-8'))
            self.assertIn('omitted safety evidence', saved['error'])

    def test_invalid_citizen_ids_fail_closed_without_journaling(self):
        with tempfile.TemporaryDirectory() as directory:
            monitor = PlayMonitor(Mock(), {'save': 's', 'site': 1}, directory,
                                  strict_safety=True)
            monitor.stopping = Mock(side_effect=[False, True])
            monitor.stop_event.wait = Mock()
            with patch('fortress_management.maintain', return_value=result(1, 1)):
                monitor.run()
            self.assertFalse(Path(directory, 'survival-observations.jsonl').exists())
            saved = json.loads(Path(directory, 'play-status.json').read_text(encoding='utf-8'))
            self.assertIn('invalid citizen IDs', saved['error'])

    def test_missing_game_time_or_per_citizen_needs_is_not_journaled(self):
        with tempfile.TemporaryDirectory() as directory:
            monitor = PlayMonitor(Mock(), {'save': 's', 'site': 1}, directory,
                                  strict_safety=True)
            with self.assertRaisesRegex(RuntimeError, 'invalid game time'):
                monitor._append_survival_sample({'fortress': ['s', 1],
                    'survival_safety': {'citizen_ids': [1], 'tick': 0, 'needs': [
                        {'unit_id': 1, 'dire_hunger': False, 'dire_thirst': False}]}})
            with self.assertRaisesRegex(RuntimeError, 'omitted per-citizen needs'):
                monitor._append_survival_sample({'fortress': ['s', 1],
                    'survival_safety': {'citizen_ids': [1], 'year': 1, 'tick': 0}})
            self.assertFalse(Path(directory, 'survival-observations.jsonl').exists())

    def test_append_failure_is_not_suppressed(self):
        with tempfile.TemporaryDirectory() as directory:
            journal_as_directory = Path(directory, 'survival-observations.jsonl')
            journal_as_directory.mkdir()
            monitor = PlayMonitor(Mock(), {'save': 's', 'site': 1}, directory,
                                  strict_safety=True)
            with self.assertRaises(OSError):
                monitor._append_survival_sample({
                    'fortress': ['s', 1], 'survival_safety': {'citizen_ids': [1],
                        'year': 1, 'tick': 0,
                        'needs': [{'unit_id': 1, 'dire_hunger': False, 'dire_thirst': False}]}})


    def test_acknowledged_announcements_are_recorded_and_lease_noise_is_not_printed(self):
        with tempfile.TemporaryDirectory() as directory:
            monitor = PlayMonitor(Mock(), {'save': 's', 'site': 1}, directory)
            monitor.stopping = Mock(side_effect=[False, True])
            monitor.stop_event.wait = Mock()
            result = {'paused': False, 'changes': ['Resumed game time', 'Acknowledged announcement: x'],
                      'announcements': [{'year': 250, 'tick': 5, 'text': 'Migrants have arrived.'}]}
            with patch('fortress_management.maintain', return_value=result), patch('builtins.print') as printed:
                monitor.run()
            lines = Path(directory, 'announcements.jsonl').read_text(encoding='utf-8').splitlines()
            self.assertEqual(json.loads(lines[0])['text'], 'Migrants have arrived.')
            said = ' '.join(str(c.args[0]) for c in printed.call_args_list)
            self.assertNotIn('Resumed game time', said)
            self.assertIn('Acknowledged announcement', said)

    def test_a_lasting_danger_is_overridden_after_the_hold_time(self):
        with tempfile.TemporaryDirectory() as directory:
            monitor = PlayMonitor(Mock(), {'save': 's', 'site': 1}, directory, hold_seconds=90)
            monitor.stopping = Mock(side_effect=[False, False, False, True])
            monitor.stop_event.wait = Mock()
            danger = {'paused': True, 'changes': [], 'danger': True, 'emergency_hold': True, 'hold_reason': 'Low drink'}
            calls = []
            def fake(*args, **kwargs):
                calls.append(kwargs['override'])
                return dict(danger, overridden=kwargs['override'], emergency_hold=not kwargs['override'])
            clock = iter([1000, 1000, 1050, 1050, 1100, 1100, 1100, 1100])
            with patch('fortress_management.maintain', side_effect=fake), \
                    patch('fortress_management.time.time', side_effect=lambda: next(clock)), patch('builtins.print'):
                monitor.run()
            self.assertEqual(calls, [False, False, True])

    def test_cautious_monitor_never_overrides(self):
        with tempfile.TemporaryDirectory() as directory:
            monitor = PlayMonitor(Mock(), {'save': 's', 'site': 1}, directory)
            monitor.danger, monitor.danger_since = 'Low drink', 0
            monitor.stopping = Mock(side_effect=[False, True])
            monitor.stop_event.wait = Mock()
            with patch('fortress_management.maintain', return_value={'paused': True, 'changes': []}) as maintain:
                monitor.run()
            self.assertFalse(maintain.call_args.kwargs['override'])

    def test_continuous_monitor_never_leases_or_holds(self):
        from fortress_management import maintenance_code
        source = maintenance_code('s', 1, strict_safety=True, continuous=True)
        self.assertIn('p.strict_safety and not p.continuous', source)
        with tempfile.TemporaryDirectory() as directory:
            monitor = PlayMonitor(Mock(), {'save': 's', 'site': 1}, directory, continuous=True)
            monitor.stopping = Mock(side_effect=[False, True])
            monitor.stop_event.wait = Mock()
            with patch('fortress_management.maintain', return_value={'paused': False, 'changes': []}) as maintain:
                monitor.run()
            self.assertTrue(maintain.call_args.kwargs['continuous'])
            self.assertTrue(maintain.call_args.kwargs['override'])

if __name__ == '__main__':
    unittest.main()
