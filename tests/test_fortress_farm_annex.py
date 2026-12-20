import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from fortress_farm_annex import code,step


class FarmAnnexTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=patch('fortress_farm_annex.ROOT',Path(self.tmp.name));p.start();self.addCleanup(p.stop)
        self.s={'save':'fort','site':1}
        self.plan={'x':80,'y':90,'z':150}
        self.c=SimpleNamespace(a={'excavation':{'complete':True,'plan':self.plan}},
            dry_run=False,loop=Mock(),steward=Mock(),take_model_turn=Mock(return_value=True))
        self.c.steward.client().chat.return_value.message.content=json.dumps({'task_id':'south:dig_annex','reason':'Checked soil annex'})

    def test_rejects_invalid_commands_and_anchors(self):
        for side,mode,action in [('north','inspect',''),('east','run',''),('east','execute','channel')]:
            with self.assertRaises(ValueError):code(self.s,self.plan,side,mode,action)
        with self.assertRaises(ValueError):code(self.s,{**self.plan,'x':True},'east')

    def test_dry_run_inspects_all_candidates_without_digging(self):
        self.c.dry_run=True
        with patch('fortress_farm_annex.run',return_value={'status':'excavating','choices':['dig_annex']}) as run:
            self.assertIn('DRY RUN',step(self.c,self.s))
        self.assertEqual(run.call_count,3)
        self.assertTrue(all(len(c.args)==4 for c in run.call_args_list))

    def test_unlisted_model_task_cannot_execute(self):
        self.c.steward.client().chat.return_value.message.content=json.dumps({'task_id':'south:build_plot','reason':'skip digging'})
        with patch('fortress_farm_annex.run',return_value={'status':'excavating','choices':['dig_annex']}) as run:
            with self.assertRaises(ValueError):step(self.c,self.s)
        self.assertEqual(run.call_count,3)

    def test_timeout_preserves_side_and_reconciles_designations(self):
        with patch('fortress_farm_annex.run',side_effect=[*([{'status':'excavating','choices':['dig_annex']}]*3),TimeoutError()]):
            with self.assertRaises(TimeoutError):step(self.c,self.s)
        self.assertTrue(self.c.a['farm_annex']['uncertain'])
        with patch('fortress_farm_annex.run',return_value={'status':'excavating','choices':[],'designated':10}) as run:
            self.assertIsNone(step(self.c,self.s))
        self.assertFalse(self.c.a['farm_annex']['uncertain'])
        self.assertEqual(run.call_count,1)
        self.assertEqual(run.call_args.args[3],'south')

    def test_unresolved_submission_is_not_repeated(self):
        self.c.a['farm_annex']={'side':'south','action':'dig_annex','uncertain':True}
        with patch('fortress_farm_annex.run',return_value={'status':'excavating','choices':['dig_annex'],'designated':0,'complete':0}) as run:
            self.assertIsNone(step(self.c,self.s))
        self.assertEqual(run.call_count,1)
        self.c.take_model_turn.assert_not_called()

    def test_no_farm_work_until_starter_excavation_is_verified(self):
        self.c.a['excavation']['complete']=False
        with patch('fortress_farm_annex.run') as run:self.assertIsNone(step(self.c,self.s))
        run.assert_not_called()
