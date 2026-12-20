import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""fortress_register: the Moot's register (owner, 2026-12-11: notes on who is sentenced and if and when it is done)."""
import json
import tempfile
import unittest
from pathlib import Path

import fortress_register as R


class Register(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()) / 'fort-progress'
        self.dir.mkdir()
        (self.dir / 'series.jsonl').write_text('\n'.join(json.dumps({'time': t, 'year': 266, 'tick': t * 1000}) for t in range(0, 300, 10)),
                                               encoding='utf-8')

    def history(self, rows):
        (self.dir / 'history.jsonl').write_text('\n'.join(json.dumps(r) for r in rows), encoding='utf-8')

    def test_banished_after_a_death_sentence(self):
        self.history([
            {'time': 10, 'event': 'moot_judgement', 'unit': 7, 'name': 'Own', 'shown': 'Shown', 'severity': 'serious', 'sentence': 'execute',
             'reason': 'The mayor drained 24 dwarves. The hold must be safe.', 'carried': 'ordered'},
            {'time': 100, 'event': 'moot_sentence_banished', 'unit': 7, 'name': 'Own', 'carried': 'failed'},
            {'time': 120, 'event': 'moot_sentence_done', 'unit': 7, 'sentence': 'exile'}])
        case = R.build(self.dir)['7']
        self.assertEqual(case['outcome']['state'], 'banished')
        self.assertIn('turned to banishment', case['outcome']['words'])
        self.assertEqual(case['hearings'][0]['reason'], 'The hold must be safe.')  # Nobody saw who drained them.
        self.assertTrue((self.dir / 'sentences.json').exists())

    def test_pending_and_gone_without_a_death(self):
        self.history([
            {'time': 10, 'event': 'moot_judgement', 'unit': 1, 'name': 'A', 'sentence': 'execute', 'carried': 'ordered'},
            {'time': 10, 'event': 'moot_judgement', 'unit': 2, 'name': 'B', 'sentence': 'execute', 'carried': 'ordered'},
            {'time': 50, 'event': 'moot_sentence_done', 'unit': 2, 'sentence': 'execute'}])
        cases = R.build(self.dir)
        self.assertEqual(cases['1']['outcome']['state'], 'pending')
        self.assertEqual(cases['2']['outcome']['state'], 'gone')

    def test_commuted_and_watched(self):
        self.history([
            {'time': 10, 'event': 'moot_judgement', 'unit': 3, 'name': 'C', 'sentence': 'execute'},
            {'time': 20, 'event': 'moot_sentence_commuted', 'unit': 3, 'name': 'C'},
            {'time': 30, 'event': 'moot_judgement', 'unit': 3, 'name': 'C', 'sentence': 'watch'}])
        self.assertIn('Death set aside', R.build(self.dir)['3']['outcome']['words'])

    def test_cases_once_written_stay(self):
        self.history([{'time': 10, 'event': 'moot_judgement', 'unit': 4, 'name': 'D', 'sentence': 'watch'}])
        R.build(self.dir)
        self.history([])
        self.assertIn('4', R.build(self.dir))

    def test_clock_runs_between_rows(self):
        self.assertEqual(R.game_clock(self.dir)(15), (266, 15000))


if __name__ == '__main__':
    unittest.main()
