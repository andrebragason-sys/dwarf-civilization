import json
import unittest
from unittest.mock import Mock,patch
from fortress_ui import code,run,choose_candidate,inspect_candidates,close_inspection


class NativeMenuTests(unittest.TestCase):
    def setUp(self):self.s={'save':'fort','site':1}

    def test_arbitrary_keys_clicks_and_unobserved_navigation_rejected(self):
        for action in ('click','CUSTOM_Q','assign_manager','lua'):
            with self.assertRaises(ValueError):code(self.s,'navigate',action,'frame')
        with self.assertRaises(ValueError):code(self.s,'navigate','open_administrators')

    def test_dry_run_navigation_never_calls_game(self):
        steward=Mock()
        self.assertEqual(run(steward,self.s,'navigate','open_administrators','frame',True)['status'],'dry_run')
        steward._run.assert_not_called()

    def test_pause_frame_and_fort_guards_precede_input(self):
        source=code(self.s,'navigate','open_administrators','frame')
        input_pos=source.index('simulateInput')
        for guard in ('Fortress changed','not before.paused','p.expected_signature~=before.signature','Unexpected game window'):
            self.assertLess(source.index(guard),input_pos)
        self.assertNotIn('pause_state=false',source)

    def test_readonly_observation_and_malformed_receipts(self):
        steward=Mock()
        expected={'signature':'observed','lines':[{'y':2,'text':'Manager'}]}
        steward._run.return_value='GAME_UI_RESULT:'+json.dumps(expected)
        self.assertEqual(run(steward,self.s),expected)
        for output in ('missing','GAME_UI_RESULT:[]','GAME_UI_RESULT:{}'):
            steward._run.return_value=output
            with self.assertRaises((RuntimeError,ValueError)):run(steward,self.s)

    def test_appointment_requires_explicit_execution_gate(self):
        steward=Mock()
        with self.assertRaisesRegex(ValueError,'disabled'):
            run(steward,self.s,'appoint',signature='frame',role='MANAGER',unit_id=42)
        steward._run.assert_not_called()
        self.assertEqual(run(steward,self.s,'appoint',signature='frame',role='MANAGER',unit_id=42,dry_run=True)['status'],'dry_run')
        steward._run.assert_not_called()

    def test_appointment_rejects_unsupported_roles_and_invalid_unit_ids(self):
        for role,unit in [('MONARCH',42),('MANAGER',True),('MANAGER',-1),('MANAGER','42')]:
            with self.assertRaises(ValueError):code(self.s,'appoint',signature='frame',role=role,unit_id=unit)

    def test_native_appointment_checks_role_vacancy_and_living_candidate(self):
        source=code(self.s,'appoint',signature='frame',role='MANAGER',unit_id=42,allow_appointments=True)
        for guard in ('before.administrator.role~=p.role','#before.appointments[p.role]>0','not citizen or not target','p.allow_appointments~=true'):
            self.assertLess(source.index(guard),source.index('simulateInput'))
        self.assertIn('appointments=holders',source)

    def test_model_selection_must_match_visible_native_candidate_id(self):
        steward=Mock();ui={'administrator':{'role':'MANAGER','candidates':[{'unit_id':42,'name':'Dwarf','relevance':0}]}}
        for unit in (43,True,'42'):
            steward.client().chat.return_value.message.content=json.dumps({'unit_id':unit,'reason':'Candidate'})
            with self.assertRaises(ValueError):choose_candidate(steward,ui)
        steward.client().chat.return_value.message.content=json.dumps({'unit_id':42,'reason':'Visible candidate'})
        self.assertEqual(choose_candidate(steward,ui)['unit_id'],42)

    def test_help_confirmation_requires_exact_button_not_escape(self):
        source=code(self.s,'navigate','dismiss_help','frame')
        self.assertIn("'^%s*Okay%s*$'",source)
        self.assertIn('Ambiguous help button',source)
        self.assertIn("p.action~='dismiss_help' and #before.focus~=1",source)

    def test_candidate_skill_evidence_excludes_coordinates_and_opaque_values(self):
        steward=Mock();ui={'administrator':{'role':'MANAGER','candidates':[
            {'unit_id':1,'name':'A','native_value':0,'skill_evidence':'No relevant skills','x':100,'y':100},
            {'unit_id':2,'name':'B','native_value':5,'skill_evidence':'Novice organizer','x':10,'y':10}]}}
        steward.client().chat.return_value.message.content=json.dumps({'unit_id':2,'reason':'Game relevance'})
        choose_candidate(steward,ui)
        request=json.loads(steward.client().chat.call_args.kwargs['messages'][1]['content'])
        self.assertEqual(request['candidates'],[{'unit_id':1,'name':'A','skill_evidence':'No relevant skills'},
            {'unit_id':2,'name':'B','skill_evidence':'Novice organizer'}])

    def test_inspection_handles_help_before_opening_candidates(self):
        default={'paused':True,'focus':['dwarfmode/Default'],'signature':'one'}
        help_ui={**default,'focus':['dwarfmode/Info/ADMINISTRATORS/Default','dwarfmode/Help']}
        admin={**default,'focus':['dwarfmode/Info/ADMINISTRATORS/Default']}
        chooser={**default,'focus':['dwarfmode/Info/ADMINISTRATORS/Candidates'],'administrator':{'role':'MANAGER'}}
        receipt={'status':'input_sent'}
        with patch('fortress_ui.run',side_effect=[default,receipt,help_ui,receipt,admin,receipt,chooser]) as call:
            self.assertEqual(inspect_candidates(Mock(),self.s,'MANAGER'),chooser)
        self.assertEqual([c.args[3] for c in call.call_args_list if len(c.args)>2],
            ['open_administrators','dismiss_help','view_manager_candidates'])

    def test_inspection_refuses_unpaused_or_wrong_role_chooser(self):
        for ui in ({'paused':False},{'paused':True,'focus':['dwarfmode/Info/ADMINISTRATORS/Candidates'],
                    'administrator':{'role':'MILITIA_COMMANDER'}}):
            with patch('fortress_ui.run',return_value=ui) as call:
                with self.assertRaises(RuntimeError):inspect_candidates(Mock(),self.s,'MANAGER')
            self.assertEqual(call.call_count,1)

    def test_repeated_stale_frames_have_a_bounded_retry_limit(self):
        ui={'paused':True,'focus':['dwarfmode/Default'],'signature':'frame'}
        with patch('fortress_ui.run',side_effect=[ui,{'status':'blocked'}]*6) as call:
            with self.assertRaisesRegex(RuntimeError,'six'):inspect_candidates(Mock(),self.s,'MANAGER')
        self.assertEqual(call.call_count,12)

    def test_cleanup_never_sends_escape_to_an_unrelated_menu(self):
        with patch('fortress_ui.run',return_value={'paused':True,'focus':['dwarfmode/Trade']}) as call:
            with self.assertRaises(RuntimeError):close_inspection(Mock(),self.s)
        self.assertEqual(call.call_count,1)
