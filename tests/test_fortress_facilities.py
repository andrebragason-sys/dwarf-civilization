import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from fortress_facilities import batch_code,code,choose,inspect_many,step
from facility_layouts import starter_layout


class FacilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=patch('fortress_facilities.ROOT',Path(self.tmp.name));p.start();self.addCleanup(p.stop)
        self.s={'save':'region1','site':1}
        self.plan={'x':20,'y':20,'z':10}
        self.task=starter_layout(self.plan)[0]
        self.c=SimpleNamespace(a={'excavation':{'complete':True,'plan':self.plan}},
            dry_run=False,loop=Mock(),steward=Mock(),take_model_turn=Mock(return_value=True))

    def test_invalid_kind_bounds_and_furniture_dimensions(self):
        for change in ({'kind':'lava'},{'x':True},{'width':2},{'height':-1}):
            with self.assertRaises(ValueError):code(self.s,'execute',{**self.task,**change})

    def test_model_cannot_choose_an_unlisted_task(self):
        steward=Mock();steward.client().chat.return_value.message.content=json.dumps({'task_id':'other','reason':'x'})
        with self.assertRaises(ValueError):choose(steward,[self.task])

    def test_model_completion_claim_is_not_reported_as_fact(self):
        steward=Mock()
        steward.client().chat.return_value.message.content=json.dumps({'task_id':self.task['id'],'reason':'Bed is built and ready for use.'})
        decision=choose(steward,[self.task])
        self.assertEqual(decision['task_id'],self.task['id'])
        self.assertIn('not yet verified',decision['reason'])
        self.assertNotIn('Bed is built',decision['reason'])

    def test_dry_run_inspects_but_never_places(self):
        self.c.dry_run=True
        with patch('fortress_facilities.inspect_many',return_value={t['id']:{'status':'ready'} for t in starter_layout(self.plan)}) as inspect, \
             patch('fortress_facilities.run') as run, \
             patch('fortress_facilities.choose',return_value={'task_id':self.task['id'],'reason':'beds'}):
            self.assertIn('DRY RUN',step(self.c,self.s))
        inspect.assert_called_once()
        run.assert_not_called()

    def test_timeout_preserves_intent_then_inspection_prevents_duplicate(self):
        with patch('fortress_facilities.inspect_many',return_value={t['id']:{'status':'ready'} for t in starter_layout(self.plan)}), \
             patch('fortress_facilities.run',side_effect=TimeoutError()), \
             patch('fortress_facilities.choose',return_value={'task_id':self.task['id'],'reason':'beds'}):
            with self.assertRaises(TimeoutError):step(self.c,self.s)
        self.assertEqual(self.c.a['facilities'][self.task['id']]['status'],'intent')
        with patch('fortress_facilities.inspect_many',return_value={t['id']:{'status':'pending','building_id':42} for t in starter_layout(self.plan)}) as inspect, \
             patch('fortress_facilities.run') as run:
            self.assertIsNone(step(self.c,self.s))
        inspect.assert_called_once()
        run.assert_not_called()

    def test_completed_facilities_are_rechecked(self):
        self.c.a['facilities']={self.task['id']:{'status':'complete'}}
        results={t['id']:{'status':'blocked','reason':'missing stock'} for t in starter_layout(self.plan)}
        with patch('fortress_facilities.inspect_many',return_value=results) as inspect:
            step(self.c,self.s)
        inspect.assert_called_once()
        self.assertEqual(self.c.a['facilities'][self.task['id']]['status'],'blocked')

    def test_batch_validation_is_bounded_and_reuses_task_checks(self):
        tasks=starter_layout(self.plan)
        source=batch_code(self.s,tasks)
        self.assertIn("inspect_batch",source)
        with self.assertRaises(ValueError):batch_code(self.s,tasks*3)
        with self.assertRaises(ValueError):batch_code(self.s,[tasks[0],tasks[0]])
        with self.assertRaises(ValueError):batch_code(self.s,[{**tasks[0],'x':True}])

    def test_inspect_many_uses_one_call_and_returns_id_mapping(self):
        tasks=starter_layout(self.plan)
        response={'status':'observed','results':[{'id':t['id'],'result':{'status':'ready'}} for t in tasks]}
        steward=Mock();steward._run.return_value='FACILITY_RESULT:'+json.dumps(response)
        result=inspect_many(steward,self.s,tasks)
        steward._run.assert_called_once()
        self.assertEqual(set(result),{t['id'] for t in tasks})
        self.assertEqual(result[self.task['id']],{'status':'ready'})

    def test_inspect_many_rejects_missing_or_duplicate_results(self):
        tasks=starter_layout(self.plan)[:2]
        good={'id':tasks[0]['id'],'result':{'status':'ready'}}
        for entries in ([good],[good,good]):
            steward=Mock();steward._run.return_value='FACILITY_RESULT:'+json.dumps({'status':'observed','results':entries})
            with self.subTest(entries=entries),self.assertRaises(RuntimeError):inspect_many(steward,self.s, tasks)
