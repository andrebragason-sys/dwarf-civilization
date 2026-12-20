import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from fortress_management import maintain, maintenance_code, PlayMonitor
from fortress_chronicle import Chronicle


class ManagementTests(unittest.TestCase):
    def test_dry_run_never_calls_game(self):
        steward = Mock()
        maintain(steward, {'save': 'x', 'site': 1}, dry_run=True)
        steward._run.assert_not_called()

    def test_multiline_native_response_with_command_output(self):
        steward = Mock()
        steward._run.return_value = 'tool output\nMAINTENANCE_RESULT:' + json.dumps({'paused': False}, indent=2)
        self.assertFalse(maintain(steward, {'save': 'x', 'site': 1})['paused'])

    def test_guard_precedes_all_mutations_and_no_confirmation_key(self):
        code = maintenance_code('region1', 1)
        self.assertLess(code.index('Fortress changed'), code.index('simulateInput'))
        self.assertLess(code.index('Fortress changed'), code.index('pause_state=false'))
        self.assertIn("f=='dwarfmode/Help'", code)
        self.assertNotIn('SELECT', code)

    def test_stop_file_prevents_maintenance(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, 'stop').touch()
            monitor = PlayMonitor(Mock(), {}, directory)
            with patch('fortress_management.maintain') as call:
                monitor.run()
                call.assert_not_called()

    def test_emergency_guard_runs_before_unpause(self):
        source=maintenance_code('fort',1)
        self.assertIn('p.unpause and not blocked and df.global.pause_state',source)
        self.assertIn('local blocked=emergency and not (p.override or p.continuous)',source)
        self.assertLess(source.index('pause_state=true'),source.index('pause_state=false'))
        self.assertIn('minimum_drink_reserve=reserve',source)

    def test_year_rollover_and_no_duplicate_narrative(self):
        with tempfile.TemporaryDirectory() as directory:
            chronicle = Chronicle(Path(directory))
            s = {'save': 'region1', 'site': 1, 'year': 250, 'tick': 400000, 'reports': []}
            chronicle.capture(s)
            self.assertEqual(chronicle.data['pending'], [])
            chronicle.capture(dict(s, year=251, tick=2))
            client = Mock()
            client.chat.return_value.message.content = 'A quiet founding year. The surviving observations are sparse.'
            path = chronicle.generate_pending(client, 'model')
            self.assertTrue(path.exists())
            chronicle.capture(dict(s, year=251, tick=3))
            self.assertIsNone(chronicle.generate_pending(client, 'model'))
            client.chat.assert_called_once()
            with self.assertRaises(ValueError):
                chronicle.capture(s)

    def test_overlong_narrative_stays_pending(self):
        with tempfile.TemporaryDirectory() as directory:
            c = Chronicle(Path(directory))
            c.capture({'save': 'x', 'site': 1, 'year': 1, 'tick': 0})
            c.capture({'save': 'x', 'site': 1, 'year': 2, 'tick': 0})
            client = Mock()
            client.chat.return_value.message.content = 'word ' * 1001
            with self.assertRaises(ValueError):
                c.generate_pending(client, 'model')
            self.assertEqual(c.data['pending'], [1])
            self.assertFalse((c.directory / 'year-1.txt').exists())
