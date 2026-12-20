import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path

import fortress_desk as fd


def fort(tmp):
    d = Path(tmp)
    (d / 'story-queue' / 'archive').mkdir(parents=True)
    (d / 'saga.json').write_text(json.dumps({'cast': {
        '1': {'id': 1, 'name': 'Urist Lokum', 'sex': 'female', 'alive': True, 'profession': 'mayor',
              'traits': [{'name': 'GREED', 'value': 90}], 'kin': [], 'feelings': []},
        '2': {'id': 2, 'name': 'Bomrek Ezum', 'sex': None, 'alive': True, 'profession': 'miner'}},
        'beats': [{'year': 263, 'tick': 10, 'kind': 'death', 'who': [1], 'text': 'Urist Lokum mourned.'}]}), encoding='utf-8')
    (d / 'diary.jsonl').write_text(json.dumps({'date': '1 Granite, year 262', 'kind': 'entry',
                                               'text': 'Urist Lokum counted the casks twice.'}) + '\n', encoding='utf-8')
    (d / 'scenes.json').write_text(json.dumps({'places': {'dining': {'label': 'the dining hall', 'date': '2 Slate, year 263',
        'reading': {'buildings': {'Table': 3, 'Chair': 4}, 'dwarves': [{'name': 'Urist Lokum', 'band': 'content',
                    'feeling': {'emotion': 'Bliss', 'about': 'DiningQuality'}}]}}}}), encoding='utf-8')
    return d


RECORD = {'id': 'entry-1', 'kind': 'entry', 'facts': {
    'date': '3 Slate, year 263', 'the_overseer': {'name': 'Urist Lokum the mayor', 'sex': 'female'},
    'events_since_last_entry': ['3 Slate, year 263: Snatcher! Protect the children!',
                                '4 Slate, year 263: Snatcher! Protect the children!', 'Three dwarves arrived.']}}


class DeskTest(unittest.TestCase):
    def test_enrich(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = fd.enrich(RECORD, fort(tmp))
            events = r['facts']['events_since_last_entry']
            self.assertEqual(len(events), 2)
            self.assertIn('2 times', events[0])
            self.assertIn('the dining hall', r['facts']['the_hold_as_it_looks'])
            self.assertIn('bliss at the quality of the dining hall', r['facts']['the_hold_as_it_looks']['the dining hall'])
            self.assertEqual(r['facts']['the_story_so_far'][0]['who'], 'Urist Lokum')

    def test_council_for_the_year(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = fd.enrich({'id': 'year-263', 'kind': 'year', 'facts': {'year': 263}}, fort(tmp))
            self.assertEqual(r['facts']['the_council'][0]['position'], 'mayor')
            self.assertIn('minutes', r['brief'].lower())

    def test_check_passes_a_faithful_story(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = 'Urist Lokum heard the cry twice: "Snatcher! Protect the children!" She counted three new faces on 3 Slate.'
            self.assertEqual(fd.check(RECORD, text, fort(tmp), earlier=[]), [])

    def test_check_catches_what_is_not_there(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = ('Urist Lokum walked the battlements on 9 Slate with Kogan Tirist. He said forty goblins waited. '
                    'Bomrek Ezum said she was tired.')
            problems = ' | '.join(fd.check(RECORD, text, fort(tmp), earlier=[]))
            for word in ('Kogan', 'forty', '9 Slate', 'battlement', 'Urist Lokum is female', "Bomrek Ezum's sex is not given"):
                self.assertIn(word, problems)

    def test_check_catches_copying(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = 'The casks stood in a row like soldiers waiting for a war that never came.'
            text = 'Urist Lokum said the casks stood in a row like soldiers waiting for a war that never came.'
            self.assertTrue(any('word for word' in p for p in fd.check(RECORD, text, fort(tmp), earlier=[old])))

    def test_mend_cuts_only_the_bad_sentence(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = 'Urist Lokum counted the casks. Kogan Tirist helped her.'
            self.assertEqual(fd.mend(RECORD, text, fort(tmp)), 'Urist Lokum counted the casks.')

    def test_numbers_in_words(self):
        self.assertEqual([v for _, v in fd.numbers_in('one hundred and forty, sixty-three, twenty nine')], [140, 63, 29])


if __name__ == '__main__':
    unittest.main()
