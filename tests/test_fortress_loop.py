import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from fortress_ai import Steward
from fortress_loop import GoalLoop, lock, main


class LoopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.s = Steward({'df_directory': '.', 'dfhack_executable': 'unused', 'model': 'unused'})
        self.snapshot = {'loaded': True, 'fort': True, 'save': 'test', 'site': 1,
                         'paused': True, 'tick': 100, 'year': 100, 'orders': [],
                         'citizens': 7, 'buildings': {'Bed': 1}}
        self.s._run = Mock(side_effect=lambda *args: json.dumps(self.snapshot) if args[0] == 'lua' else 'OK')
        self.s.audit = Mock()
        self.s.propose = Mock(return_value={'message': 'Two beds.', 'item': 'bed', 'amount': 2})
        self.goal = {'goal': 'City', 'milestones': [{'id': 'housing', 'title': 'Housing',
                     'criteria': 'Human confirms installed beds.', 'items': ['bed']}]}
        self.loop = GoalLoop(self.s, self.goal, self.directory)

    def test_survival_only_flag_requires_explicit_autonomous_mode(self):
        with patch.object(sys, 'argv', ['fortress_loop.py', '--survival-only']):
            with self.assertRaises(SystemExit) as raised:
                main()
        self.assertEqual(raised.exception.code, 2)

    def test_cycle_only_reads_and_persists_pending(self):
        self.loop.cycle()
        self.loop.cycle()
        self.s.propose.assert_called_once()
        self.assertTrue(all(c.args[0] == 'lua' for c in self.s._run.call_args_list))
        restarted = GoalLoop(self.s, self.goal, self.directory)
        self.assertEqual(restarted.memory['pending']['plan']['amount'], 2)

    def test_changed_save_is_blocked(self):
        self.loop.cycle()
        self.snapshot['save'] = 'other'
        with self.assertRaises(RuntimeError):
            self.loop.cycle()

    def test_outstanding_order_blocks_duplicate(self):
        for left, total in [(2, 2), (0, 0)]:
            self.snapshot['orders'] = [{'job': 'ConstructBed', 'left': left, 'total': total}]
            with self.assertRaises(ValueError):
                self.loop.cycle()
        self.assertIsNone(self.loop.memory['pending'])

    def test_nonmilestone_action_rejected(self):
        self.goal['milestones'][0]['items'] = []
        with self.assertRaises(ValueError):
            self.loop.cycle()

    def test_stale_proposal_cannot_be_approved(self):
        self.loop.cycle()
        self.snapshot['tick'] += 1
        with self.assertRaises(RuntimeError):
            self.loop.review(Mock(return_value='APPROVE ConstructBed 2'))
        self.assertTrue(all(c.args[0] == 'lua' for c in self.s._run.call_args_list))

    def test_approved_order_and_resume(self):
        self.loop.cycle()
        self.loop.review(lambda _: 'APPROVE ConstructBed 2')
        commands = [c.args for c in self.s._run.call_args_list if c.args[0] != 'lua']
        self.assertEqual(commands, [('workorder', 'ConstructBed', '2')])
        self.assertIsNone(self.loop.memory['pending'])
        self.assertFalse(self.loop.memory['uncertain'])

    def test_crash_marker_survives_restart_and_blocks_retry(self):
        self.loop.cycle()
        def run(*args):
            if args[0] == 'lua':
                return json.dumps(self.snapshot)
            raise TimeoutError()
        self.s._run.side_effect = run
        with self.assertRaises(RuntimeError):
            self.loop.review(lambda _: 'APPROVE ConstructBed 2')
        restarted = GoalLoop(self.s, self.goal, self.directory)
        self.assertTrue(restarted.memory['uncertain'])
        with self.assertRaises(RuntimeError):
            restarted.review(Mock())
        with self.assertRaises(RuntimeError):
            restarted.note('try again')

    def test_milestones_need_human_evidence(self):
        self.loop.cycle()
        with self.assertRaises(ValueError):
            self.loop.complete('housing', '')
        self.assertEqual(self.loop.memory['completed'], [])
        self.loop.complete('housing', 'I verified the installed beds and assignments.')
        self.assertIsNone(self.loop.milestone())

    def test_unchanged_snapshot_does_not_call_model(self):
        self.loop.cycle()
        self.loop.memory['pending'] = None
        self.snapshot['tick'] += 100
        self.loop.cycle()
        self.s.propose.assert_called_once()

    def test_exclusive_process_lock(self):
        with lock(self.directory):
            with self.assertRaises(RuntimeError):
                with lock(self.directory):
                    pass


if __name__ == '__main__':
    unittest.main()
