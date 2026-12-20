import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from fortress_ai import Steward
from fortress_autonomy import AutonomousController
from fortress_capabilities import phase_capabilities
from fortress_chronicle import Chronicle, select_events, spread
from fortress_goals import PHASES, evaluate_phases
from fortress_loop import GoalLoop


class PriorityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = patch('fortress_autonomy.ROOT', Path(self.tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.s = {'loaded': True, 'fort': True, 'save': 'r', 'site': 1, 'year': 250, 'tick': 10,
                  'paused': True, 'citizens': 7, 'manager_count': 1, 'inventory': {'WOOD': 30},
                  'installed': {}, 'workshops': {'Carpenters': 1}, 'orders': [], 'professions': {}}
        steward = Steward({'df_directory': '.', 'dfhack_executable': 'unused', 'model': 'unused'})
        steward._run = Mock(return_value=json.dumps(self.s))
        self.model = Mock()
        steward.client = Mock(return_value=self.model)
        loop = GoalLoop(steward, {'goal': 'City', 'milestones': []}, Path(self.tmp.name))
        self.c = AutonomousController(loop)
        self.c.use_planner = True
        self.c.model_budget = 1

    def answer(self, focus):
        self.model.chat.return_value.message.content = json.dumps({'focus': focus, 'reason': 'test'})

    def test_model_may_wait(self):
        self.answer('wait')  # 0.100.253: the model is asked only with two choices or more
        self.assertEqual(self.c.prioritize(self.s, ['production', 'farming']), 'wait')

    def test_unoffered_or_failed_choice_keeps_default_order(self):
        self.answer('dig_to_magma')
        self.assertIsNone(self.c.prioritize(self.s, ['production', 'farming']))
        self.model.chat.side_effect = TimeoutError()
        self.assertIsNone(self.c.prioritize(self.s, ['production', 'farming']))

    def test_backoff_or_disabled_planner_makes_no_call(self):
        self.c.model_budget = 0
        self.assertIsNone(self.c.prioritize(self.s, ['production']))
        self.c.model_budget, self.c.use_planner = 1, False
        self.assertIsNone(self.c.prioritize(self.s, ['production']))
        self.model.chat.assert_not_called()

    def test_unreachable_services_are_not_offered(self):
        names = ['starter', 'excavation', 'farming', 'military', 'production']
        self.assertEqual(self.c.offered(names), ['excavation', 'production'])
        self.c.a['excavation'] = {'complete': True}
        self.assertEqual(self.c.offered(names), ['farming', 'production'])

    def test_production_choice_may_observe_even_when_orders_are_eligible(self):
        self.model.chat.return_value.message.content = json.dumps(
            {'diagnosis': 'Water first', 'action': 'observe', 'item': '', 'amount': 0, 'expected': 'Wait'})
        decision = self.c.diagnose(self.s, [{'item': 'bed', 'max_amount': 2}])
        self.assertEqual(decision['action'], 'observe')
        schema = self.model.chat.call_args.kwargs['format']['properties']
        self.assertIn('observe', schema['action']['enum'])
        self.assertIn('', schema['item']['enum'])


class PhaseTests(unittest.TestCase):
    def test_registered_services_satisfy_starter_tool_requirements(self):
        result = {p['id']: p for p in evaluate_phases({}, phase_capabilities())}
        self.assertEqual(result['starter']['missing_capabilities'], [])
        self.assertEqual(result['starter']['status'], 'blocked_prerequisite')
        self.assertIn('district_planning', result['survey']['missing_capabilities'])
        self.assertNotIn('military_control', phase_capabilities())


class StoryTests(unittest.TestCase):
    def test_samples_cover_the_whole_year(self):
        with tempfile.TemporaryDirectory() as directory:
            c = Chronicle(Path(directory))
            for i in range(600):
                c.capture({'save': 'x', 'site': 1, 'year': 1, 'tick': i * 600, 'citizens': 7 + i})
            ticks = [s['tick'] for s in c.data['years']['1']['samples']]
            self.assertEqual(len(ticks), 120)
            self.assertEqual((ticks[0], ticks[-1]), (0, 599 * 600))
            self.assertTrue(any(150000 < t < 200000 for t in ticks))
            picked = spread(ticks, 12)
            self.assertEqual((len(picked), picked[0], picked[-1]), (12, ticks[0], ticks[-1]))

    def test_early_death_survives_a_noisy_year(self):
        events = [{'id': 0, 'text': 'Urist has been found dead, dehydrated.'}]
        events += [{'id': i, 'text': 'Cancels job.'} for i in range(1, 1000)]
        chosen = select_events(events)
        self.assertEqual(len(chosen), 150)
        self.assertEqual(chosen[0]['id'], 0)
        self.assertEqual([e['id'] for e in chosen], sorted(e['id'] for e in chosen))


if __name__ == '__main__':
    unittest.main()
