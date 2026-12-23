"""Smart trading (0.100.369): buy what the fort lacks, sell light and dear, answer the liaison."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_trade as ft

ROOT = Path(__file__).resolve().parent.parent
LUA = next((x for x in ('texlua', 'lua5.3', 'lua5.4', 'lua') if shutil.which(x)), None)


class Trade(unittest.TestCase):
    def deal(self, fort):
        out = subprocess.run([LUA, str(ROOT / 'tests' / 'trade_stub.lua'), str(ROOT / 'lua'), fort, '2.0'],
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout.split('TRADE_SCREEN_RESULT:')[1])

    @unittest.skipUnless(LUA, 'no Lua to run the script with')
    def test_a_rich_fort_buys_what_it_lacks_and_sells_gems(self):
        got = self.deal('rich')
        self.assertEqual(got['kinds'], {'steel': 40, 'flux': 20, 'food': 100})     # each only up to its target, no beer
        self.assertEqual({s['name'] for s in got['sold']}, {'ruby'})               # weightless and dear; no bin, no artifact
        self.assertEqual(got['offer_weight'], 0)
        self.assertGreaterEqual(got['offer_value'], 2 * got['asked'])

    @unittest.skipUnless(LUA, 'no Lua to run the script with')
    def test_a_poor_thirsty_fort_buys_drink_first(self):
        got = self.deal('poor')
        self.assertEqual(got['bought'][0]['name'], 'beer barrel')

    def test_the_offer_grows_with_wealth(self):
        self.assertEqual(ft.margin('fair', 334945, 1317), 2.0)
        self.assertEqual(ft.margin('fair', 5000, 1000), 1.5)
        self.assertEqual(ft.margin('hard', 1100, 1000), 1.08)
        self.assertEqual(ft.margin('fair', 0, 0), 1.15)

    def test_the_liaison_is_told_and_every_page_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            c = SimpleNamespace(a={'skills': {}}, steward=MagicMock(), dry_run=False, loop=MagicMock(directory=Path(folder)))
            # He waits by the leader; the button is pressed; two pages; the talk is over (0.100.402).
            c.steward._run.side_effect = ['LIAISON_RESULT:' + json.dumps(a) for a in (
                {'open': True, 'answered': True, 'waiting': 1}, {'open': True, 'rows': ['hello'], 'clicked': 'Okay'},
                {'open': True, 'asked': {'Stone': 4}, 'rows': ['x'], 'clicked': 'Done'}, {'open': False})]
            snap = {'save': 's', 'site': 1, 'year': 283, 'tick': 1, 'citizens': 177}
            with patch.object(ft, 'idle', return_value=False):
                self.assertIn('Stone', ft.liaison_step(c, snap, sleep=lambda s: None))
                self.assertIsNone(ft.liaison_step(c, snap))       # looked a moment ago
            self.assertEqual(len((Path(folder) / 'liaison.jsonl').read_text(encoding='utf-8').splitlines()), 2)

    def test_the_council_answers_the_offer_of_a_barony(self):
        """0.100.433 (Hallcages, 287): the question had two answers and the driver knew neither; the clock stood still."""
        with tempfile.TemporaryDirectory() as folder:
            c = SimpleNamespace(a={'skills': {'justice': {'suspects': [{'id': 9}], 'noted': {'7': ['x']}}}}, steward=MagicMock(), dry_run=False,
                                loop=MagicMock(directory=Path(folder)))
            page = {'open': True, 'question': 'barony', 'rows': ['x']}
            heirs = {'open': True, 'raising': True, 'rows': ['y'], 'heirs': [
                {'hf': 5, 'name': 'Urist, Miller', 'best': 'Miller 3', 'no_demands': False},
                {'hf': 6, 'name': 'Doren, Peasant', 'best': 'no skill', 'no_demands': True}]}
            c.steward._run.side_effect = ['LIAISON_RESULT:' + json.dumps(a) for a in (
                page, dict(page, answer='accept'), heirs, {'open': True, 'raised': 6}, {'open': False})]
            seen = []
            with patch.object(ft, 'idle', return_value=False), \
                    patch('fortress_workaround.choose', side_effect=lambda c, k, s, ways, f: seen.append([w[0] for w in ways]) or (ways[0][0], 'so')):
                said = ft.liaison_step(c, {'save': 's', 'site': 1, 'year': 287, 'tick': 1, 'citizens': 78}, sleep=lambda s: None)
            self.assertEqual(seen, [['accept', 'decline'], ['6', '5']])      # who demands nothing comes first
            self.assertIn('named Doren baron', said)
            self.assertEqual(ft.unfit_for_rank(c.a['skills']), [9, 7])

    def test_furniture_nobody_needs_goes_to_the_caravans(self):
        import fortress_skills as fsk
        c = SimpleNamespace(a={'skills': {'stocks': {'free': {'bed': 309, 'table': 21, 'chest': 90}},
                                          'rooms': {'rooms': {'homes9': {'status': 'furnishing', 'missing': {'Bed': 5}}}}}})
        self.assertEqual(fsk.spare_furniture(c, 78), {'BED': 221, 'BOX': 12})
        self.assertEqual(fsk.spare_furniture(SimpleNamespace(a={}), 78), {})

    def test_counter_offers_are_answered(self):
        text = (ROOT / 'lua' / 'trade_screen.lua').read_text(encoding='utf-8')
        self.assertIn("if p.mode=='counter' then", text)
        self.assertIn('trade.counter_offer', text)
        self.assertIn("step('counter'", (ROOT / 'harness' / 'fortress_skills.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
