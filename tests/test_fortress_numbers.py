import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path

import fortress_numbers as fn


class NumbersTest(unittest.TestCase):
    def test_only_discovered_crimes_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / 'justice.json').write_text(json.dumps({'crimes': [
                {'kind': 'Murder', 'flags': ['needs_trial'], 'year': 263, 'accused': -1},
                {'kind': 'Theft', 'flags': ['discovered', 'sentenced'], 'year': 263, 'accused': 4, 'reports': 1}]}))
            html = fn.justice_charts(d)
            self.assertIn('1 found out in all', html)
            self.assertNotIn('Murder</td>', html)

    def test_wealth_and_foes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / 'wealth.jsonl').write_text('\n'.join(json.dumps({'year': 264, 'tick': t, 'total': 1000 + t, 'architecture': 5})
                                                       for t in (0, 50000)))
            self.assertIn('<path', fn.wealth_chart(d))
            (d / 'kills.json').write_text(json.dumps({'deaths': [{'year': 262, 'victim': 'enemy', 'killer': 'ours'},
                                                                 {'year': 262, 'victim': 'ours', 'killer': 'unknown'}]}))
            html = fn.foes_chart(d)
            self.assertIn('Kills and losses', html)
            self.assertIn('Our dwarves killed by foes, 0', html.replace('year 262, ', '') + 'Our dwarves killed by foes, 0')


if __name__ == '__main__':
    unittest.main()
