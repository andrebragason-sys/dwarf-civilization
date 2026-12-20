import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path


class DecisionJournalTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        fort = lambda g, c: {'save': 's', 'game': g, 'citizens': c, 'drink': 100, 'food': 50,
                             'bands': {'content': c // 10, 'miserable': 1}}
        rows = [
            {'start': 1.0, 'caller': 'fortress_moodcouncil.ask', 'reply': '{"remedies": ["rest"], "reason": "x"}',
             'messages': [{'role': 'system', 'prompt_id': 'abc', 'text': 'You are the council.'},
                          {'role': 'user', 'content': '{"bands": {}}'}], 'fort': fort(1000, 70)},
            {'start': 2.0, 'caller': 'fortress_story.compose', 'reply': 'Once upon a time',
             'messages': [], 'fort': fort(2000, 70)},
            {'start': 3.0, 'caller': 'fortress_planner.choose_focus', 'reply': '{"focus": "food"}',
             'messages': [{'role': 'system', 'prompt_id': 'abc'}, {'role': 'user', 'content': '{}'}],
             'fort': fort(1000 + 100800, 75)},
            {'start': 4.0, 'caller': 'fortress_threat.ask', 'error': 'timed out', 'messages': []},
        ]
        (self.dir / 'ollama-calls.jsonl').write_text('\n'.join(json.dumps(r) for r in rows) + '\n', encoding='utf-8')

    def test_only_decisions_with_their_outcome_a_season_later(self):
        from fortress_decisions import journal
        entries = journal(self.dir)
        self.assertEqual([e['kind'] for e in entries], ['moods', 'focus'])   # No story, no failed call.
        moods = entries[0]
        self.assertEqual(moods['system'], 'You are the council.')
        self.assertEqual(entries[1]['system'], 'You are the council.')       # Restored from its first copy.
        self.assertEqual(moods['outcome']['citizens'], [70, 75])
        self.assertEqual(moods['outcome']['after_ticks'], 100800)
        self.assertIsNone(entries[1]['outcome'])                              # Nothing a season after it yet.

    def test_reviews_stats_and_export(self):
        from fortress_decisions import export, journal, review, stats
        a, b = [e['id'] for e in journal(self.dir)]
        review(a, 'better', 'Company answers the needs most often unmet.', '{"remedies": ["company"], "reason": "y"}',
               state=self.dir)
        review(b, 'agree', 'Food was short.', state=self.dir)
        with self.assertRaises(ValueError):
            review(a, 'better', 'no answer', state=self.dir)
        with self.assertRaises(ValueError):
            review(a, 'better', 'not the model form', 'plain words', state=self.dir)
        s = stats(self.dir)
        self.assertEqual((s['moods']['reviewed'], s['moods']['agreement']), (1, 0.0))
        self.assertEqual(s['focus']['agreement'], 1.0)
        out = self.dir / 'train.jsonl'
        self.assertEqual(export(out, state=self.dir), 2)
        first = json.loads(out.read_text(encoding='utf-8').splitlines()[0])
        self.assertEqual(first['messages'][2]['content'], '{"remedies": ["company"], "reason": "y"}')


if __name__ == '__main__':
    unittest.main()
