import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import fortress_charter as charter
from fortress_story import Saga

YEAR, SEASON = 403200, 100800

SPEECHES = {'expedition_leader': 'The dwarves would rather read than brew now.',
            'militia_commander': 'An iron host would keep the gate for good.',
            'bookkeeper': 'Our libraries hold ninety works and could hold far more.',
            'chief_mason': 'We have dug enough cellars; let us dig libraries instead.'}


class Loop:
    def __init__(self, directory):
        self.directory, self.events = directory, []

    def event(self, kind, **fields):
        self.events.append((kind, fields))


class Client:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps(answer)))


def snapshot(year=261, tick=10, citizens=100, drink=1500, food=1200):
    return {'save': 'r', 'site': 1, 'year': year, 'tick': tick, 'citizens': citizens,
            'supplies': {'DRINK': drink, 'FOOD': food}}


class CharterTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        saga = Saga(self.directory)
        saga.data['charter'] = {'name': 'The Deep Cellar', 'motto': 'No dwarf of this hold shall ever want for a drink.',
                                'favours': 'farm', 'category': 'survival', 'adopted': [255, 0]}
        self.client = Client([])
        self.c = SimpleNamespace(
            loop=Loop(self.directory), saga=saga, a={'skills': {
                'books': {'last': {'works': 95}}, 'defence': {'kit': {'in_iron': 21}},
                'moods': {'last': {'bands': {'content': 6, 'getting_by': 62, 'unhappy': 15, 'miserable': 19}}},
                'stocks': {'track': {'crafts': {'have': 307}}}, 'housing': {'last': {'without': 0}}}},
            steward=SimpleNamespace(model='test', client=lambda timeout=180: self.client))
        patcher = mock.patch('fortress_priorities.checks', return_value={'farm': True})
        patcher.start()
        self.addCleanup(patcher.stop)

    def plans(self, drinks):
        with (self.directory / 'season-plans.jsonl').open('w') as f:
            for i, d in enumerate(drinks):
                f.write(json.dumps({'year': 255 + i // 4, 'season': i % 4, 'grade': {'results': [
                    {'target': 'at least 10 drinks per dwarf', 'actual': d, 'met': d >= 10}]}}) + '\n')

    def test_old_charter_gets_goals_from_its_motto_and_counts_its_kept_seasons(self):
        self.plans([12, 3, 11, 13, 14])
        charter.tend(self.c, snapshot())
        c = self.c.saga.data['charter']
        self.assertEqual(c['goals'][0], {'metric': 'drink_per_dwarf', 'at_least': 10})
        self.assertEqual(c['kept_seasons'], 4)  # Three graded in a row, and this season's turn.
        self.assertIn('at least 10 drinks in store per dwarf', charter.goals_text(c))

    def test_a_broken_season_starts_the_count_again_and_one_turn_counts_once(self):
        self.plans([12])
        charter.tend(self.c, snapshot())
        charter.tend(self.c, snapshot(tick=500))
        self.assertEqual(self.c.saga.data['charter']['kept_seasons'], 2)
        charter.tend(self.c, snapshot(tick=SEASON + 5, drink=500))
        self.assertEqual(self.c.saga.data['charter']['kept_seasons'], 0)

    def test_targets_are_always_ambitious(self):
        values = charter.measure(self.c, snapshot())
        offer = charter.offered(values)
        for key, v in offer.items():
            self.assertGreater(v['target'], v['now'], key)
        self.assertEqual(offer['hall_of_lore']['target'], 150)
        self.assertEqual(offer['contented_hold']['target'], 90)
        self.assertEqual(offer['a_great_people']['target'], 160)

    def test_five_kept_years_bring_a_council_and_a_new_charter(self):
        self.plans([12] * 19)
        self.client.answers = [dict(SPEECHES, ambition='hall_of_lore', name='Hall of a Thousand Books',
                                    motto='Every dwarf shall leave a page behind.', reason='Learning is our strength.')]
        message = charter.tend(self.c, snapshot())
        c = self.c.saga.data['charter']
        self.assertEqual(c['name'], 'The Hall of a Thousand Books')
        self.assertEqual(c['goals'], [{'metric': 'written_works', 'at_least': 150}])
        self.assertEqual(c['by'], 'council')
        self.assertEqual(self.c.saga.data['charters_past'][0]['name'], 'The Deep Cellar')
        self.assertIn('Charter kept', message)
        self.assertIn('charter_renewed', [e[0] for e in self.c.loop.events])
        offered = json.loads(self.client.calls[0]['messages'][1]['content'])['ambitions_offered']
        self.assertIn('hall_of_lore', offered)
        # The new charter is measured from the next season on.
        charter.tend(self.c, snapshot(tick=SEASON + 5))
        self.assertEqual(self.c.saga.data['charter']['kept_seasons'], 0)

    def test_without_an_answer_the_hold_chooses_by_rule(self):
        self.plans([12] * 19)
        self.client.answers = [ValueError('down'), dict(SPEECHES, ambition='nonsense')]
        charter.tend(self.c, snapshot())
        self.assertEqual(self.c.saga.data['charter']['name'], 'The Deep Cellar')
        charter.tend(self.c, snapshot(tick=50))
        charter.tend(self.c, snapshot(tick=60))
        c = self.c.saga.data['charter']
        self.assertEqual(c['by'], 'rule')
        self.assertIn(c['ambition'], charter.AMBITIONS)
        self.assertGreater(c['goals'][0]['at_least'], c['from'])

    def test_an_unknown_measure_neither_keeps_nor_breaks(self):
        self.c.saga.data['charter'] = {'name': 'The Iron Host', 'motto': 'Iron.', 'ambition': 'iron_host',
                                       'goals': [{'metric': 'soldiers_in_iron', 'at_least': 40}], 'kept_seasons': 3}
        self.c.a['skills']['defence'] = {}
        charter.tend(self.c, snapshot())
        self.assertEqual(self.c.saga.data['charter']['kept_seasons'], 3)

    def test_the_charter_drives_the_work(self):
        self.assertEqual(charter.drive(self.c), {})  # No goals yet: nothing pushed.
        charter.tend(self.c, snapshot())
        self.assertEqual(charter.factor(self.c, 'drink'), 1.25)  # The Deep Cellar asks for drink.
        self.assertEqual(charter.factor(self.c, 'paper'), 1.0)
        self.c.saga.data['charter'] = {'name': 'The Iron Host', 'motto': 'x', 'ambition': 'iron_host',
                                       'goals': [{'metric': 'soldiers_in_iron', 'at_least': 40}]}
        self.assertEqual(charter.drive(self.c), {'squads': 1})
        self.assertEqual(charter.drive(SimpleNamespace()), {})


if __name__ == '__main__':
    unittest.main()
