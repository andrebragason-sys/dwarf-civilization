import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_character as fc

MAYOR = {'code': 'MAYOR', 'name': 'Meng, mayor', 'traits': {'GREGARIOUSNESS': 90, 'FRIENDLINESS': 80, 'ART_INCLINED': 70},
         'values': {'FRIENDSHIP': 40, 'MERRIMENT': 30}, 'gods': [{'id': 7, 'strength': 90}],
         'likes': [{'kind': 'stone', 'name': 'marble'}, {'kind': 'creature', 'name': 'otter'}]}
MANAGER = {'code': 'MANAGER', 'name': 'Ral, manager', 'traits': {'GREGARIOUSNESS': 20}, 'values': {},
           'gods': [], 'likes': [{'kind': 'stone', 'name': 'granite'}, {'kind': 'metal', 'name': 'silver'}]}
RAW = {'leaders': [MANAGER, MAYOR], 'citizens': 100, 'land': {'trees': 500},
       'gods': [{'id': 7, 'name': 'Sarek the Deep', 'spheres': ['EARTH', 'CAVERNS'], 'worshippers': 60}]}


class FakeLoop:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.events = []

    def event(self, kind, **data):
        self.events.append((kind, data))

    def save(self):
        pass


class CharacterTests(unittest.TestCase):
    def test_a_sociable_mayor_makes_a_communal_fort(self):
        prof = fc.profile({}, RAW, {})
        self.assertGreater(prof['leanings']['company'], 60)
        self.assertTrue(all(0 <= v <= 100 for v in prof['leanings'].values()))
        self.assertEqual(prof['favourites']['stone'], 'marble')  # The mayor's love first.
        self.assertEqual(prof['favourites']['metal'], 'silver')
        self.assertEqual(prof['favourites']['motif'], 'otter')
        self.assertEqual(prof['favourites']['chief_god']['name'], 'Sarek the Deep')

    def test_step_records_only_when_the_character_moves(self):
        original = fc.read
        fc.read = lambda steward, snapshot: json.loads(json.dumps(RAW))
        try:
            with tempfile.TemporaryDirectory() as d:
                c = SimpleNamespace(a={}, dry_run=False, loop=FakeLoop(d), steward=None)
                snap = {'year': 260, 'tick': 1200, 'save': 's', 'site': 1}
                message = fc.step(c, snap)
                self.assertIn('Character:', message)
                record = json.loads((Path(d) / 'fortCharacter.json').read_text(encoding='utf-8'))
                self.assertEqual(len(record['history']), 1)
                self.assertIsNone(fc.step(c, dict(snap, tick=2500)))  # Nothing moved.
        finally:
            fc.read = original


if __name__ == '__main__':
    unittest.main()
