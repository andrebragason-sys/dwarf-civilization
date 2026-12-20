import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""The almanac (fortress_almanac): battles gathered from reports, days by kind, names made plain, the charts page's
sections from small readings, the storytellers' facts, and the 3D view's time-lapse (fortress_stack)."""
import json
import tempfile
import unittest
from pathlib import Path

import fortress_almanac as A
import fortress_stack as S


def write(folder, name, data):
    (Path(folder) / name).write_text(json.dumps(data), encoding='utf-8')


class AlmanacTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / 'testfort-progress'
        self.dir.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_battles_are_gathered_and_drained_blood_is_never_told(self):
        reports = [{'id': 1, 'year': 279, 'tick': 1000, 'text': 'The troll strikes the miner in the head!', 'who': [5], 'z': 140},
                   {'id': 2, 'year': 279, 'tick': 1100, 'text': 'The vampire sucks the blood of the miner!', 'who': [5], 'z': 140},
                   {'id': 3, 'year': 279, 'tick': 1200, 'text': 'The troll has been struck down.', 'who': [6], 'z': 140},
                   {'id': 4, 'year': 279, 'tick': 9000, 'text': 'The cat scratches the sage!', 'who': [7], 'z': 141}]
        battles = A.add_reports([], reports)
        self.assertEqual(len(battles), 2)
        self.assertEqual(battles[0]['n'], 2)
        self.assertEqual(battles[0]['who'], [5, 6])
        self.assertEqual(battles[0]['deaths'], 1)
        self.assertFalse(any('blood' in l for b in battles for l in b['lines']))
        self.assertEqual(A.foes_of(battles[0]['lines'], {'miner'}), ['troll'])

    def test_days_by_kind_and_plain_words(self):
        self.assertEqual(A.category('Dig'), 'working the stone')
        self.assertEqual(A.category('StoreItemInStockpile'), 'hauling')
        self.assertEqual(A.category('Sleep'), 'sleeping')
        self.assertEqual(A.category(None), 'idle')
        self.assertEqual(A.plain('near a [quality] tastefully arranged [building]'), 'near a tastefully arranged building')
        self.assertEqual(A.item_name('*iron battle axe*'), 'superior iron battle axe')
        self.assertEqual(A.item_name('XXhazel wood crossbowXX'), 'hazel wood crossbow, decorated')
        self.assertEqual(A.floor_name(151, -129), 'Elevation 22')

    def test_sections_from_small_readings(self):
        write(self.dir, 'saga.json', {'cast': {
            '1': {'id': 1, 'name': 'Urist Ast', 'first_seen': [253, 300000], 'age': 60, 'alive': True,
                  'kin': [{'relation': 'CHILD', 'unit_id': 3}, {'relation': 'SPOUSE', 'unit_id': 2}],
                  'likes': [{'kind': 'LikeMaterial', 'what': 'steel'}]},
            '2': {'id': 2, 'name': 'Bomrek Ast', 'first_seen': [253, 300000], 'age': 58, 'alive': False,
                  'kin': [{'relation': 'CHILD', 'unit_id': 3}], 'likes': [{'kind': 'LikeMaterial', 'what': 'steel'}]},
            '3': {'id': 3, 'name': 'Kib Ast', 'first_seen': [260, 10], 'age': 19, 'alive': True,
                  'kin': [{'relation': 'MOTHER', 'unit_id': 1}]}}})
        write(self.dir, 'survey.json', {'year': 279, 'tick': 100, 'dwarves': 3, 'offset': -129,
                                        'needs': {'BeWithFamily': {'unmet': 2, 'badly': 1, 'dwarves': 3}},
                                        'thoughts': [{'caption': 'after a [quality] meal', 'bad': False, 'dwarves': 2, 'times': 3, 'feeling': 'PLEASURE'}],
                                        'stores': {'crops': {'plump helmets': 40}, 'drink': {'dwarven wine': 90}},
                                        'rooms': [{'kind': 'Bedroom', 'z': 140, 'tiles': 9, 'value': 300, 'engraved': 2, 'owner': 1}],
                                        'health': [{'id': 3, 'ops': [{'job': 'Suture', 'year': 278, 'tick': 5, 'doctor_name': 'Urist Ast'}],
                                                    'lost': ['left eye'], 'wounds': 0}],
                                        'fighters': [{'id': 1, 'notable': [], 'other': [{'race': 'troll', 'count': 2}]}],
                                        'weapons': [], 'hf': {'1': 90}})
        write(self.dir, 'origins.json', {'90': {'site': 'Blowingheat', 'kind': 'Town', 'year': 250}})
        write(self.dir, 'steps.json', {'heat': {'279': {'140': {'3,4': 5}}}, 'days': {'279-0': {'sleeping': 3, 'idle': 1}},
                                       'weather': [{'year': 279, 'tick': 0, 'temp': 10036, 'sky': {'None': 25}},
                                                   {'year': 279, 'tick': 1300, 'temp': 9990, 'sky': {'Snow': 25}}], 'offset': -129})
        page = '<html><head><style></style></head><body><header></header></body></html>'
        out = A.inject(page, self.dir, 'Testfort')
        for sid in ('longings', 'thoughts', 'loves', 'stores', 'rooms', 'infirmary', 'fighters', 'migrants', 'footsteps',
                    'days', 'family', 'weather'):
            self.assertIn('id="%s"' % sid, out, sid)
        self.assertIn('plump helmets', out)
        self.assertIn('Blowingheat', out)
        self.assertIn('Elevation 11', out)
        self.assertEqual(out.count('id="survey-all"'), 1)
        self.assertEqual(A.inject(out, self.dir).count('id="survey-all"'), 1)  # Built again, not twice.
        p = A.person(self.dir, 3)
        self.assertEqual(p['health']['lost'], ['left eye'])
        self.assertEqual(A.person(self.dir, 1)['came_from']['site'], 'Blowingheat')
        facts = A.writer_facts(self.dir)
        self.assertIn('2 of 3 dwarves go without family', facts['what_the_hold_longs_for'])

    def test_time_lapse_keeps_first_and_last_change(self):
        data = {'stamps': [], 'width': 3, 'height': 1, 'levels': {}}
        S.apply_reading(data, [253, 3], [{'z': 5, 'rows': ['#??']}])
        S.apply_reading(data, [254, 0], [{'z': 5, 'rows': ['..?']}])
        l = data['levels']['5']
        self.assertEqual(l['cur'][0][:2], ['.', '.'])
        self.assertEqual([S.age_of(c) for c in l['first'][0][:2]], [0, 1])
        self.assertEqual(S.age_of(l['since'][0][0]), 1)
        self.assertEqual(l['prev'][0][0], '#')
        self.assertEqual(l['cur'][0][2], ' ')
        self.assertEqual(S.unrle(S.rle(''.join(l['first'][0]))), ''.join(l['first'][0]))


if __name__ == '__main__':
    unittest.main()
