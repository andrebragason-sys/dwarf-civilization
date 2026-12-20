import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_overseer as ov


class Saga:
    def __init__(self, cast):
        self.data = {'cast': cast, 'beats': []}

    def profile(self, unit_id):
        p = self.data['cast'].get(str(unit_id))
        return {'name': '%s the %s' % (p['name'], p['profession'].lower()), 'traits': p.get('traits', [])} if p else None


class OverseerTests(unittest.TestCase):
    def test_the_leader_keeps_the_diary_and_a_new_one_says_so_once(self):
        d = Path(tempfile.mkdtemp())
        cast = {'1': {'id': 1, 'name': 'Meng', 'profession': 'Expedition Leader', 'alive': True, 'first_seen': [251, 10]},
                '2': {'id': 2, 'name': 'Tobul', 'profession': 'Broker', 'alive': True, 'first_seen': [252, 10]}}
        events = []
        c = SimpleNamespace(saga=Saga(cast), loop=SimpleNamespace(directory=d, event=lambda *a, **k: events.append(a)))
        self.assertIn('Meng', ov.step(c, {'year': 251, 'tick': 20}))
        self.assertFalse(ov.takeover_due(d))  # The first leader has nobody to succeed.
        cast['1'].update(alive=False, death={'year': 261, 'tick': 12242, 'cause': 'INFECTION', 'killer': 'Dodok, Dwarven Child'})
        cast['2']['profession'] = 'Mayor'
        self.assertIn('Tobul', ov.step(c, {'year': 261, 'tick': 20000}))
        self.assertTrue(ov.takeover_due(d))
        self.assertEqual(ov.writer_at(d, 255, 0)['name'], 'Meng')
        self.assertEqual(ov.writer_at(d, 261, 13000)['name'], 'Tobul')  # From the day the old leader died.
        self.assertNotIn('you_have_just_taken_over', ov.facts(c, 'entry'))
        told = ov.facts(c, 'dispatch')['you_have_just_taken_over']
        self.assertIn('infection', told['the_leader_before_you']['what_became_of_them'])
        self.assertFalse(ov.takeover_due(d))
        self.assertNotIn('you_have_just_taken_over', ov.facts(c, 'dispatch'))

    def test_no_killer_named_for_drained_blood(self):
        text = ov.ending({'death': {'year': 1, 'tick': 0, 'cause': 'DRAIN_BLOOD', 'killer': 'Doren'}})
        self.assertNotIn('Doren', text)


if __name__ == '__main__':
    unittest.main()
