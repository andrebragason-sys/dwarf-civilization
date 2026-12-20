import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from fortress_survival import code,reconcile,step,recovery_assessment


class SurvivalTests(unittest.TestCase):
    def test_queued_brewing_does_not_authorize_unpause(self):
        result=recovery_assessment({'drink':0,'minimum_drink_reserve':12,
            'pending':{'BREW_DRINK_FROM_PLANT':True},'choices':[]})
        self.assertEqual(result['status'],'awaiting_simulation')
        self.assertFalse(result['may_advance_time'])

    def test_total_stock_and_water_candidates_do_not_clear_emergency(self):
        result=recovery_assessment({'drink':0,'total_drink':100,'minimum_drink_reserve':12,
            'water':{'shore_candidates':[{'depth':7}]},'choices':[]})
        self.assertTrue(result['emergency'])
        self.assertEqual(result['status'],'blocked')

    def test_missing_reserve_observation_is_unknown(self):
        self.assertEqual(recovery_assessment({'drink':100})['status'],'unknown')

    def test_held_recovery_action_not_reported_available(self):
        result=recovery_assessment({'drink':0,'minimum_drink_reserve':12,
            'choices':[{'id':'make_buckets'}]}, {'make_buckets'})
        self.assertEqual(result['status'],'needs_reconciliation')
        self.assertEqual(result['available_actions'],[])

    def test_preparation_does_not_count_as_recovery(self):
        result=recovery_assessment({'drink':0,'minimum_drink_reserve':12,
            'choices':[{'id':'make_buckets'}]})
        self.assertEqual(result['status'],'preparation_available')
        self.assertTrue(result['emergency'])
        self.assertFalse(result['may_advance_time'])

    def test_unchanged_diagnosis_not_logged_repeatedly(self):
        board={'drink':0,'minimum_drink_reserve':12,'choices':[]}
        with patch('fortress_survival.run',return_value=board):
            self.assertIn('cannot progress while paused',step(self.c,self.s))
            step(self.c,self.s)
        events=[c for c in self.c.loop.event.call_args_list if c.args[0]=='survival_recovery_assessment']
        self.assertEqual(len(events),1)
        self.c.take_model_turn.assert_not_called()

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=patch('fortress_survival.ROOT',Path(self.tmp.name));p.start();self.addCleanup(p.stop)
        self.s={'save':'x','site':1,'year':250,'tick':1,'versions':{'df':'test'}}
        self.c=SimpleNamespace(a={},dry_run=False,loop=Mock(),steward=Mock(),remember=Mock(),recall=Mock(return_value=[]),take_model_turn=Mock(return_value=True))
        self.c.steward.client().chat.return_value.message.content=json.dumps({'action':'gather_plants','reason':'Ingredients needed'})
        self.board={'drink':9,'choices':[{'id':'gather_plants','reason':'Need ingredients'}],
                    'gather_candidates':[{'x':10,'y':20,'z':3}]}

    def test_invalid_operation_rejected(self):
        with self.assertRaises(ValueError):code(self.s,'execute','create_magma')

    def test_bucket_action_is_fixed_and_includes_readonly_water_checks(self):
        source=code(self.s,'execute','make_buckets')
        self.assertIn("job='MakeBucket',amount_total=2",source)
        self.assertIn('safe_water_verified=false',source)
        self.assertIn('No living manager assigned',source)

    def test_bucket_reconciliation_does_not_accept_barrel_order(self):
        record={'action':'make_buckets','status':'uncertain','before_order_ids':[4]}
        reconcile(record,{'orders':[{'id':5,'job':'MakeBarrel'}]})
        self.assertEqual(record['status'],'uncertain')
        reconcile(record,{'orders':[{'id':6,'job':'MakeBucket'}]})
        self.assertEqual(record['status'],'queued')
        self.assertEqual(record['receipt']['order_ids'],[6])

    def test_dry_run_cannot_execute(self):
        self.c.dry_run=True
        with patch('fortress_survival.run',return_value=self.board) as run:
            self.assertIn('DRY RUN',step(self.c,self.s))
        self.assertEqual([c.args[2] for c in run.call_args_list],['inspect'])

    def test_unknown_model_action_rejected(self):
        self.c.steward.client().chat.return_value.message.content=json.dumps({'action':'brew_plants','reason':'not eligible'})
        with patch('fortress_survival.run',return_value=self.board) as run:
            with self.assertRaises(ValueError):step(self.c,self.s)
        self.assertEqual([c.args[2] for c in run.call_args_list],['inspect'])

    def test_available_brewing_takes_priority_over_more_gathering(self):
        self.c.dry_run=True
        self.c.steward.client().chat.return_value.message.content=json.dumps({'action':'brew_plants','reason':'Restore drinks'})
        board={'drink':2,'choices':[{'id':'gather_plants'},{'id':'brew_plants'}]}
        with patch('fortress_survival.run',return_value=board):step(self.c,self.s)
        request=json.loads(self.c.steward.client().chat.call_args.kwargs['messages'][1]['content'])
        self.assertEqual(request['choices'],[{'id':'brew_plants'}])

    def test_timeout_does_not_duplicate_submission(self):
        with patch('fortress_survival.run',side_effect=[self.board,TimeoutError()]):
            with self.assertRaises(TimeoutError):step(self.c,self.s)
        with patch('fortress_survival.run',return_value=self.board) as run:
            self.assertIn('reconciliation',step(self.c,self.s))
        self.assertEqual([c.args[2] for c in run.call_args_list],['inspect'])

    def test_observed_stock_increase_records_qualified_experience(self):
        self.c.a={'survival':{'actions':[],'observation':{'drink':9}}}
        with patch('fortress_survival.run',return_value={'drink':40,'choices':[]}):step(self.c,self.s)
        self.c.remember.assert_called_once()
        self.assertIn('not proven',self.c.remember.call_args.args[5]['causation'])

    def test_held_action_does_not_block_independent_action(self):
        self.c.a={'survival':{'actions':[{'action':'gather_plants','status':'uncertain'}]}}
        board={'drink':9,'seedwatch_enabled':False,'stills':[],'orders':[],
               'choices':[{'id':'gather_plants','reason':'held'},
                          {'id':'protect_seeds','reason':'independent'}]}
        self.c.steward.client().chat.return_value.message.content=json.dumps(
            {'action':'protect_seeds','reason':'Independent protection'})
        with patch('fortress_survival.run',side_effect=[board,{'status':'verified'}]) as run:
            result=step(self.c,self.s)
        self.assertIn('protect_seeds',result)
        self.assertEqual([call.args[2:] for call in run.call_args_list],
                         [('inspect',),('execute','protect_seeds')])
        self.assertEqual(self.c.steward.client().chat.call_args.kwargs['format']['properties']['action']['enum'],
                         ['protect_seeds'])

    def test_seedwatch_reconciliation_marks_verified(self):
        record={'action':'protect_seeds','status':'uncertain'}
        reconcile(record,{'seedwatch_enabled':True})
        self.assertEqual(record['status'],'verified')
        self.assertIn('enabled',record['evidence'])

    def test_still_reconciliation_keeps_incomplete_build_queued(self):
        record={'action':'build_still','status':'uncertain','before_still_ids':[1]}
        reconcile(record,{'stills':[{'id':2,'complete':False}]})
        self.assertEqual(record['status'],'queued')
        self.assertEqual(record['receipt'],{'building_id':2})
        self.assertIn('not proven',record['evidence'])

    def test_order_reconciliation_requires_one_candidate(self):
        record={'action':'brew_plants','status':'uncertain','before_order_ids':[10]}
        reconcile(record,{'orders':[{'id':11,'job':'CustomReaction',
                                     'reaction':'BREW_DRINK_FROM_PLANT'}]})
        self.assertEqual(record['status'],'queued')
        self.assertEqual(record['receipt'],{'order_ids':[11]})
        for orders in ([],[
            {'id':11,'job':'CustomReaction','reaction':'BREW_DRINK_FROM_PLANT'},
            {'id':12,'job':'CustomReaction','reaction':'BREW_DRINK_FROM_PLANT'},
        ]):
            uncertain={'action':'brew_plants','status':'uncertain','before_order_ids':[10]}
            reconcile(uncertain,{'orders':orders})
            self.assertEqual(uncertain['status'],'uncertain')

    def test_live_gather_job_observation_reconciles_as_queued_without_harvest_claim(self):
        record={'action':'gather_plants','status':'uncertain',
                'targets':[{'x':10,'y':20,'z':3}]}
        state={'gather_observations':[{'x':10,'y':20,'z':3,'state':'queued','job_id':41}]}
        reconcile(record,state)
        self.assertEqual(record['status'],'queued')
        self.assertIn('live GatherPlants job',record['evidence'])
        self.assertIn('harvest and output remain unverified',record['evidence'])

    def test_queued_job_can_reconcile_with_other_completed_targets(self):
        record={'action':'gather_plants','status':'intent','targets':[
            {'x':10,'y':20,'z':3},{'x':11,'y':20,'z':3}]}
        state={'gather_observations':[
            {'x':10,'y':20,'z':3,'state':'queued','job_id':41},
            {'x':11,'y':20,'z':3,'state':'absent'}]}
        reconcile(record,state)
        self.assertEqual(record['status'],'queued')

    def test_unmatched_undesignated_target_remains_uncertain(self):
        record={'action':'gather_plants','status':'uncertain',
                'targets':[{'x':10,'y':20,'z':3}]}
        reconcile(record,{'gather_observations':[
            {'x':10,'y':20,'z':3,'state':'undesignated'}]})
        self.assertEqual(record['status'],'uncertain')

    def test_disappeared_order_is_not_reported_complete(self):
        record={'action':'make_barrels','status':'queued','receipt':{'order_ids':[17]}}
        reconcile(record,{'orders':[]})
        self.assertEqual(record['status'],'queued')
        self.assertNotIn('complete',json.dumps(record).lower())

    def test_receipt_order_id_must_still_match_intended_job(self):
        cases=(
            ({'action':'make_barrels','status':'uncertain','receipt':{'order_ids':[17]}},
             {'id':17,'job':'MakeBucket'}),
            ({'action':'brew_plants','status':'uncertain','receipt':{'order_ids':[17]}},
             {'id':17,'job':'CustomReaction','reaction':'BREW_DRINK_FROM_PLANT_GROWTH'}),
        )
        for record,order in cases:
            with self.subTest(action=record['action']):
                reconcile(record,{'orders':[order]})
                self.assertEqual(record['status'],'uncertain')

    def test_matching_receipt_order_can_reconcile(self):
        record={'action':'brew_plants','status':'uncertain','receipt':{'order_ids':[17]}}
        reconcile(record,{'orders':[{'id':17,'job':'CustomReaction',
                                    'reaction':'BREW_DRINK_FROM_PLANT'}]})
        self.assertEqual(record['status'],'queued')
