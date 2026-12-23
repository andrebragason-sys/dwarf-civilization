import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from fortress_ai import Steward
from fortress_loop import GoalLoop
from fortress_autonomy import AutonomousController, MAX_PER_YEAR, normalise, submission_code, validate_decision


class AutonomyTests(unittest.TestCase):
    def test_private_room_demand_is_additional_to_dormitory_beds(self):
        from fortress_expansion import seed
        from excavation_layouts import build_block
        from fortress_autonomy import reserved_furniture
        starter={'complete':True,'plan':{'x':100,'y':100,'z':10}}
        graph=seed(starter)
        block=build_block(graph['nodes'][0]['room_bounds'],'east')
        graph['nodes'].append({'id':'starter:east','status':'complete','purpose':'bedroom',
            'block':block,'room_bounds':block['room_bounds']})
        self.controller.a.update(excavation=starter,expansion=graph)
        self.s['installed']['Bed']=8
        self.assertEqual(reserved_furniture(self.controller.a,'bed'),9)
        self.assertEqual(next(e['max_amount'] for e in self.controller.eligible(self.s) if e['item']=='bed'),1)
        self.s['inventory']['BED']=1
        self.assertNotIn('bed',[e['item'] for e in self.controller.eligible(self.s)])
        graph['nodes'][1]['status']='intent'
        self.assertEqual(reserved_furniture(self.controller.a,'bed'),8)

    def test_native_order_rejects_unbounded_reservation_counts(self):
        for reserved in (True,-1,29):
            with self.assertRaises(ValueError):submission_code(self.s,'bed',1,reserved)

    def test_fresh_drink_decline_defers_furniture_without_model_call(self):
        self.controller.a['survival']={
            'observation':{'supply_trend':{'priority_recovery':True}},
            'trend_history':{'fortress':['region1',1],
                'samples':[{'year':250,'tick':1000,'citizens':7}]}}
        self.assertIn('drink decline',self.controller.production_cycle(self.s))
        self.controller.diagnose.assert_not_called()

    def test_stale_drink_decline_does_not_block_new_observation(self):
        self.controller.model_budget=1
        self.controller.a['survival']={
            'observation':{'supply_trend':{'priority_recovery':True}},
            'trend_history':{'fortress':['region1',1],
                'samples':[{'year':250,'tick':999,'citizens':7}]}}
        self.controller.production_cycle(self.s)
        self.controller.diagnose.assert_called_once()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = patch('fortress_autonomy.ROOT', Path(self.tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.s = {'loaded': True, 'fort': True, 'save': 'region1', 'site': 1,
            'year': 250, 'tick': 1000, 'paused': True, 'citizens': 7, 'manager_count': 1,
            'inventory': {'WOOD': 30}, 'installed': {}, 'workshops': {'Carpenters': 1},
            'orders': [], 'professions': {}}
        self.steward = Steward({'df_directory': '.', 'dfhack_executable': 'unused', 'model': 'unused'})
        self.steward._run = Mock(side_effect=lambda *a: 'AUTONOMY_RESULT:{"ids":[9]}'
            if 'AUTONOMY_RESULT:' in a[1] else json.dumps(self.s))
        self.loop = GoalLoop(self.steward, {'goal': 'City', 'milestones': []}, Path(self.tmp.name))
        self.controller = AutonomousController(self.loop)
        self.d = {'diagnosis': 'Beds needed; workshop, manager and logs observed.',
                  'action': 'order', 'item': 'bed', 'amount': 2, 'expected': 'Two additional beds'}
        self.controller.diagnose = Mock(return_value=self.d)

    def test_dry_run_never_submits(self):
        self.controller.dry_run = True
        self.controller.cycle()
        self.assertFalse(any('AUTONOMY_RESULT:' in c.args[1] for c in self.steward._run.call_args_list))
        self.assertIsNone(self.controller.a['active'])

    def test_submits_without_input_and_verifies_stock_later(self):
        with patch('builtins.input', side_effect=AssertionError('No routine prompt allowed')):
            self.controller.cycle()
        self.assertEqual(self.controller.a['active']['order_id'], 9)
        self.s['orders'] = [{'id': 9, 'job': 'ConstructBed', 'total': 2, 'left': 2}]
        self.controller.cycle()
        self.controller.diagnose.assert_called_once()
        self.s['inventory']['BED'] = 2
        self.assertIn('Verified', self.controller.reconcile(self.s))
        self.assertIsNone(self.controller.a['active'])

    def test_prerequisites_reserve_budget_and_inventory_caps(self):
        self.s['manager_count'] = 0
        self.assertEqual(self.controller.eligible(self.s), [])
        self.s['manager_count'] = 1
        self.s['workshops'] = {}
        self.assertEqual(self.controller.eligible(self.s), [])
        self.s['workshops'] = {'Carpenters': 1}
        self.s['inventory']['WOOD'] = 10
        self.assertEqual(self.controller.eligible(self.s), [])
        self.s['inventory']['WOOD'] = 30
        self.controller.a['spent']['250'] = MAX_PER_YEAR
        self.assertEqual(self.controller.eligible(self.s), [])
        self.controller.a['spent']['250'] = 0
        self.s['inventory'].update(BED=7, BOX=7, CABINET=7, TABLE=7, CHAIR=7)
        self.assertEqual(self.controller.eligible(self.s), [])

    def test_invalid_action_and_injection_rejected(self):
        for d in [dict(self.d, action='dig'), dict(self.d, item='bed; die'),
                  dict(self.d, amount=True), dict(self.d, amount=100)]:
            with self.assertRaises(ValueError):
                validate_decision(d, self.controller.eligible(self.s))

    def test_atomic_guard_rejects_invalid_program_parameters(self):
        with self.assertRaises(ValueError):
            submission_code(self.s, 'bed; die', 2)
        with self.assertRaises(ValueError):
            submission_code(self.s, 'bed', 0)

    def test_timeout_persists_and_reconciles_without_resubmitting(self):
        def run(*args):
            if 'AUTONOMY_RESULT:' in args[1]:
                raise TimeoutError('simulated')
            return json.dumps(self.s)
        self.steward._run.side_effect = run
        with self.assertRaises(TimeoutError):
            self.controller.cycle()
        restarted = AutonomousController(GoalLoop(self.steward, self.loop.goal, Path(self.tmp.name)))
        self.assertTrue(restarted.loop.memory['uncertain'])
        self.assertEqual(restarted.eligible(self.s), [])
        self.assertIn('uncertain', restarted.cycle())
        self.s['orders'] = [{'id': 9, 'job': 'ConstructBed', 'total': 2, 'left': 2}]
        restarted.cycle()
        self.assertFalse(restarted.loop.memory['uncertain'])
        writes = [c for c in self.steward._run.call_args_list if 'AUTONOMY_RESULT:' in c.args[1]]
        self.assertEqual(len(writes), 1)

    def test_changed_fortress_blocks_write(self):
        self.controller.observation()
        self.s['site'] = 2
        with self.assertRaises(RuntimeError):
            self.controller.cycle()
        self.assertFalse(any('AUTONOMY_RESULT:' in c.args[1] for c in self.steward._run.call_args_list))

    def test_stalled_order_is_not_repeated(self):
        self.controller.cycle()
        self.s['orders'] = [{'id': 9, 'job': 'ConstructBed', 'total': 2, 'left': 2}]
        self.s['tick'] += 3601
        self.controller.reconcile(self.s)
        self.assertIn('bed', self.controller.a['blocked'])
        self.assertNotIn('bed', [e['item'] for e in self.controller.eligible(self.s)])
        self.assertIn('cabinet', [e['item'] for e in self.controller.eligible(self.s)])

    def test_legacy_uncertainty_blocks_routine_actions(self):
        self.loop.memory['uncertain'] = True
        self.assertEqual(self.controller.eligible(self.s), [])

    def test_empty_lua_tables_are_normalized(self):
        self.assertEqual(normalise({'inventory': [], 'workshops': [], 'orders': {}}),
                         {'inventory': {}, 'workshops': {}, 'orders': []})

    def test_failure_uses_automatic_backoff(self):
        self.controller.failure(RuntimeError('Disconnected'))
        self.assertGreater(self.controller.a['next_retry_at'], 0)
        self.assertIn('Backing off', self.controller.cycle())

    def test_existing_order_prevents_duplicate(self):
        self.s['orders'] = [{'id': 9, 'job': 'ConstructBed', 'total': 0, 'left': 0}]
        self.assertNotIn('bed', [e['item'] for e in self.controller.eligible(self.s)])

    def test_atomic_rejection_releases_budget_without_manual_help(self):
        self.steward._run.side_effect = lambda *a: 'AUTONOMY_RESULT:{"status":"blocked","reason":"Demand changed"}' if 'AUTONOMY_RESULT:' in a[1] else json.dumps(self.s)
        self.assertIn('No order sent', self.controller.cycle())
        self.assertIsNone(self.controller.a['active'])
        self.assertFalse(self.loop.memory['uncertain'])
        self.assertEqual(self.controller.a['spent']['250'], 0)

    def test_later_stock_clears_a_stalled_item_block(self):
        self.controller.a['blocked']['bed'] = {'target': 2, 'order_id': 9}
        self.s['inventory']['BED'] = 2
        self.controller.diagnose.return_value = dict(self.d, action='observe', item='', amount=0)
        self.controller.cycle()
        self.assertNotIn('bed', self.controller.a['blocked'])

    def test_survival_only_controller_dispatches_only_food_drink_prerequisites(self):
        controller = AutonomousController(self.loop, survival_only=True)
        controller.a['survey'] = {'observed': True}
        controller.a['survey_at'] = time.time()
        controller.production_cycle = Mock(return_value='unrelated production')
        snapshot = dict(self.s)
        snapshot['inventory'] = dict(snapshot.get('inventory') or {}, WOOD=0)  # The starter has work.
        snapshot.update(versions={'df': 'test'}, labor_automation=None)

        with patch('fortress_autonomy.observe', return_value=snapshot), \
             patch('fortress_survival.step', return_value=None) as survival, \
             patch('fortress_workdetails.step', return_value=None) as workdetails, \
             patch('fortress_starter.step', return_value=None) as starter, \
             patch('fortress_excavation.step', return_value=None) as excavation, \
             patch('fortress_farm_annex.step', return_value=None) as farming, \
             patch('fortress_facilities.step') as facilities, \
             patch('fortress_expansion.step') as expansion, \
             patch('fortress_bedrooms.step') as bedrooms, \
             patch('fortress_offices.step') as offices:
            controller.cycle()

        for operation in (survival, workdetails, starter, excavation, farming):
            operation.assert_called_once_with(controller, snapshot)
        for operation in (facilities, expansion, bedrooms, offices):
            operation.assert_not_called()
        controller.production_cycle.assert_not_called()
        self.assertEqual(controller.a['runtime']['focus_mode'], 'survival_only')
        self.assertEqual(self.loop.memory['focus_mode'], 'survival_only')
        self.assertEqual(set(controller.a['runtime']['services']),
                         {'caravan', 'reload', 'safesave', 'quarryway', 'display', 'springwell', 'depthway', 'probe', 'writing', 'scribe', 'lore', 'labor', 'alerts', 'chronicle', 'story', 'review', 'diary', 'water', 'well', 'supply', 'harvest', 'quarry', 'trade', 'rooms', 'defence', 'moods', 'herd', 'cleanup', 'liaison', 'stalls', 'refresh', 'westwell', 'wellhouse', 'resilience', 'forage', 'workaround', 'hunt', 'tribunal', 'institutions', 'character', 'greatworks', 'refuse', 'staff', 'refuge', 'gatehouse', 'stonestore', 'worksdig', 'architect', 'killbox', 'runner', 'faith', 'memorial', 'springclean', 'training', 'refusepit', 'discoveries', 'squadrooms', 'officers', 'succession', 'enclose', 'storage', 'chains', 'mourning', 'pictures', 'follow', 'medical', 'delve', 'cloth_orders', 'trapped', 'strangemood', 'pump', 'sealed_shaft', 'chronicle_feed', 'vitals', 'masonry', 'justice', 'brawl', 'housing', 'retire', 'zones', 'books', 'petitions', 'seasoncouncil', 'world', 'world_ui', 'decision_health', 'priorities', 'watchdog', 'acceptance', 'publish', 'nobles', 'core', 'checkup', 'administrators', 'survival', 'workdetails',
                          'starter', 'excavation', 'farming'})

    def test_rules_first_retires_model_survival_and_old_shelter_services(self):
        self.controller.rules_first = True
        self.controller.a.setdefault('skills', {})['core'] = {'plan': {'dig': []}, 'status': 'ready'}
        with patch('fortress_survival.step') as survival, patch('fortress_workdetails.step') as workdetails, \
             patch('fortress_excavation.step') as excavation, patch('fortress_facilities.step') as facilities, \
             patch('fortress_bedrooms.step') as bedrooms, patch('fortress_offices.step') as offices, \
             patch.object(self.controller, 'production_cycle', return_value=None):
            self.controller.cycle()
        for retired in (survival, workdetails, excavation, facilities, bedrooms, offices):
            retired.assert_not_called()
        services = self.controller.a['runtime']['services']
        self.assertEqual({k for k, v in services.items() if v == 'retired'},
                         {'survival', 'workdetails', 'excavation', 'facilities', 'bedrooms', 'offices', 'administrators', 'production',
                          'barracks', 'military', 'command', 'iron_equipment', 'uniforms', 'training'})

    def test_default_controller_keeps_full_focus_mode(self):
        self.assertFalse(self.controller.survival_only)
        self.assertEqual(self.loop.memory['focus_mode'], 'full')

    def test_excavation_does_not_starve_chronicle_or_production(self):
        self.controller.chronicle.data.update(pending=[249], retry_after=0)
        # The chronicle waits for a model turn when it is not written in the background; give it one here.
        # (and a stand-in model client: the test machine need not have the ollama package).
        with patch.object(self.controller, 'take_model_turn', return_value=True), \
             patch.object(self.controller.steward, 'client', return_value=Mock()), \
             patch('fortress_excavation.step', return_value='Excavation progressing'), \
             patch.object(self.controller.chronicle, 'generate_pending', return_value=Path('year-249.txt')) as story, \
             patch.object(self.controller, 'production_cycle', return_value='Production checked') as production:
            output = self.controller.cycle()
        story.assert_called_once()
        production.assert_called_once()
        self.assertIn('Excavation progressing', output)
        self.assertIn('Production checked', output)

    def test_failed_excavation_does_not_block_independent_services(self):
        with patch('fortress_excavation.step', side_effect=TimeoutError('dig disconnected')), \
             patch.object(self.controller, 'production_cycle', return_value='Production checked') as production:
            output = self.controller.cycle()
        production.assert_called_once()
        self.assertIn('other checks continue', output)
        self.assertGreater(self.controller.a['service_retries']['excavation'], 0)

    def test_diagnostic_backoff_keeps_observation_fresh(self):
        self.controller.failure(RuntimeError('model unavailable'))
        self.s['tick'] = 2000
        self.controller.cycle()
        self.assertEqual(self.controller.a['observation']['tick'], 2000)
        self.controller.diagnose.assert_not_called()

    def test_fourth_cycle_allows_production_after_a_survival_decision(self):
        self.controller.a['model_cycle']=3
        def consume(controller,snapshot):
            self.assertTrue(controller.take_model_turn())
            return 'Survival decision handled'
        with patch('fortress_survival.step',side_effect=consume):
            output=self.controller.cycle()
        self.assertIn('Survival decision handled',output)
        self.assertEqual(self.controller.a['active']['order_id'],9)
        self.assertEqual(self.controller.model_budget,0)

    def test_critical_drink_shortage_blocks_new_furniture_orders(self):
        self.s['supplies']={'DRINK':0}
        result=self.controller.production_cycle(self.s)
        self.assertIn('Furniture deferred',result)
        self.controller.diagnose.assert_not_called()
        self.assertIsNone(self.controller.a['active'])

    def test_retrieved_experience_reaches_production_model_request(self):
        self.s['versions'] = {'df': 'test', 'dfhack': 'test'}
        self.controller.observation()
        self.controller.remember('example', self.s, 'Furniture delayed', 'Inspect material access',
            'uncertain', {'cause': 'unknown'}, ['production'])
        client = Mock()
        client.chat.return_value.message.content = json.dumps(self.d)
        with patch.object(self.steward, 'client', return_value=client):
            AutonomousController.diagnose(self.controller, self.s, self.controller.eligible(self.s))
        payload = json.loads(client.chat.call_args.kwargs['messages'][1]['content'])
        self.assertEqual(len(payload['candidate_experiences']), 1)
        self.assertEqual(payload['candidate_experiences'][0]['outcome'], 'uncertain')


if __name__ == '__main__':
    unittest.main()
