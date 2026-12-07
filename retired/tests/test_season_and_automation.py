import unittest
from unittest.mock import Mock

from automation_trial import COMMANDS, apply
from fortress_season_report import SEASON_TICKS, evaluate


def rows(ticks, drink=(20, 40), food=(30, 60), ids=None):
    out = []
    for i, tick in enumerate(ticks):
        end = i == len(ticks) - 1
        citizens = ids[i] if ids else [1, 2]
        out.append({'fortress': ['s', 5], 'survival_safety': {
            'year': 250, 'tick': tick, 'citizen_ids': citizens,
            'needs': [{'unit_id': u, 'dire_hunger': False, 'dire_thirst': False} for u in citizens],
            'drink': drink[end], 'food': food[end]}})
    return out


FULL = list(range(0, SEASON_TICKS + 1, 1200))


class SeasonTests(unittest.TestCase):
    def test_full_quiet_season_passes(self):
        self.assertEqual(evaluate(rows(FULL))['verdict'], 'PASS')

    def test_short_run_is_not_a_pass(self):
        self.assertEqual(evaluate(rows([0, 1200]))['verdict'], 'IN PROGRESS')
        self.assertEqual(evaluate([])['verdict'], 'NO DATA')

    def test_failures(self):
        ids = [[1, 2]] * (len(FULL) - 1) + [[1]]
        self.assertEqual(evaluate(rows(FULL, ids=ids))['verdict'], 'FAIL')
        self.assertEqual(evaluate(rows(FULL, drink=(40, 40)))['verdict'], 'FAIL')
        self.assertEqual(evaluate(rows([0, SEASON_TICKS]))['verdict'], 'FAIL')
        self.assertEqual(evaluate(rows(FULL), [{'event': 'human_reset_recovery_window'}])['verdict'], 'FAIL')


class AutomationTests(unittest.TestCase):
    def steward(self, **state):
        s = Mock()
        s.state.return_value = {'loaded': True, 'fort': True, 'paused': True, 'save': 'copy', 'site': 1, **state}
        s._run.return_value = 'ok'
        return s

    def test_wrong_save_running_game_or_refusal_changes_nothing(self):
        for s in (self.steward(save='real'), self.steward(paused=False)):
            with self.assertRaises(RuntimeError):
                apply(s, 'copy', lambda _: 'APPLY copy')
            s._run.assert_not_called()
        s = self.steward()
        self.assertFalse(apply(s, 'copy', lambda _: ''))
        s._run.assert_not_called()

    def test_confirmed_apply_runs_fixed_commands(self):
        s = self.steward()
        self.assertTrue(apply(s, 'copy', lambda _: 'APPLY copy'))
        self.assertEqual([c.args for c in s._run.call_args_list], list(COMMANDS))


if __name__ == '__main__':
    unittest.main()
