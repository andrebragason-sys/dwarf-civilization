import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path

import ollama_replay as replay


class ReplayTests(unittest.TestCase):
    def test_logged_calls_get_their_system_prompt_back(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, 'calls.jsonl')
            rows = [{'caller': 'fortress_petitions.ask', 'start': 1, 'reply': '{"answer": "accept"}', 'options': {'num_predict': 80},
                     'format': 'schema', 'schema_id': 's1', 'schema': {'type': 'object'},
                     'messages': [{'role': 'system', 'prompt_id': 'abc', 'text': 'You decide petitions.'},
                                  {'role': 'user', 'content': '{"who": "a bard"}'}]},
                    {'caller': 'fortress_petitions.ask', 'start': 2, 'reply': '{"answer": "deny"}', 'format': 'schema', 'schema_id': 's1',
                     'messages': [{'role': 'system', 'prompt_id': 'abc'}, {'role': 'user', 'content': '{"who": "a spy"}'}]}]
            p.write_text('\n'.join(json.dumps(r) for r in rows), encoding='utf-8')
            calls = replay.logged(p, ['fortress_petitions.ask'], 5)
        self.assertEqual([c['messages'][0]['content'] for c in calls], ['You decide petitions.'] * 2)
        self.assertEqual(calls[0]['num_predict'], 80)
        self.assertEqual([c['schema'] for c in calls], [{'type': 'object'}] * 2)

    def test_a_call_with_no_schema_is_skipped_and_fixed_ones_are_found(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, 'calls.jsonl')
            p.write_text(json.dumps({'caller': 'fortress_threat.ask', 'start': 1, 'reply': '{}', 'format': 'schema',
                                     'messages': [{'role': 'user', 'content': 'x'}]}), encoding='utf-8')
            self.assertEqual(replay.logged(p, ['fortress_threat.ask'], 5), [])
        self.assertIsNotNone(replay.fixed_schema('fortress_priorities.ask_model'))

    def test_choices_compare_short_fields_only(self):
        a = replay.choices('{"answer": "accept", "reason": "' + 'long words ' * 10 + '", "order": ["a", "b"]}')
        b = replay.choices('{"answer": "deny", "order": ["a", "b"]}')
        self.assertEqual(set(a), {'answer', 'order'})
        self.assertEqual(replay.agreement(a, b), 0.5)
        self.assertIsNone(replay.choices('not json'))


if __name__ == '__main__':
    unittest.main()
