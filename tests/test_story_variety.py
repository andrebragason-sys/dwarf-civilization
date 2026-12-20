import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_desk as fd
from fortress_grave import public
from fortress_lore import mourners


class VarietyTest(unittest.TestCase):
    def test_plain_words_and_no_secret_titles(self):
        self.assertEqual(public('Fath died of suffocate. Duli, Human Poet necromancer came. Zuglar the hunter.'),
                         'Fath suffocated. Duli, Human Poet came. Zuglar the hunter.')

    def test_worn_phrases_are_listed_and_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / 'story-queue' / 'archive').mkdir(parents=True)
            rows = [{'text': 'The squads were too unhappy to drill again today.', 'year': 264, 'tick': i} for i in range(4)]
            (d / 'diary.jsonl').write_text('\n'.join(json.dumps(r) for r in rows), encoding='utf-8')
            (d / 'saga.json').write_text(json.dumps({'cast': {}, 'stock_log': [{'year': 264, 'tick': 0, 'citizens': 51}, {'year': 264, 'tick': 5, 'citizens': 50}]}))
            record = {'id': 'entry-x', 'kind': 'entry', 'facts': {'events_since_last_entry': ['A mug was made.']}}
            facts = fd.enrich(record, d)['facts']
            self.assertTrue(any('too unhappy to drill' in p for p in facts['phrases_to_avoid']['phrases']))
            self.assertIn('leave it out', facts['about_the_head_count'])
            problems = fd.check(record, 'The squads were too unhappy to drill.', d, earlier=[])
            self.assertTrue(any('worn out' in p for p in problems))

    def test_the_closest_mourns(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            cast = {'1': {'name': 'Dead One', 'death': {'year': 264}},
                    '2': {'name': 'Spouse', 'alive': True, 'age': 50, 'kin': [{'unit_id': 1, 'relation': 'SPOUSE'}]},
                    '3': {'name': 'Friend', 'alive': True, 'age': 40, 'kin': []}}
            (d / 'people.json').write_text(json.dumps({'people': {'3': {'friends': [{'unit_id': 1, 'love': 100}]}}}))
            saga = SimpleNamespace(data={'cast': cast})
            self.assertEqual(mourners(d, saga, '1'), [('2', 'spouse'), ('3', 'close friend')])


if __name__ == '__main__':
    unittest.main()
