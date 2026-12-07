import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from fortress_administrators import step,reconcile


class AdministratorRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        p=patch('fortress_administrators.ROOT',self.root);p.start();self.addCleanup(p.stop)
        self.s={'save':'fort','site':1,'year':250,'tick':300,'administrator_roles':{'MANAGER':[],'BOOKKEEPER':[]}}
        steward=Mock();steward.interface_lock=threading.RLock()
        self.c=SimpleNamespace(a={},steward=steward,dry_run=False,loop=Mock(),take_model_turn=Mock(return_value=True))
        self.ui={'paused':True,'focus':['dwarfmode/Default'],'appointments':{'MANAGER':[],'BOOKKEEPER':[]},'signature':'first'}
        self.chooser={**self.ui,'signature':'fresh','administrator':{'role':'MANAGER','candidates':[{'unit_id':42}]}}
        self.choice={'unit_id':42,'reason':'Observed candidate'}

    def test_dry_run_never_navigates_or_appoints(self):
        self.c.dry_run=True
        with patch('fortress_administrators.run') as run:
            self.assertIn('DRY RUN',step(self.c,self.s))
        run.assert_not_called()

    def test_success_requires_independent_role_confirmation(self):
        confirmed={**self.ui,'appointments':{'MANAGER':[42],'BOOKKEEPER':[]}}
        with patch('fortress_administrators.run',side_effect=[self.ui,self.chooser,{'status':'verified'},confirmed]) as run, \
             patch('fortress_administrators.inspect_candidates',return_value=self.chooser), \
             patch('fortress_administrators.choose_candidate',return_value=self.choice), \
             patch('fortress_administrators.close_inspection') as close:
            self.assertIn('verified',step(self.c,self.s))
        self.assertEqual(run.call_args_list[2].kwargs['signature'],'fresh')
        self.assertTrue(run.call_args_list[2].kwargs['allow_appointments'])
        self.assertIn('separate observation',self.c.a['administrators']['MANAGER']['evidence'])
        close.assert_called_once()

    def test_timeout_is_not_replayed_and_later_holder_reconciles(self):
        with patch('fortress_administrators.run',side_effect=[self.ui,self.chooser,TimeoutError()]), \
             patch('fortress_administrators.inspect_candidates',return_value=self.chooser), \
             patch('fortress_administrators.choose_candidate',return_value=self.choice), \
             patch('fortress_administrators.close_inspection'):
            with self.assertRaises(TimeoutError):step(self.c,self.s)
        self.assertEqual(self.c.a['administrators']['MANAGER']['status'],'uncertain')
        self.s['administrator_roles']['BOOKKEEPER']=[9]
        with patch('fortress_administrators.run') as run:
            self.assertIn('unresolved',step(self.c,self.s))
        run.assert_not_called()
        self.s['administrator_roles']['MANAGER']=[42]
        step(self.c,self.s)
        self.assertEqual(self.c.a['administrators']['MANAGER']['status'],'verified')

    def test_different_holder_is_preserved(self):
        records={'MANAGER':{'status':'intent','unit_id':42}}
        reconcile(records,{'MANAGER':[99]})
        self.assertEqual(records['MANAGER']['status'],'superseded')

    def test_delayed_assignment_is_confirmed_after_menu_cleanup(self):
        final={**self.ui,'appointments':{'MANAGER':[42],'BOOKKEEPER':[]}}
        with patch('fortress_administrators.run',side_effect=[self.ui,self.chooser,{'status':'uncertain'},self.ui]), \
             patch('fortress_administrators.inspect_candidates',return_value=self.chooser), \
             patch('fortress_administrators.choose_candidate',return_value=self.choice), \
             patch('fortress_administrators.close_inspection',return_value=final):
            self.assertIn('verified',step(self.c,self.s))
        self.assertEqual(self.c.a['administrators']['MANAGER']['status'],'verified')

    def test_model_delay_cannot_submit_into_a_different_chooser(self):
        changed={**self.chooser,'administrator':{'role':'BOOKKEEPER','candidates':[{'unit_id':42}]}}
        with patch('fortress_administrators.run',side_effect=[self.ui,changed]) as run, \
             patch('fortress_administrators.inspect_candidates',return_value=self.chooser), \
             patch('fortress_administrators.choose_candidate',return_value=self.choice), \
             patch('fortress_administrators.close_inspection'):
            self.assertIn('no appointment',step(self.c,self.s))
        self.assertEqual(run.call_count,2)
        self.assertNotIn('MANAGER',self.c.a['administrators'])

    def test_stop_during_inference_cancels_appointment(self):
        def stop(*args):
            (self.root/'autonomy-runtime').mkdir()
            (self.root/'autonomy-runtime'/'stop').touch()
            return self.choice
        with patch('fortress_administrators.run',return_value=self.ui) as run, \
             patch('fortress_administrators.inspect_candidates',return_value=self.chooser), \
             patch('fortress_administrators.choose_candidate',side_effect=stop), \
             patch('fortress_administrators.close_inspection'):
            self.assertIn('Stopped',step(self.c,self.s))
        self.assertEqual(run.call_count,1)

    def test_unrelated_window_is_not_taken_over(self):
        with patch('fortress_administrators.run',return_value={**self.ui,'focus':['dwarfmode/Trade']}), \
             patch('fortress_administrators.inspect_candidates') as inspect:
            self.assertIn('another game window',step(self.c,self.s))
        inspect.assert_not_called()
