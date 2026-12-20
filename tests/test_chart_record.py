import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""The charts must see a fort's whole record, even when its saga has pruned old beats
(Phantomstandard lost its founding, arrivals and births to 600 beats of combat, and fell
out of six charts on 2026-12-07)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fortress_blog_extras as extras
from fortress_story import MAX_BEATS, Saga


class ChartRecordTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.dir = self.root / 'test-progress'
        self.dir.mkdir()

    def write_fort(self, saga_beats, history_beats):
        cast = {'1': {'id': 1, 'name': 'Urist', 'alive': True, 'first_seen': [251, 1000]},
                '2': {'id': 2, 'name': 'Kib', 'alive': True, 'first_seen': [252, 5000]}}
        saga = {'cast': cast, 'beats': saga_beats,
                'stock_log': [{'year': 252, 'tick': 0, 'drink': 50, 'food': 40, 'citizens': 2}]}
        (self.dir / 'saga.json').write_text(json.dumps(saga), encoding='utf-8')
        with (self.dir / 'history.jsonl').open('w', encoding='utf-8') as handle:
            for beat in history_beats:
                handle.write(json.dumps({'time': 1, 'event': 'story_beat', 'beat': beat}) + '\n')

    def test_pruned_beats_come_back_from_history(self):
        founding = {'n': 1, 'kind': 'founding', 'year': 251, 'tick': 1000, 'text': 'watching', 'who': [1]}
        arrival = {'n': 2, 'kind': 'arrival', 'year': 252, 'tick': 5000, 'text': 'Kib joined', 'who': [2]}
        birth = {'n': 3, 'kind': 'birth', 'year': 253, 'tick': 10, 'text': 'born', 'who': []}
        threat = {'n': 4, 'kind': 'threat', 'year': 253, 'tick': 20, 'text': 'An ambush!', 'who': []}
        self.write_fort([threat], [founding, arrival, birth, threat])
        with mock.patch.object(extras, 'ROOT', self.root):
            t = extras.tale({'folder': 'test-progress'})
        self.assertIsNotNone(t['start'])
        self.assertEqual([c['name'] for c in t['founders']], ['Urist'])
        self.assertEqual((t['migrants'], t['births']), (1, 1))

    def test_no_founding_anywhere_falls_back_to_first_seen(self):
        self.write_fort([], [])
        with mock.patch.object(extras, 'ROOT', self.root):
            t = extras.tale({'folder': 'test-progress'})
        self.assertIsNotNone(t['start'])
        self.assertEqual([c['name'] for c in t['founders']], ['Urist'])

    def test_saga_never_prunes_its_founding(self):
        saga = Saga(self.dir)
        saga.data['beats'] = []
        saga.beat('founding', 251, 1, 'The overseer began watching.')
        for i in range(MAX_BEATS + 50):
            saga.beat('death' if i % 7 == 0 else 'threat', 251, 2 + i,
                      'The goblin strikes the miner!' if i % 2 else 'An ambush! %d' % i)
        kinds = [b['kind'] for b in saga.data['beats']]
        self.assertEqual(len(kinds), MAX_BEATS)
        self.assertEqual(kinds[0], 'founding')
        combat = sum(1 for i in range(MAX_BEATS + 50) if i % 2)
        dropped = MAX_BEATS + 51 - MAX_BEATS
        self.assertEqual(sum('strikes' in b['text'] for b in saga.data['beats']), combat - dropped)  # Combat goes first.


if __name__ == '__main__':
    unittest.main()
