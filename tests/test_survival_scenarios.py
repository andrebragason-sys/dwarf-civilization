import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""Multi-cycle rehearsals with synthetic observations, no game or Ollama calls.

Runs the real survival service and persists its memory across simulated restarts.
These scenarios test orchestration, not harvesting mechanics or model quality.
"""
import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from fortress_survival import step


class SurvivalScenarios(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        root_patch=patch('fortress_survival.ROOT',self.root)
        root_patch.start();self.addCleanup(root_patch.stop)
        self.path=self.root/'memory.json'
        self.actions=[]
        self.target={'x':10,'y':20,'z':5}
        self.snapshot={'save':'rehearsal','site':1,'year':250,'tick':100,
                       'citizens':7,'versions':{'df':'synthetic'}}
        self.state={'drink':30,'minimum_drink_reserve':14,'manager_count':1,
                    'empty_barrels':3,'brewable_stacks':{'PLANT':0,'PLANT_GROWTH':0},
                    'stills':[{'id':2,'complete':True,'reachable':True}],
                    'orders':[],'pending':{},'choices':[{'id':'gather_plants'}],
                    'gather_candidates':[self.target],'gather_observations':[],
                    'seedwatch_enabled':True}
        self.next_receipt={'status':'designated','targets':[self.target],'count':1}
        self.lose_receipt=False
        self.restart()

    def restart(self):
        memory=json.loads(self.path.read_text()) if self.path.exists() else {}
        self.c=SimpleNamespace(a=memory,dry_run=False,loop=Mock(),steward=Mock(),
            remember=Mock(),recall=Mock(return_value=[]),take_model_turn=Mock(return_value=True))
        self.c.loop.save.side_effect=lambda:self.path.write_text(json.dumps(self.c.a))
        # Deterministic test decision; not a claim about Ollama's reasoning.
        self.c.steward.client().chat.side_effect=lambda **kw:SimpleNamespace(
            message=SimpleNamespace(content=json.dumps({'action':
                kw['format']['properties']['action']['enum'][0],'reason':'Scenario selection'})))
        self.c.steward._run.side_effect=AssertionError('No live game access in rehearsal')

    def adapter(self,steward,snapshot,mode,action='',targets=None):
        if mode=='inspect':return copy.deepcopy(self.state)
        saved=json.loads(self.path.read_text())['survival']['actions'][-1]
        self.assertEqual(saved['status'],'intent')
        self.assertEqual(saved['action'],action)
        if action=='gather_plants':self.assertEqual(saved['targets'],targets)
        self.actions.append(action)
        if self.lose_receipt:raise TimeoutError('Synthetic lost response after submission')
        return copy.deepcopy(self.next_receipt)

    def cycle(self):
        with patch('fortress_survival.run',side_effect=self.adapter):
            return step(self.c,self.snapshot)

    def order(self):
        return {'id':12,'job':'CustomReaction','reaction':'BREW_DRINK_FROM_PLANT',
                'left':3,'validated':True,'active':True,
                'item_condition_count':0,'order_condition_count':0}

    def harvest_observation(self):
        self.snapshot['tick']+=100
        self.state.update(gather_observations=[{**self.target,'state':'absent'}],
            brewable_stacks={'PLANT':3,'PLANT_GROWTH':0},
            choices=[{'id':'gather_plants'},{'id':'brew_plants'}])
        self.next_receipt={'status':'queued','order_ids':[12]}

    def test_gather_restart_brew_replenish_without_claiming_causation(self):
        self.cycle()
        self.restart()
        self.state['gather_observations']=[{**self.target,'state':'designated'}]
        self.cycle()
        self.assertEqual(self.actions,['gather_plants'])
        self.harvest_observation();self.cycle()
        self.assertEqual(self.actions,['gather_plants','brew_plants'])
        self.restart()
        self.state.update(choices=[],orders=[self.order()],pending={'BREW_DRINK_FROM_PLANT':True})
        self.cycle()
        self.state.update(drink=60,orders=[],pending={})
        self.snapshot['tick']+=100
        self.cycle()
        records=self.c.a['survival']['actions']
        self.assertEqual(records[0]['status'],'cleared_unverified')
        self.assertNotEqual(records[1]['status'],'verified')
        self.assertEqual(self.c.a['survival']['recovery']['status'],'reserve_observed')
        evidence=self.c.remember.call_args.args[5]
        self.assertEqual((evidence['before'],evidence['after']),(30,60))
        self.assertIn('not proven',evidence['causation'])
        self.assertEqual(len(self.actions),2)

    def test_lost_gather_and_brew_receipts_survive_two_restarts(self):
        self.lose_receipt=True
        with self.assertRaises(TimeoutError):self.cycle()
        self.restart()
        self.state['gather_observations']=[{**self.target,'state':'designated'}]
        self.cycle()
        self.assertEqual(self.actions,['gather_plants'])
        self.harvest_observation()
        with self.assertRaises(TimeoutError):self.cycle()
        self.restart()
        self.state.update(choices=[],orders=[self.order()])
        self.cycle()
        self.assertEqual(self.c.a['survival']['actions'][-1]['status'],'queued')
        self.assertEqual(self.actions,['gather_plants','brew_plants'])

    def test_missing_ingredients_and_disappeared_order_never_claim_recovery(self):
        self.harvest_observation();self.cycle()
        self.restart()
        self.state.update(drink=0,choices=[],orders=[],pending={},
                          brewable_stacks={'PLANT':0,'PLANT_GROWTH':0})
        for _ in range(3):
            self.snapshot['tick']+=100
            self.cycle()
        recovery=self.c.a['survival']['recovery']
        self.assertTrue(recovery['emergency'])
        self.assertFalse(recovery['may_advance_time'])
        self.assertEqual(recovery['brewing']['recipes'][0]['status'],'blocked')
        self.assertNotEqual(self.c.a['survival']['actions'][-1]['status'],'verified')
        self.assertEqual(self.actions,['brew_plants'])

    def test_stop_file_after_restart_prevents_observation_and_actions(self):
        self.cycle();self.restart()
        (self.root/'autonomy-runtime').mkdir()
        (self.root/'autonomy-runtime'/'stop').touch()
        with patch('fortress_survival.run',side_effect=AssertionError('Stopped')):
            self.assertIsNone(step(self.c,self.snapshot))
        self.assertEqual(self.actions,['gather_plants'])


if __name__=='__main__':unittest.main(verbosity=2)
