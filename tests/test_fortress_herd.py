import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_herd as herd


class Loop:
    def __init__(self, d):
        self.directory, self.events = Path(d), []

    def event(self, kind, **kw):
        self.events.append((kind, kw))

    def save(self):
        pass


class HerdTests(unittest.TestCase):
    def test_surplus_marked_once_a_day_and_told(self):
        calls = []
        real = herd.run
        herd.run = lambda steward, snapshot, act, famine=False: calls.append(act) or {
            'kinds': {'PIG': {'adults': 7, 'marked': 0}}, 'marked': [{'id': 1, 'kind': 'PIG', 'male': True}]}
        try:
            with tempfile.TemporaryDirectory() as d:
                c = SimpleNamespace(a={}, dry_run=False, loop=Loop(d), steward=None)
                message = herd.step(c, {'year': 266, 'tick': 1000})
                self.assertEqual(message, 'Herds: 1 pig from the surplus marked for the butcher (six adults of each kind are kept, and no more than 50 dogs).')
                self.assertEqual(calls, [True])
                self.assertIsNone(herd.step(c, {'year': 266, 'tick': 1500}))  # Once a game day.
                self.assertEqual(c.a['skills']['herd']['marked'], [1])
        finally:
            herd.run = real

    def test_words(self):
        self.assertEqual(herd.words([{'kind': 'BIRD_TURKEY'}, {'kind': 'PIG'}, {'kind': 'PIG'}]), '2 pig, 1 turkey')


if __name__ == '__main__':
    unittest.main()
