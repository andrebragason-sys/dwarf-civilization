import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import copy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

from fortress_workdetails import TEMPLATES,apply,replacement_plan


class ReplacementTests(unittest.TestCase):
    def setUp(self):
        self.record={'template':'food','unit_ids':[1,2],'status':'verified'}
        self.state={'signature':'observed','citizen_ids':[1,3,4],
            'details':[{'name':TEMPLATES['food'][0],'labors':list(TEMPLATES['food'][1]),
                        'assigned':[1,2],'locked':False,'selected_only':True}]}
        self.c=SimpleNamespace(a={'workdetails':{'food':self.record}},dry_run=False,loop=Mock(),steward=Mock())
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=patch('fortress_workdetails.ROOT',Path(self.tmp.name));p.start();self.addCleanup(p.stop)

    def test_missing_citizen_retains_survivor_and_team_size(self):
        self.assertEqual(replacement_plan(self.record,self.state),{'retained':[1],'missing':[2],'size':2})

    def test_native_removal_of_missing_member_does_not_lose_ownership(self):
        self.state['details'][0]['assigned']=[1]
        self.assertIsNotNone(replacement_plan(self.record,self.state))

    def test_living_but_temporarily_ineligible_worker_is_not_replaced(self):
        self.state['citizen_ids']=[1,2,3]
        self.state['candidates']=[{'id':3}]
        self.assertIsNone(replacement_plan(self.record,self.state))

    def test_missing_census_cannot_authorize_replacement(self):
        del self.state['citizen_ids']
        self.assertIsNone(replacement_plan(self.record,self.state))

    def test_manual_membership_or_definition_changes_are_preserved(self):
        for changes in ({'assigned':[2]}, {'assigned':[1,3]}, {'labors':['MINE']},
                        {'selected_only':False},{'locked':True}):
            with self.subTest(changes=changes):
                altered=copy.deepcopy(self.state)
                altered['details'][0].update(changes)
                self.assertIsNone(replacement_plan(self.record,altered))

    def test_model_cannot_drop_surviving_worker_or_expand_team(self):
        for ids in ([3,4],[1],[1,3,4]):
            with self.subTest(ids=ids),patch('fortress_workdetails.run') as native:
                with self.assertRaises(ValueError):apply(self.c,{'save':'s','site':1},self.state,'food',ids)
                native.assert_not_called()

    def test_blocked_update_preserves_verified_record_for_next_inspection(self):
        with patch('fortress_workdetails.run',return_value={'status':'blocked','reason':'changed'}):
            result=apply(self.c,{'save':'s','site':1},self.state,'food',[1,3])
        self.assertIn('ownership retained',result)
        self.assertEqual(self.c.a['workdetails']['food']['unit_ids'],[1,2])
        self.assertEqual(self.c.a['workdetails']['food']['status'],'verified')

    def test_timeout_retains_new_intent_and_previous_ownership_evidence(self):
        with patch('fortress_workdetails.run',side_effect=TimeoutError()):
            with self.assertRaises(TimeoutError):apply(self.c,{'save':'s','site':1},self.state,'food',[1,3])
        saved=self.c.a['workdetails']['food']
        self.assertEqual(saved['status'],'uncertain')
        self.assertEqual(saved['unit_ids'],[1,3])
        self.assertEqual(saved['previous_verified']['unit_ids'],[1,2])


if __name__=='__main__':unittest.main()
