import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

from fortress_workdetails import step


class WorkDetailServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        p=patch('fortress_workdetails.ROOT',self.root);p.start();self.addCleanup(p.stop)
        self.s={'save':'s','site':1,'versions':{'df':'test'},'citizens':6,'supplies':{'DRINK':0}}
        self.c=SimpleNamespace(a={},dry_run=True,steward=Mock(),loop=Mock(),take_model_turn=Mock(return_value=True))
        self.c.steward.interface_lock=threading.RLock()
        self.c.steward.client().chat.return_value.message.content=json.dumps({'unit_ids':[4],'reason':'Observed candidate'})
        self.state={'details':[],'candidates':[{'id':4,'profession':'Farmer'}],
                    'mode':1,'paused':False,'signature':'before'}

    def test_dry_run_observes_and_asks_model_but_never_pauses_or_applies(self):
        with patch('fortress_workdetails.run',return_value=self.state) as native:
            self.assertIn('DRY RUN',step(self.c,self.s))
        native.assert_called_once_with(self.c.steward,self.s)
        self.c.steward._run.assert_not_called()
        self.c.steward.client().chat.assert_called_once()

    def test_model_cannot_assign_unobserved_unit(self):
        self.c.steward.client().chat.return_value.message.content=json.dumps({'unit_ids':[99],'reason':'Invented'})
        with patch('fortress_workdetails.run',return_value=self.state):
            with self.assertRaises(ValueError):step(self.c,self.s)
        self.assertNotIn('workdetails',self.c.a)

    def test_existing_manual_detail_does_not_spend_model_turn(self):
        self.state['details']=[{'name':'DC: Food supply'}]
        with patch('fortress_workdetails.run',return_value=self.state):
            self.assertIn('no ownership claim',step(self.c,self.s))
        self.c.take_model_turn.assert_not_called()

    def test_signature_from_before_inference_is_not_replaced(self):
        self.c.dry_run=False;self.state['paused']=True
        with patch('fortress_workdetails.run',side_effect=[self.state,{'status':'blocked'}]) as native:
            self.assertIn('blocked',step(self.c,self.s))
        self.assertEqual(native.call_args.kwargs['signature'],'before')
        self.assertEqual(self.c.a['workdetails']['food']['status'],'blocked')


if __name__=='__main__':unittest.main()
