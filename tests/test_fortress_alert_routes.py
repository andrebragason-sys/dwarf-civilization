import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.215: what the alerts said goes to the rule that can answer it."""
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent


class Loop:
    def __init__(self):
        self.events = []

    def event(self, kind, **data):
        self.events.append(kind)

    def save(self):
        pass


def controller():
    return SimpleNamespace(a={'skills': {'medical': {'checked_at': 5}, 'moods': {'checked_at': 5}}}, loop=Loop(), dry_run=False)


class StockWords(unittest.TestCase):
    def test_reasons_to_stocks(self):
        from fortress_alerts import stock_for
        self.assertEqual(stock_for('No available traction bench'), 'traction_bench')
        self.assertEqual(stock_for('Needs silk cloth'), 'silk_cloth')
        self.assertEqual(stock_for('Needs plant cloth'), 'plant_cloth')
        self.assertEqual(stock_for('Needs bucket'), 'bucket')
        self.assertIsNone(stock_for('Needs 10 undisturbed thread'))
        self.assertIsNone(stock_for('Throwing tantrum'))
        self.assertIsNone(stock_for('Needs tetrahedrite'))


class Routes(unittest.TestCase):
    def test_traction_runs_medical_now(self):
        from fortress_alerts import route
        c = controller()
        route(c, {'cancels': [{'job': 'Place in traction', 'reason': 'No available traction bench', 'n': 4}]}, 1000)
        self.assertNotIn('checked_at', c.a['skills']['medical'])

    def test_stock_demand(self):
        from fortress_alerts import route
        from fortress_stocks import demand_for
        c = controller()
        route(c, {'cancels': [{'job': 'Make silk bag', 'reason': 'Needs silk cloth', 'n': 2}]}, 1000)
        stocks = c.a['skills']['stocks']
        self.assertEqual(demand_for(stocks, 'silk_cloth', 1000), 3)
        self.assertEqual(demand_for(stocks, 'silk_cloth', 1000 + 8 * 7 * 1200), 0)

    def test_breakdown_calls_council(self):
        from fortress_alerts import route
        c = controller()
        route(c, {'breaks': [{'name': 'Erith Febrigoth, Doctor', 'kind': 'depression', 'text': ''}]}, 1000)
        self.assertNotIn('checked_at', c.a['skills']['moods'])
        self.assertEqual(c.a['skills']['moodcouncil']['crisis'], ['Erith Febrigoth, Doctor'])
        route(c, {'breaks': [{'name': 'Someone', 'kind': 'tantrum', 'text': ''}]}, 2000)
        self.assertEqual(c.a['skills']['moodcouncil']['crisis'], ['Erith Febrigoth, Doctor'])  # once a week

    def test_wired(self):
        self.assertIn("service('alerts'", (ROOT / 'harness' / 'fortress_autonomy.py').read_text(encoding='utf-8'))
        self.assertIn('traction_bench=', (ROOT / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8'))
        self.assertIn("crisis = memory.pop('crisis', None)", (ROOT / 'harness' / 'fortress_moodcouncil.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
