import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from fortress_excavation import code, step, validate_choice


class ExcavationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = patch('fortress_excavation.ROOT', Path(self.tmp.name))
        p.start(); self.addCleanup(p.stop)
        self.s = {'save': 'region1', 'site': 1, 'year': 250, 'tick': 1, 'labor_automation': {}}
        self.plan = {'id': '1', 'x': 10, 'y': 20, 'z': 5}
        self.c = SimpleNamespace(a={}, dry_run=False, loop=Mock(), steward=Mock())
        self.choice = {'action': 'excavate_starter', 'plan_id': '1', 'reason': 'Start shelter'}

    def test_unsurveyed_or_arbitrary_action_rejected(self):
        for choice in [dict(self.choice, plan_id='99'), dict(self.choice, action='lua'),
                       dict(self.choice, x=42)]:
            with self.assertRaises(ValueError): validate_choice(choice, [self.plan])
        with self.assertRaises(ValueError): code(self.s, 'designate', dict(self.plan, x=True))

    def test_dry_run_asks_ollama_but_never_designates(self):
        self.c.dry_run=True
        with patch('fortress_excavation.run', return_value={'plans': [self.plan]}) as run, \
             patch('fortress_excavation.choose', return_value=(self.choice,self.plan)) as choose:
            self.assertIn('DRY RUN', step(self.c,self.s))
            self.assertEqual([c.args[2] for c in run.call_args_list], ['survey'])
            choose.assert_called_once()
            self.assertNotIn('plan',self.c.a['excavation'])

    def test_intent_survives_timeout_and_keeps_original_plan(self):
        with patch('fortress_excavation.run', side_effect=[{'plans':[self.plan]},
                {'status':'in_progress','complete':0,'total':55,'stairs':0},TimeoutError()]), \
             patch('fortress_excavation.choose', return_value=(self.choice,self.plan)):
            with self.assertRaises(TimeoutError): step(self.c,self.s)
        self.assertEqual(self.c.a['excavation']['plan'],self.plan)
        with patch('fortress_excavation.run', return_value={'status':'blocked','reason':'Aquifer'}) as run, \
             patch('fortress_excavation.choose') as choose:
            self.assertIn('Aquifer',step(self.c,self.s))
            choose.assert_not_called()
            self.assertEqual([c.args[2] for c in run.call_args_list],['inspect'])

    def test_completed_dig_is_observed_not_assumed_from_receipt(self):
        self.c.a['excavation']={'plan':self.plan}
        with patch('fortress_excavation.run',return_value={'status':'complete','complete':55,'total':55}) as run:
            self.assertIn('Verified',step(self.c,self.s))
            self.assertTrue(self.c.a['excavation']['complete'])
            self.assertEqual([c.args[2] for c in run.call_args_list],['inspect'])

    def test_no_safe_site_never_calls_model_or_mutator(self):
        with patch('fortress_excavation.run',return_value={'plans':[], 'reason':'Aquifer'}) as run, \
             patch('fortress_excavation.choose') as choose:
            self.assertIn('Aquifer',step(self.c,self.s))
            choose.assert_not_called()
            self.assertEqual([c.args[2] for c in run.call_args_list],['survey'])

    def test_stalled_excavation_withholds_more_designations(self):
        self.c.a['excavation']={'plan':self.plan, 'last_completed':3,
            'last_progress_tick':250*403200+1}
        self.s['tick']=3602
        with patch('fortress_excavation.run',return_value={'status':'in_progress','complete':3,'total':55,'stairs':3}) as run:
            self.assertIn('stalled', step(self.c,self.s))
            self.assertEqual([c.args[2] for c in run.call_args_list],['inspect'])
            self.assertEqual(self.c.a['excavation']['status'],'stalled')
