import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_moods


class FakeLoop:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.events = []

    def event(self, kind, **data):
        self.events.append((kind, data))

    def save(self):
        pass


RAW = {'bands': {'content': 3, 'getting_by': 1, 'unhappy': 1, 'miserable': 1}, 'total': 6, 'stress_sum': 60000,
       'needs': {'TAKE_IT_EASY': 4, 'PrayOrMedidate': 2}, 'thoughts': {'-Drink': 3, '-Rain': 1, '+Socialize': 5},
       'moody': {},
       'people': [{'id': 1, 'name': 'Urist McGloom, Miner', 'stress': 120000, 'band': 'miserable', 'soldier': False,
                   'unmet': ['TAKE_IT_EASY'], 'felt': [{'emotion': 'ANGER', 'thought': 'Drink', 'strength': 50, 'bad': True}]},
                  {'id': 2, 'name': 'Bomrek Fine, Mason', 'stress': -40000, 'band': 'content', 'soldier': True,
                   'unmet': {}, 'felt': {}}]}


class MoodTests(unittest.TestCase):
    def controller(self, directory):
        return SimpleNamespace(a={}, dry_run=False, loop=FakeLoop(directory), steward=None)

    def test_summary_sorts_and_reports(self):
        line = fortress_moods.summary(fortress_moods.read.__globals__['json'].loads(json.dumps(RAW)), 260, 1200)
        self.assertEqual(line['mean_stress'], 10000)
        self.assertEqual(line['needs'][0], ('TAKE_IT_EASY', 4))
        self.assertEqual(line['bad_thoughts'][0], ('Drink', 3))
        self.assertEqual(line['most_stressed'][0]['name'], 'Urist McGloom, Miner')
        text = fortress_moods.report(line)
        self.assertIn('3 content', text)
        self.assertIn('take it easy (4)', text)

    def test_step_writes_a_line_a_day_and_names_the_miserable(self):
        original = fortress_moods.read
        fortress_moods.read = lambda steward, snapshot: json.loads(json.dumps(RAW))
        try:
            with tempfile.TemporaryDirectory() as d:
                c = self.controller(d)
                snap = {'year': 260, 'tick': 1200, 'save': 's', 'site': 1}
                message = fortress_moods.step(c, snap)
                self.assertIn('Urist McGloom is miserable (drink)', message)
                self.assertIn('Moods: 3 content', message)
                self.assertIsNone(fortress_moods.step(c, dict(snap, tick=1300)))  # Same day.
                message = fortress_moods.step(c, dict(snap, tick=2500))
                self.assertIsNone(message)  # Not newly miserable, not a new week.
                lines = (Path(d) / 'moods.jsonl').read_text(encoding='utf-8').splitlines()
                self.assertEqual(len(lines), 2)
                self.assertEqual(c.a['skills']['moods']['miserable'], ['Urist McGloom, Miner'])
        finally:
            fortress_moods.read = original

    def test_readable(self):
        self.assertEqual(fortress_moods.readable('NeedsUnfulfilled'), 'needs unfulfilled')
        self.assertEqual(fortress_moods.readable('TAKE_IT_EASY'), 'take it easy')


if __name__ == '__main__':
    unittest.main()
