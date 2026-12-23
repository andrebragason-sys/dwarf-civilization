import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path

import fortress_masks as fm

IDS = {'status': 'observed', 'year': 263, 'tick': 1000, 'present': [7, 8],
       'masked': [{'id': 7, 'own': 'Urist Real Name', 'shown': 'Shown Alias', 'citizen': True,
                   'identity': {'kind': 'HidingCurse', 'profession': 'NONE'}},
                  {'id': 8, 'own': 'Spy Own', 'shown': 'Bard Alias', 'citizen': False, 'readable': 'Bard Alias, Bard',
                   'identity': {'kind': 'FalseIdentity', 'profession': 'BARD'}}]}


def fort(tmp):
    d = Path(tmp)
    (d / 'saga.json').write_text(json.dumps({'cast': {'5': {'name': 'Victim', 'death': {'cause': 'DRAIN_BLOOD'}}}}), encoding='utf-8')
    return d


class MasksTest(unittest.TestCase):
    def test_masks_stay_until_the_fort_finds_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = fort(tmp)
            justice = {'status': 'observed', 'year': 263, 'tick': 1000,
                       'crimes': [{'kind': 'Murder', 'criminal': 7, 'accused': -1, 'victim': 5}]}  # The game's secret.
            self.assertEqual(fm.update(d, IDS, justice), [])
            self.assertEqual(fm.revealed(d), {})

    def test_accused_of_a_drained_death_is_a_vampire(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = fort(tmp)
            justice = {'status': 'observed', 'year': 263, 'tick': 2000,
                       'crimes': [{'kind': 'Murder', 'criminal': 7, 'accused': 7, 'victim': 5, 'discovered_year': 263,
                                   'discovered_tick': 1800}]}
            self.assertEqual(fm.update(d, IDS, justice), ['7'])
            row = fm.revealed(d)['7']
            self.assertEqual(row['role'], 'vampire')
            self.assertEqual(fm.known_as(row), 'Urist Real Name, who was known to us as Shown Alias')

    def test_espionage_and_a_dropped_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = fort(tmp)
            fm.update(d, IDS, {'status': 'observed', 'crimes': [{'kind': 'Espionage', 'accused': 8, 'year': 263}]})
            self.assertEqual(fm.revealed(d)['8']['role'], 'agent')
            self.assertIn('the bard', fm.known_as(fm.revealed(d)['8']))
            later = dict(IDS, masked=[IDS['masked'][1]])  # Number 7's false name fell away while here.
            self.assertEqual(fm.update(d, later, None), ['7'])

    def test_a_confession_in_the_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = fort(tmp)
            fm.update(d, IDS, None, [{'kind': 'report', 'year': 263, 'tick': 5, 'text': 'Shown Alias has confessed to being a vampire!'}])
            self.assertEqual(fm.revealed(d)['7']['role'], 'vampire')

    def test_a_report_without_the_nickname_names_them_all_the_same(self):
        """0.100.435 (Hallcages, 287): 'Mebzuth Enorubbul' confessed, and the mask was filed with its nickname."""
        with tempfile.TemporaryDirectory() as tmp:
            d = fort(tmp)
            row = dict(IDS['masked'][0], shown='Shown Alias "Bluevaults"')
            (d / 'history.jsonl').write_text('{}\n' + json.dumps({'event': 'interrogation_report', 'subject': 'Shown Alias',
                                                                  'officer': 'the captain', 'identities': 1, 'confessed_crimes': []}) + '\n')
            self.assertEqual(fm.update(d, dict(IDS, masked=[row]), None), ['7'])
            self.assertEqual(fm.revealed(d)['7']['role'], 'vampire')
            self.assertFalse(fm.named_in({'shown': '"X"', 'own': None}, 'somebody else'))


if __name__ == '__main__':
    unittest.main()
