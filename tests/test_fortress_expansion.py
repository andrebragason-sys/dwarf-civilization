import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from excavation_layouts import build_block
from fortress_expansion import (available_blocks, canonical, code, seed, step)


class ExpansionTests(unittest.TestCase):
    def test_office_demand_is_saved_with_selected_excavation(self):
        self.controller.a['expansion']=seed(self.starter)
        self.snapshot.update(administrator_roles={'MANAGER':[900],'BOOKKEEPER':[900]},owned_offices=[])
        options=available_blocks(self.controller.a['expansion'])
        self.controller.steward.client().chat.return_value.message.content=json.dumps({'plan_id':options[0]['id'],'reason':'Office needed'})
        with patch('fortress_expansion.run',return_value={'status':'in_progress','complete':0}):
            result=step(self.controller,self.snapshot)
        node=self.controller.a['expansion']['nodes'][-1]
        self.assertIn('intent saved',result)
        self.assertEqual((node['purpose'],node['office_for'],node['status']),('office',900,'intent'))

    def test_office_furnishing_blocks_next_room_until_verified(self):
        self.active.update(status='complete',purpose='office',office_for=900,room_bounds=self.block['room_bounds'])
        self.controller.a['offices']={self.active['id']:{'status':'furnishing'}}
        with patch('fortress_expansion.run') as native:
            self.assertIsNone(step(self.controller,self.snapshot))
        native.assert_not_called()
        self.controller.a['offices'][self.active['id']]['status']='verified'
        with patch('fortress_expansion.run',return_value={'status':'in_progress','complete':0}) as native:
            step(self.controller,self.snapshot)
        native.assert_called()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root_patch = patch('fortress_expansion.ROOT', Path(self.tmp.name))
        root_patch.start()
        self.addCleanup(root_patch.stop)
        self.snapshot = {
            'save': 'save-one', 'site': 3, 'versions': {'df': 'test'},
            'year': 250, 'tick': 1000, 'citizens': 1,
            'supplies': {'DRINK': 40}, 'installed': {'Bed': 1},
        }
        self.starter = {'plan': {'x': 100, 'y': 100, 'z': 10}}
        self.graph = seed(self.starter)
        self.block = build_block(self.graph['nodes'][0]['room_bounds'], 'east')
        self.active = {'id': 'starter:east', 'parent': 'starter',
                       'block': self.block, 'status': 'intent'}
        self.graph['nodes'].append(self.active)
        self.controller = SimpleNamespace(
            a={'excavation': {'complete': True, **self.starter}, 'expansion': self.graph},
            dry_run=False, loop=Mock(), steward=Mock(), take_model_turn=Mock(return_value=True))
        self.controller.steward.client().chat.return_value.message.content = json.dumps(
            {'plan_id': 'wait', 'reason': 'No expansion'})

    @staticmethod
    def cells(block):
        return {(q['x'], q['y'], q['z']) for q in block['targets']}

    def test_canonical_geometry_rejects_tampered_targets(self):
        altered = copy.deepcopy(self.block)
        altered['targets'][0]['x'] += 1
        with self.assertRaisesRegex(ValueError, 'altered'):
            canonical(altered)
        with self.assertRaisesRegex(ValueError, 'altered'):
            code(self.snapshot, 'inspect', altered, self.graph['entrance'])

    def test_code_rejects_outside_sixty_tile_and_wrong_z_envelopes(self):
        far_access = {'x1': 300, 'y1': 200, 'x2': 308, 'y2': 208, 'z': 9}
        far = build_block(far_access, 'north')
        with self.assertRaisesRegex(ValueError, 'envelope'):
            code(self.snapshot, 'inspect', far, self.graph['entrance'])
        wrong_level = build_block({**self.block['access'], 'z': 8}, 'east')
        with self.assertRaisesRegex(ValueError, 'envelope'):
            code(self.snapshot, 'inspect', wrong_level, self.graph['entrance'])

    def test_available_graph_blocks_exclude_reserved_overlaps(self):
        graph = seed(self.starter)
        parent = graph['nodes'][0]
        extension = build_block(parent['room_bounds'], 'east')
        graph['nodes'].append({'id': 'starter:east', 'status': 'complete',
                               'block': extension, 'room_bounds': extension['room_bounds']})
        reserved = self.cells(extension)
        options = available_blocks(graph)
        self.assertTrue(options)
        self.assertFalse(any(self.cells(option['block']) & reserved for option in options))
        self.assertNotIn('starter:east:west', {option['id'] for option in options})

    def test_seed_uses_starter_footprint_as_root_and_child_parent(self):
        graph = seed(self.starter)
        self.assertEqual(graph['entrance'], self.starter['plan'])
        root = graph['nodes'][0]
        self.assertEqual((root['id'], root['status']), ('starter', 'complete'))
        bounds = root['room_bounds']
        self.assertEqual(bounds, {'x1': 99, 'x2': 103, 'y1': 107, 'y2': 111, 'z': 9})
        options = available_blocks(graph)
        self.assertTrue(options)
        self.assertTrue(all(option['parent'] == 'starter' for option in options))

    def test_stop_request_prevents_all_game_calls(self):
        stop = Path(self.tmp.name) / 'autonomy-runtime' / 'stop'
        stop.parent.mkdir()
        stop.write_text('stop')
        with patch('fortress_expansion.run') as native:
            self.assertIsNone(step(self.controller, self.snapshot))
        native.assert_not_called()

    def test_active_block_in_dry_run_only_inspects(self):
        self.controller.dry_run = True
        with patch('fortress_expansion.run', return_value={
                'status': 'in_progress', 'complete': 0, 'total': len(self.block['targets'])}) as native:
            result = step(self.controller, self.snapshot)
        self.assertIn('designation deferred', result)
        self.assertEqual([call.args[2] for call in native.call_args_list], ['inspect'])

    def test_zero_drinks_only_inspects_and_never_designates(self):
        self.snapshot['supplies']['DRINK'] = 0
        with patch('fortress_expansion.run', return_value={
                'status': 'in_progress', 'complete': 0, 'total': len(self.block['targets'])}) as native:
            result = step(self.controller, self.snapshot)
        self.assertIn('designation deferred', result)
        self.assertEqual([call.args[2] for call in native.call_args_list], ['inspect'])

    def test_blocked_hazard_inspection_never_designates(self):
        with patch('fortress_expansion.run', return_value={
                'status': 'blocked', 'reason': 'Water table'}) as native:
            result = step(self.controller, self.snapshot)
        self.assertIn('Water table', result)
        self.assertEqual(self.active['status'], 'blocked')
        self.assertEqual([call.args[2] for call in native.call_args_list], ['inspect'])

    def test_held_room_told_once_and_looked_at_daily(self):
        with patch('fortress_expansion.run', return_value={'status': 'blocked', 'reason': 'Water table'}) as native:
            self.assertIn('Water table', step(self.controller, self.snapshot))
            self.assertIsNone(step(self.controller, self.snapshot))
            self.assertEqual(native.call_count, 1)
            self.snapshot['tick'] += 1200
            self.assertIsNone(step(self.controller, self.snapshot))
            self.assertEqual(native.call_count, 2)

    def test_complete_native_state_marks_node_complete_without_furnishing_claim(self):
        with patch('fortress_expansion.run', return_value={
                'status': 'complete', 'complete': len(self.block['targets']),
                'total': len(self.block['targets'])}):
            result = step(self.controller, self.snapshot)
        self.assertIn('furnishing and room function are not yet verified', result)
        self.assertEqual(self.active['status'], 'complete')
        self.assertNotIn('furnished', self.active)

    def test_stalled_node_does_not_receive_more_designations(self):
        self.active.update(last_complete=0, last_progress=[250, 1000 - 3600])
        with patch('fortress_expansion.run', return_value={
                'status': 'in_progress', 'complete': 0, 'total': len(self.block['targets'])}) as native:
            result = step(self.controller, self.snapshot)
        self.assertIn('stalled', result)
        self.assertEqual(self.active['status'], 'stalled')
        self.assertEqual([call.args[2] for call in native.call_args_list], ['inspect'])

    def test_missing_designation_receipt_keeps_same_saved_intent(self):
        with patch('fortress_expansion.run', side_effect=[
                {'status': 'in_progress', 'complete': 0, 'total': len(self.block['targets'])},
                RuntimeError('missing receipt')]) as native:
            with self.assertRaisesRegex(RuntimeError, 'missing receipt'):
                step(self.controller, self.snapshot)
        self.assertEqual(self.active['status'], 'intent')
        self.assertEqual(len(self.graph['nodes']), 2)
        self.assertIs(native.call_args_list[0].args[3], self.block)
        self.assertEqual([call.args[2] for call in native.call_args_list], ['inspect', 'designate'])

    def test_unsurveyed_model_choice_is_rejected(self):
        graph = seed(self.starter)
        self.controller.a['expansion'] = graph
        options = available_blocks(graph)
        with patch('fortress_expansion.available_blocks', return_value=options), \
             patch('fortress_expansion.run', return_value={'status': 'in_progress', 'complete': 0}):
            self.controller.steward.client().chat.return_value.message.content = json.dumps(
                {'plan_id': 'invented-coordinate-plan', 'reason': 'Try this'})
            with self.assertRaisesRegex(ValueError, 'Unsurveyed'):
                step(self.controller, self.snapshot)
        self.assertEqual(len(graph['nodes']), 1)

    def test_new_plan_requires_drink_reserve_and_one_bed_per_citizen(self):
        graph = seed(self.starter)
        self.controller.a['expansion'] = graph
        for change in (
            {'supplies': {'DRINK': 29}},
            {'installed': {'Bed': 0}},
        ):
            with self.subTest(change=change):
                snapshot = {**self.snapshot, **change}
                with patch('fortress_expansion.run') as native:
                    self.assertIsNone(step(self.controller, snapshot))
                native.assert_not_called()
                self.assertEqual(len(graph['nodes']), 1)

    def test_completed_bedroom_holds_expansion_until_ownership_is_verified(self):
        graph = seed(self.starter)
        bedroom = {'id': 'starter:east', 'parent': 'starter', 'block': self.block,
                   'room_bounds': self.block['room_bounds'], 'status': 'complete',
                   'purpose': 'bedroom'}
        graph['nodes'].append(bedroom)
        self.controller.a['expansion'] = graph
        self.controller.a['bedrooms'] = {'starter:east': {'status': 'existing_owner'}}
        self.snapshot['citizens'] = 2
        self.snapshot['installed'] = {'Bed': 2}
        with patch('fortress_expansion.run') as native:
            self.assertIsNone(step(self.controller, self.snapshot))
        native.assert_not_called()

        self.controller.a['bedrooms']['starter:east']['status'] = 'verified'
        with patch('fortress_expansion.run', return_value={
                'status': 'in_progress', 'complete': 0, 'total': len(self.block['targets'])}) as native:
            step(self.controller, self.snapshot)
        native.assert_called()


if __name__ == '__main__':
    unittest.main()
