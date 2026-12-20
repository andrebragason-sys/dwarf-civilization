import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
import threading
from unittest.mock import Mock,patch
from fortress_ai import Steward, validate


class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.s = Steward({'df_directory': '.', 'dfhack_executable': 'unused.exe', 'model': 'unused'})
        self.s._run = Mock(return_value='OK')
        self.s.audit = Mock()
        self.state = {'loaded': True, 'fort': True, 'paused': True, 'save': 'test', 'site': 1}
        self.s.state = Mock(return_value=self.state)
        self.plan = {'message': 'Propose beds.', 'item': 'bed', 'amount': 2}

    def test_rejects_injection_and_noninteger_amounts(self):
        for item, amount in [('bed; die', 2), ('bed', True), ('bed', '2'),
                             ('bed', 0), ('bed', 101), ('bed', 1.5), ('', 2)]:
            with self.subTest(item=item, amount=amount), self.assertRaises(ValueError):
                validate(dict(self.plan, item=item, amount=amount))

    def test_interface_session_blocks_competing_game_commands(self):
        steward=Steward({'df_directory':'.','dfhack_executable':'unused','model':'unused'})
        started=threading.Event();finished=threading.Event()
        def competing_call():
            started.set()
            steward._run('lua','read-only probe')
            finished.set()
        with patch('fortress_ai.subprocess.run',return_value=Mock(returncode=0,stdout='OK',stderr='')) as process:
            with steward.interface_lock:
                worker=threading.Thread(target=competing_call)
                worker.start();self.assertTrue(started.wait(1))
                self.assertFalse(finished.wait(0.05))
                process.assert_not_called()
            worker.join(2)
            self.assertTrue(finished.is_set())
            process.assert_called_once()

    def test_readonly_never_asks_or_executes(self):
        ask = Mock(side_effect=AssertionError('must not prompt'))
        self.s.offer(self.plan, self.state, ask)
        self.s._run.assert_not_called()

    def test_approval_must_match_exact_order(self):
        self.s.allow_orders = True
        for answer in ['', 'y', 'APPROVE ConstructBed 3']:
            self.s.offer(self.plan, self.state, lambda _: answer)
        self.s._run.assert_not_called()

    def test_changed_fortress_blocks_execution(self):
        self.s.allow_orders = True
        self.s.state.return_value = dict(self.state, save='different')
        with self.assertRaises(RuntimeError):
            self.s.offer(self.plan, self.state, lambda _: 'APPROVE ConstructBed 2')
        self.s._run.assert_not_called()

    def test_unpaused_blocks_execution(self):
        self.s.allow_orders = True
        with self.assertRaises(RuntimeError):
            self.s.offer(self.plan, dict(self.state, paused=False), Mock())
        self.s._run.assert_not_called()

    def test_approved_command_uses_fixed_arguments(self):
        self.s.allow_orders = True
        self.s.offer(self.plan, self.state, lambda _: 'APPROVE ConstructBed 2')
        self.s._run.assert_called_once_with('workorder', 'ConstructBed', '2')

    def test_unknown_outcome_blocks_retry(self):
        self.s.allow_orders = True
        self.s._run.side_effect = TimeoutError()
        for _ in range(2):
            with self.assertRaises(RuntimeError):
                self.s.offer(self.plan, self.state, lambda _: 'APPROVE ConstructBed 2')
        self.assertEqual(self.s._run.call_count, 1)


if __name__ == '__main__':
    unittest.main()
