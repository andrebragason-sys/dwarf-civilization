"""0.100.334: orders the manager leaves unapproved for a game day are approved directly."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


class LateApprovalTest(unittest.TestCase):
    def test_a_day_late_is_approved(self):
        from fortress_skills import brew_step
        c = SimpleNamespace(a={'skills': {'well': {'status': 'working'}}}, steward=MagicMock(), loop=MagicMock(), dry_run=False)
        state = {'citizens': 50, 'drink': 2000, 'plants': 10, 'growths': 0, 'still': True, 'empty_barrels': 50,
                 'blocks': 20, 'buckets': 3, 'mechanisms': 2, 'chains': 2, 'hard_boulders': 5, 'logs': 100,
                 'manager': True, 'orders': [], 'pending': {}, 'free': {}, 'carpenter': True, 'unvalidated': [45, 76],
                 'validated': 0}
        calls = []
        def supply(steward, snapshot, validate=False, **kw):
            calls.append(validate)
            return dict(state, validated=2 if validate else 0)
        def direct(steward, snapshot, want, **kw):
            return {'added': {}, 'jobs': {}, 'missing': [], 'metal': {}}
        with patch('fortress_skills.idle', return_value=False), patch('fortress_skills.supply', side_effect=supply), \
                patch('fortress_food.food', return_value={'food': 2300, 'farm_tiles': 300, 'threshold': 564}), \
                patch('fortress_skills.direct_jobs', side_effect=direct, create=True):
            for tick in (1000, 1700, 2400):
                brew_step(c, {'year': 283, 'tick': tick, 'citizens': 50, 'save': 's', 'site': 1, 'manager_count': 1})
        self.assertEqual(calls[:3], [False, False, True])   # Seen at 1000; at 2400 a day has passed: approved.


if __name__ == '__main__':
    unittest.main()
