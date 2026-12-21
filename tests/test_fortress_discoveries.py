"""Discoveries told in the world (0.100.330)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_discoveries as fd


class Saga:
    def __init__(self):
        self.data = {'fort_name': {'english': 'Brassvessels'}, 'cast': {
            '1': {'name': 'Urist', 'alive': True, 'age': 40, 'skills': [{'name': 'BREWING', 'rating': 5}]},
            '2': {'name': 'Bomrek', 'alive': True, 'age': 60, 'profession': 'Brewer', 'skills': [{'name': 'BREWING', 'rating': 4}]},
            '4': {'name': 'Kivish', 'alive': True, 'age': 60, 'profession': 'Miner', 'skills': [{'name': 'BREWING', 'rating': 12}]},
            '3': {'name': 'Olin', 'alive': False, 'age': 50, 'skills': [{'name': 'BREWING', 'rating': 20}]}}}

    def profile(self, key):
        return {'name': self.data['cast'][key]['name']}


class DiscoveryTest(unittest.TestCase):
    def test_the_best_living_brewer_tells_it_once(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'harness-log.json').write_text(json.dumps({'entries': [
                {'title': 'Stills', 'fort': 'Brassvessels', 'discovery': {'skill': 'BREWING', 'what': 'the tally said 14'}},
                {'title': 'Other', 'fort': 'Brassvessels'}]}), encoding='utf-8')
            scribe = MagicMock()
            scribe.request.return_value = True
            c = SimpleNamespace(a={'skills': {}}, saga=Saga(), scribe=scribe, tell_story=True, loop=MagicMock())
            snap = {'year': 282, 'tick': 5000, 'citizens': 133}
            with patch.object(fd, 'ROOT', Path(d)), patch('fortress_lore.game_date', return_value='5 Granite 282'), \
                    patch('fortress_story.label', side_effect=lambda p: p['name']):
                self.assertIn('Bomrek writes', fd.step(c, snap))
                self.assertIsNone(fd.step(c, snap))               # Told once.
            kind, facts = scribe.request.call_args[0][1], scribe.request.call_args[0][2]
            self.assertEqual(kind, 'voice')
            self.assertEqual(facts['what_the_dwarves_found_out'], 'the tally said 14')
            self.assertIn('never mention code', facts['how_to_tell_it'])


if __name__ == '__main__':
    unittest.main()
