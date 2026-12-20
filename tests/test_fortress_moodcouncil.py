import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_moodcouncil as mc

REAL_ASK = mc.ask  # Other tests replace mc.ask.

LINE = {'citizens': 143, 'bands': {'content': 15, 'getting_by': 87, 'unhappy': 25, 'miserable': 16},
        'needs': [['AcquireObject', 117], ['EatGoodMeal', 111], ['CraftObject', 101], ['BeWithFriends', 92],
                  ['DrinkAlcohol', 84], ['PrayOrMeditate', 74]],
        'bad_thoughts': [['NeedsUnfulfilled', 442], ['JoinConflict', 272], ['MajorInjuries', 148], ['Rest', 132]]}


class FakeLoop:
    def __init__(self, d):
        self.directory = Path(d)
        self.events = []

    def event(self, kind, **kw):
        self.events.append((kind, kw))

    def save(self):
        pass


class MoodCouncilTest(unittest.TestCase):
    def test_troubled(self):
        self.assertTrue(mc.troubled(LINE['bands']))
        self.assertFalse(mc.troubled({'content': 41, 'getting_by': 104, 'unhappy': 10, 'miserable': 4}))
        self.assertTrue(mc.troubled({'content': 10, 'getting_by': 140, 'unhappy': 2, 'miserable': 1}))
        self.assertFalse(mc.troubled({'content': 1, 'getting_by': 3}))  # Too few to judge.

    def test_by_table(self):
        picked = mc.by_table(LINE)
        self.assertEqual(len(picked), 3)
        self.assertIn('crafts', picked)
        self.assertIn('fine_meals', picked)

    def test_scores_count_the_dwarves_for_the_model(self):
        counted = mc.scores(LINE)
        self.assertEqual(counted['crafts'], 117)
        self.assertEqual(set(counted), set(mc.REMEDIES))

    def test_only_the_four_answering_most_are_offered(self):
        seen = []
        class C:
            def chat(self, **kw):
                seen.append(kw)
                return SimpleNamespace(message=SimpleNamespace(content=json.dumps({'remedies': ['crafts'], 'reason': 'r'})))
        c = SimpleNamespace(steward=SimpleNamespace(model='m', client=lambda: C()))
        REAL_ASK(c, LINE)
        offered = json.loads(seen[0]['messages'][1]['content'])['remedies']
        self.assertEqual(len(offered), 4)
        self.assertIn('crafts', offered)
        self.assertEqual(sorted(seen[0]['format']['properties']['remedies']['items']['enum']), sorted(offered))

    def test_the_remedy_answering_most_is_never_left_out(self):
        class C:
            def chat(self, **kw):
                return SimpleNamespace(message=SimpleNamespace(content=json.dumps(
                    {'remedies': ['workshops', 'company', 'fine_meals'], 'reason': 'r'})))
        events = []
        c = SimpleNamespace(steward=SimpleNamespace(model='m', client=lambda: C()),
                            loop=SimpleNamespace(event=lambda k, **kw: events.append((k, kw))))
        line = {'citizens': 113, 'bands': LINE['bands'], 'bad_thoughts': [],
                'needs': [['AcquireObject', 99], ['BeWithFriends', 82], ['EatGoodMeal', 60], ['CraftObject', 58]]}
        remedies = REAL_ASK(c, line)[0]
        self.assertIn('crafts', remedies)
        self.assertNotIn('workshops', remedies)
        self.assertEqual(len(remedies), 3)
        self.assertTrue(any(k == 'mood_council_overruled' for k, _ in events))

    def test_consider_once_a_month_and_pushes(self):
        with tempfile.TemporaryDirectory() as d:
            c = SimpleNamespace(a={}, dry_run=False, loop=FakeLoop(d), steward=None)
            mc.ask = lambda controller, line: (['fine_meals', 'drink', 'rest'], 'They are hungry and hurt.')
            message = mc.consider(c, LINE, 1000)
            self.assertIn('cook more and finer meals', message)
            skills = c.a['skills']
            self.assertEqual(mc.push(skills, 'meals'), 2.0)
            self.assertEqual(mc.push(skills, 'drink'), 1.5)
            self.assertEqual(mc.push(skills, 'paper'), 1.0)
            self.assertEqual(mc.season_override(skills, 'brewers'), 'more')
            self.assertIsNone(mc.season_override(skills, 'focus'))
            self.assertTrue(mc.rest(skills))
            self.assertIsNone(mc.consider(c, LINE, 1000 + mc.MONTH - 1))  # Once a month.
            skills['moodcouncil']['now'] = 1000 + mc.SEASON + 1
            self.assertEqual(mc.push(skills, 'meals'), 1.0)  # A season, then over.
            self.assertFalse(mc.rest(skills))

    def test_table_when_no_model(self):
        with tempfile.TemporaryDirectory() as d:
            c = SimpleNamespace(a={}, dry_run=False, loop=FakeLoop(d), steward=None)
            mc.ask = lambda controller, line: None
            message = mc.consider(c, LINE, 5000)
            self.assertIn('by the needs', message)
            self.assertEqual(c.a['skills']['moodcouncil']['chosen']['by'], 'table')

    def test_rest_is_not_chosen_while_training_is_a_top_need(self):
        line = {'bands': LINE['bands'], 'citizens': 75,
                'needs': [['CraftObject', 52], ['MartialTraining', 49], ['BeWithFriends', 44], ['AcquireObject', 41]],
                'bad_thoughts': [['Rest', 19], ['MajorInjuries', 20], ['Trauma', 18]]}
        self.assertNotIn('rest', mc.by_table(line))                          # The table counts what it worsens.
        self.assertEqual(mc.by_table(line)[0], 'workshops')
        with tempfile.TemporaryDirectory() as d:
            reply = SimpleNamespace(message=SimpleNamespace(content=json.dumps(
                {'remedies': ['company', 'rest', 'crafts'], 'reason': 'x'})))
            client = SimpleNamespace(chat=lambda **kw: reply)
            c = SimpleNamespace(steward=SimpleNamespace(client=lambda: client, model='m'), loop=FakeLoop(d))
            chosen = REAL_ASK(c, line)[0]
            self.assertNotIn('rest', chosen)                                  # Overruled...
            self.assertEqual(chosen[:2], ['company', 'crafts'])
            self.assertEqual(len(chosen), 3)                                  # ...and filled from the table.
            self.assertEqual(c.loop.events[0][0], 'mood_council_overruled')

    def test_season_choice_override(self):
        import fortress_seasoncouncil as sc
        skills = {'moodcouncil': {'now': 10, 'chosen': {'remedies': ['company'], 'until': 10 + mc.SEASON}},
                  'seasoncouncil': {'by': 'council', 'choices': {'focus': 'building'}}}
        self.assertEqual(sc.choice(skills, 'focus'), 'culture')
        skills['moodcouncil']['now'] = 10 + mc.SEASON + 5
        self.assertEqual(sc.choice(skills, 'focus'), 'building')


if __name__ == '__main__':
    unittest.main()
