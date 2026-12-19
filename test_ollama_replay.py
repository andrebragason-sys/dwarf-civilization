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
                     'messages': [{'role': 'system', 'prompt_id': 'abc', 'text': 'You decide petitions.'},
                                  {'role': 'user', 'content': '{"who": "a bard"}'}]},
                    {'caller': 'fortress_petitions.ask', 'start': 2, 'reply': '{"answer": "deny"}',
                     'messages': [{'role': 'system', 'prompt_id': 'abc'}, {'role': 'user', 'content': '{"who": "a spy"}'}]}]
            p.write_text('\n'.join(json.dumps(r) for r in rows), encoding='utf-8')
            calls = replay.logged(p, ['fortress_petitions.ask'], 5)
        self.assertEqual([c['messages'][0]['content'] for c in calls], ['You decide petitions.'] * 2)
        self.assertEqual(calls[0]['num_predict'], 80)

    def test_choices_compare_short_fields_only(self):
        a = replay.choices('{"answer": "accept", "reason": "' + 'long words ' * 10 + '", "order": ["a", "b"]}')
        b = replay.choices('{"answer": "deny", "order": ["a", "b"]}')
        self.assertEqual(set(a), {'answer', 'order'})
        self.assertEqual(replay.agreement(a, b), 0.5)
        self.assertIsNone(replay.choices('not json'))


if __name__ == '__main__':
    unittest.main()
