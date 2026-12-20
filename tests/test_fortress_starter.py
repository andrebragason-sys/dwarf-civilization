import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
import tempfile
from unittest.mock import Mock, patch
from fortress_starter import action_code, step
from fortress_autonomy import fingerprint, verified_autosave


class StarterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = patch('fortress_starter.ROOT', Path(self.tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.snapshot = {'save': 'x', 'site': 1, 'inventory': {}, 'workshops': {}}
        self.controller = SimpleNamespace(dry_run=False, a={'survey': {
            'tree_candidates': [{'x': 20, 'y': 20, 'z': 10}]}}, loop=Mock(), steward=Mock())

    def test_uncertain_tree_action_not_retried(self):
        self.controller.steward._run.side_effect = TimeoutError('unknown outcome')
        with self.assertRaises(TimeoutError):
            step(self.controller, self.snapshot)
        self.assertIsNone(step(self.controller, self.snapshot))
        self.controller.steward._run.assert_called_once()
        self.assertEqual(self.controller.a['starter_actions'][0]['status'], 'intent')

    def test_dry_run_never_designates_or_places(self):
        self.controller.dry_run = True
        self.assertIsNone(step(self.controller, self.snapshot))
        self.controller.steward._run.assert_not_called()

    def test_tree_target_not_repeated_after_success(self):
        self.controller.steward._run.return_value = 'STARTER_RESULT:' + json.dumps({'status': 'designated'}, indent=2)
        self.assertIn('designated', step(self.controller, self.snapshot))
        self.assertIsNone(step(self.controller, self.snapshot))
        self.controller.steward._run.assert_called_once()

    def test_three_tree_lifetime_budget(self):
        self.controller.a['starter_actions'] = [{'action': 'tree', 'status': 'designated',
            'pos': {'x': x, 'y': 10, 'z': 10}} for x in range(3)]
        self.assertIsNone(step(self.controller, self.snapshot))
        self.controller.steward._run.assert_not_called()

    def test_invalid_action_and_coordinates_rejected(self):
        for action, pos in [('dig', {'x': 1, 'y': 2, 'z': 3}),
                            ('tree', {'x': True, 'y': 2, 'z': 3})]:
            with self.assertRaises(ValueError):
                action_code(self.snapshot, action, pos)

    def test_narrative_changes_do_not_trigger_production_diagnosis(self):
        before = dict(self.snapshot, people=[{'stress': 10}], reports=[], tick=1)
        after = dict(before, people=[{'stress': 20}], reports=[{'text': 'Rain'}], tick=50)
        self.assertEqual(fingerprint(before), fingerprint(after))
        self.assertNotEqual(fingerprint(before), fingerprint(dict(after, manager_count=1)))

    def test_autosave_requires_matching_evidence_and_forward_time(self):
        old = dict(self.snapshot, year=250, tick=100, people=[{'id': 42}],
                   reports=[{'id': 1, 'text': 'Unique founding report'}])
        new = dict(old, save='autosave 1', tick=101)
        self.assertTrue(verified_autosave(old, new))
        for bad in (dict(new, tick=99), dict(new, people=[{'id': 43}]),
                    dict(new, reports=[]), dict(new, site=2), dict(new, reports=[{'id':1,'text':'Other world'}])):
            self.assertFalse(verified_autosave(old, bad))
        self.assertTrue(verified_autosave(old,dict(new,save='renamed fort')))
        old['world_identity']={'world':'A','civ':1,'site':1}
        newer=dict(new,world_identity=old['world_identity'],people=[{'id':43}])
        self.assertTrue(verified_autosave(old,newer))
        self.assertFalse(verified_autosave(old,dict(newer,world_identity={'world':'B','civ':1,'site':1})))
