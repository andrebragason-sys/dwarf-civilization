import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""fortress_chronicler (owner, 2026-12-15): loose ends only with news, the queue gate, the trim."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fortress_chronicler as C


class Chronicler(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.fort = self.root / 'fort-progress'
        (self.fort / 'story-queue' / 'pending').mkdir(parents=True)
        (self.fort / 'story-queue' / 'archive').mkdir()

    def saga(self, beats):
        (self.fort / 'saga.json').write_text(json.dumps({'beats': beats, 'cast': {'7': {'name': 'Urist Mod', 'profession': 'Miner'}}}),
                                             encoding='utf-8')

    def test_loose_end_only_with_news(self):
        self.saga([{'kind': 'missing', 'year': 250, 'tick': 100, 'who': [7], 'text': 'Urist Mod is missing.'}])
        first = C.threads_with_news(self.fort, 'entry-1')
        self.assertEqual(len(first), 1)
        self.assertEqual(C.threads_with_news(self.fort, 'entry-1'), first)  # The fact check sees the same.
        self.assertEqual(C.threads_with_news(self.fort, 'entry-2'), [])  # No news: not again.
        self.saga([{'kind': 'missing', 'year': 250, 'tick': 100, 'who': [7], 'text': 'Urist Mod is missing.'},
                   {'kind': 'returned', 'year': 250, 'tick': 900, 'who': [7], 'text': 'Urist Mod came back.'}])
        news = C.threads_with_news(self.fort, 'entry-3')
        self.assertEqual(news[0]['now'], 'resolved')

    def test_gate(self):
        self.assertFalse(C.worth_queueing('voice', 'voice-at-the-season-s-reckoning-254-1-7'))
        self.assertTrue(C.worth_queueing('voice', 'voice-mourning-7'))
        q = self.fort / 'story-queue'
        (q / 'archive' / 'entry-250-001000.json').write_text('{}', encoding='utf-8')
        self.assertFalse(C.worth_queueing('entry', 'entry-250-020000', {'year': 250, 'tick': 20000}, q))
        self.assertTrue(C.worth_queueing('entry', 'entry-250-120000', {'year': 250, 'tick': 120000}, q))

    def test_trim_keeps_what_matters(self):
        p = self.fort / 'story-queue' / 'pending'
        for rid, kind in (('entry-250-1', 'entry'), ('epitaph-7', 'epitaph'), ('voice-mourning-7', 'voice'), ('season-250-0', 'season')):
            (p / (rid + '.json')).write_text(json.dumps({'id': rid, 'kind': kind}), encoding='utf-8')
        with mock.patch.object(C, 'current_fort', return_value='other-progress'):
            C.trim(self.root)
        self.assertEqual(sorted(x.stem for x in p.glob('*.json')), ['epitaph-7', 'voice-mourning-7'])


if __name__ == '__main__':
    unittest.main()
