import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import ollama_usage


class UsageTests(unittest.TestCase):
    def test_summary_counts_minutes_speed_and_skips(self):
        calls = [{'caller': 'fortress_tribunal.judge', 'seconds': 120, 'options': {'num_ctx': 4096}, 'eval_count': 400,
                  'eval_duration': 100e9, 'prompt_eval_count': 3000, 'total_duration': 110e9, 'load_duration': 0},
                 {'caller': 'fortress_petitions.ask', 'seconds': 60, 'options': {'num_ctx': 4096}, 'error': 'timeout'}]
        text = ollama_usage.summary(calls, [{'event': 'moot_case_unchanged'}], 1)
        self.assertIn('2 calls, 3 model-minutes (busy 5% of the time), 1 failed', text)
        self.assertIn('Writes 4.0 tokens/s, reads 300 tokens/s', text)
        self.assertIn('Hearings skipped, nothing new: 1', text)


if __name__ == '__main__':
    unittest.main()
