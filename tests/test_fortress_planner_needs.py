import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_planner as planner


class MetNeedsTests(unittest.TestCase):
    def snap(self, food=1440, drink=1680):
        return {'citizens': 101, 'supplies': {'FOOD': 151, 'PLANT': food - 151, 'DRINK': drink}}

    def test_food_in_every_form_is_counted(self):
        facts = planner.food_facts(self.snap())
        self.assertEqual(facts['food_total'], 1440)
        self.assertEqual(facts['food_per_dwarf'], 14.3)

    def test_farming_is_not_offered_when_the_farm_is_built_and_stores_are_full(self):
        c = SimpleNamespace()
        with mock.patch('fortress_priorities.checks', return_value={'farm': True}):
            self.assertIn('farming', planner.met_needs(c, self.snap(), ['farming', 'automation']))
            self.assertEqual(planner.met_needs(c, self.snap(food=300), ['farming']), {})  # Three a dwarf: farm.
        with mock.patch('fortress_priorities.checks', return_value={'farm': False}):
            self.assertEqual(planner.met_needs(c, self.snap(), ['farming']), {})  # No farm yet.

    def test_the_model_is_not_given_a_met_need_to_choose(self):
        sent = {}

        def chat(**kwargs):
            sent.update(kwargs)
            return SimpleNamespace(message=SimpleNamespace(content=json.dumps({'focus': 'automation', 'reason': 'x'})))
        c = SimpleNamespace(steward=SimpleNamespace(model='m', client=lambda: SimpleNamespace(chat=chat)))
        with mock.patch('fortress_priorities.checks', return_value={'farm': True}), \
                mock.patch('fortress_planner.summary', return_value={}):
            planner.choose_focus(c, self.snap(), ['farming', 'automation'])
        self.assertEqual(sent['format']['properties']['focus']['enum'], ['automation', 'wait'])


if __name__ == '__main__':
    unittest.main()
