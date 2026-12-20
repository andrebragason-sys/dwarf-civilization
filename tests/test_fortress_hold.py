import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path

import fortress_hold as hold

Y = hold.YEAR


class HoldPanelTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        cast = {
            '1': {'name': 'Urist Leader', 'profession': 'Mayor', 'alive': True, 'age': 45,
                  'skills': [{'name': 'SITUATIONAL_AWARENESS', 'rating': 20}, {'name': 'PLANT', 'rating': 16}]},
            '2': {'name': 'Tun Kuletgur', 'profession': 'Planter', 'alive': False,
                  'death': {'year': 260, 'tick': 1000, 'cause': 'DRAIN_BLOOD', 'killer': 'Eteb Nishostar, Farmer'}},
            '3': {'name': 'Reg Tobulasiz', 'profession': 'Dwarven Child', 'alive': False,
                  'death': {'year': 260, 'tick': 2000, 'cause': 'BLEED', 'killer': 'Famime "Cradledseals", Goblin Spearman'}},
        }
        beats = [{'n': 1, 'kind': 'artifact', 'year': 260, 'tick': 500, 'text': 'A new artifact appeared: Fatedie ({☼hornblende slab☼}).', 'who': [1]},
                 {'n': 2, 'kind': 'death', 'year': 260, 'tick': 1000, 'text': 'Tun Kuletgur the planter died of drain blood.', 'who': [2]},
                 {'n': 3, 'kind': 'arrival', 'year': 260, 'tick': 1500, 'text': 'Kib joined the fortress.', 'who': []}]
        saga = {'fort_name': 'Test', 'cast': cast, 'beats': beats, 'peak_citizens': 30,
                'artifacts': {'9': {'name_english': 'Fatedie', 'description': '{☼hornblende slab☼}', 'first_seen': [260, 500]}},
                'charter': {'name': 'The Deep Cellar', 'motto': 'No dwarf shall want for a drink.'},
                'prophecy': {'ending': 'thirst', 'year': 280}}
        (self.dir / 'saga.json').write_text(json.dumps(saga), encoding='utf-8')
        progress = {'autonomy': {'lore': {'plan': {'season': 1, 'plan': 'The overseer states that we will dig deep.',
                                                   'targets': {'no_deaths': True},
                                                   'council': {'bookkeeper': 'Ral says that the barrels are low.'}},
                                          'last_grade': {'results': [{'met': True}, {'met': False}]}},
                                 'ladder': {'passed': {'season': 1, 'well': 2}}}}
        (self.dir / 'progress.json').write_text(json.dumps(progress), encoding='utf-8')
        mood = {'year': 260, 'tick': 3000, 'bands': {'content': 10, 'getting_by': 5, 'unhappy': 1, 'miserable': 0},
                'bad_thoughts': [['SameFood', 4]], 'good_thoughts': [['WatchPerform', 9]], 'needs': [['EatGoodMeal', 3]],
                'most_stressed': [{'name': 'Urist Leader "X", Mayor', 'band': 'unhappy'}]}
        (self.dir / 'moods.jsonl').write_text(json.dumps(mood) + '\n', encoding='utf-8')
        (self.dir / 'diary.jsonl').write_text(json.dumps({'year': 260, 'tick': 2500, 'kind': 'dispatch',
                                                          'text': 'Urist Leader spoke at the grave of Reg Tobulasiz.'}) + '\n',
                                              encoding='utf-8')

    def test_all_panels(self):
        page = hold.panels(self.dir, 'test-progress')
        for cls in ('hopes', 'heart', 'shadows', 'watch', 'pride', 'grudges', 'lately'):
            self.assertIn('class="hold %s"' % cls, page)
        self.assertIn('The Deep Cellar', page)
        self.assertIn('1 of 2', page)
        self.assertIn('the same food every day', page)
        self.assertIn('test-progress/live-history.html#cast-1', page)
        self.assertIn('growing plants', page)          # Legendary at growing, not at "situational awareness".
        self.assertNotIn('situational', page)
        self.assertIn('Fatedie (hornblende slab)', page)
        self.assertIn('The goblins:', page)
        self.assertIn('Whatever drains the blood', page)
        self.assertNotIn('Nishostar', page)              # Fair play: never a name for drained blood.


if __name__ == '__main__':
    unittest.main()
