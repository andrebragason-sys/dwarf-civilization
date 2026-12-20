import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fortress_priorities import MOVABLE, step


class PriorityLadderTests(unittest.TestCase):
    def setUp(self):
        self.model = MagicMock()
        self.c = SimpleNamespace(a={'skills': {}}, dry_run=False,
                                 steward=SimpleNamespace(client=lambda: self.model, model='m'),
                                 loop=MagicMock(), lessons=MagicMock())
        self.c.lessons.recent.return_value = []
        self.s = {'year': 254, 'tick': 10, 'citizens': 10, 'supplies': {'DRINK': 30}}

    def answer(self, value):
        self.model.chat.return_value.message.content = json.dumps(value)

    def test_survival_is_pinned_and_the_model_orders_the_rest(self):
        self.answer({'order': ['depot', 'trade_goods', 'farm', 'office', 'storage'],
                     'stock': {'survival': 1.5, 'living': 1.0, 'storage': 0.5, 'trade': 2.0}, 'reason': 'Trade for stone.'})
        with patch('fortress_priorities.idle', return_value=False):
            message = step(self.c, self.s)
        memory = self.c.a['skills']['priorities']
        self.assertEqual(memory['ladder'][:3], ['water', 'stone', 'beds'])
        self.assertEqual(memory['goal'], 'water')
        self.assertIn('depot', message)
        scale = self.c.a['skills']['stocks']['scale']
        self.assertEqual(scale['mechanism'], 1.5 * 1.5)  # Survival is the goal's category.
        self.assertEqual(scale['crafts'], 2.0)
        self.assertEqual(scale['bin'], 0.5)

    def test_a_bad_answer_keeps_the_default_and_asks_only_once_a_season(self):
        self.answer({'order': ['depot'], 'stock': {}, 'reason': 'x'})
        with patch('fortress_priorities.idle', return_value=False):
            self.assertIn('no usable plan', step(self.c, self.s))
            step(self.c, {**self.s, 'tick': 500})
        self.assertEqual(self.model.chat.call_count, 1)
        self.assertEqual(self.c.a['skills']['priorities']['plan']['order'], MOVABLE)

    def test_done_steps_move_the_goal_on(self):
        self.c.a['skills'] = {'well': {'status': 'working'}, 'supply': {'last': {'hard_boulders': 3}},
                              'core': {'status': 'ready', 'dorm': {'placed': 8, 'slots': 8}}}
        self.answer({'order': MOVABLE, 'stock': {'survival': 1.0, 'living': 1.0, 'storage': 1.0, 'trade': 1.0},
                     'reason': 'ok'})
        with patch('fortress_priorities.idle', return_value=False):
            step(self.c, self.s)
        self.assertEqual(self.c.a['skills']['priorities']['goal'], 'farm')  # Office is done; farm is next.


if __name__ == '__main__':
    unittest.main()
