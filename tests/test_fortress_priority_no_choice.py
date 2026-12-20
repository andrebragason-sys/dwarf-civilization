import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import types
import unittest
from unittest import mock

import fortress_autonomy as fa


def controller(automation='orders_verified'):
    c = object.__new__(fa.AutonomousController)
    c.a = {'skills': {'automation': {'status': automation}}, 'excavation': {'complete': True}, 'planner': {'history': [], 'idle': []}}
    c.use_planner = True
    c.model_budget = 1
    c.dry_run = True
    c.events = []
    c.loop = types.SimpleNamespace(event=lambda name, **kw: c.events.append(name))
    return c


SNAP = {'year': 276, 'tick': 44000, 'citizens': 186, 'supplies': {}}


class PriorityNoChoiceTest(unittest.TestCase):
    def test_applied_automation_is_not_offered(self):
        self.assertEqual(controller().offered(['starter', 'automation', 'farming']), ['farming'])
        self.assertEqual(controller('pending').offered(['automation']), ['automation'])

    def test_the_model_is_not_asked_without_a_choice(self):
        c = controller()
        with mock.patch('fortress_planner.choose_focus', side_effect=AssertionError('asked')):
            self.assertIsNone(c.prioritize(SNAP, []))
            self.assertEqual(c.prioritize(SNAP, ['expansion']), 'expansion')
        self.assertEqual(c.a['planner']['strategy']['focus'], 'no choice')

    def test_two_choices_still_ask(self):
        c = controller()
        with mock.patch('fortress_planner.choose_focus', return_value={'focus': 'expansion', 'reason': 'r'}) as ask:
            self.assertEqual(c.prioritize(SNAP, ['expansion', 'automation']), 'expansion')
            ask.assert_called_once()


if __name__ == '__main__':
    unittest.main()
