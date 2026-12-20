import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""The Moot (0.100.44): the fort's own dwarves in council, by post or by skill at their work."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_charter as charter
import fortress_lore as lore
import fortress_moodcouncil as mc
import fortress_moot as moot

ASK = mc.ask  # Other tests replace mc.ask while they run.

RAW = [
    {'seat': 'leader', 'by': 'post', 'title': 'mayor', 'name': 'Doren Konosdaros', 'profession': 'mayor', 'age': 107,
     'skills': [{'name': 'CONSOLE', 'rating': 32}], 'facets': [{'name': 'GREED', 'value': 96}, {'name': 'BRAVERY', 'value': 8}],
     'values': [{'name': 'TRANQUILITY', 'strength': 50}, {'name': 'SACRIFICE', 'strength': -48}],
     'unmet': ['DrinkAlcohol'], 'felt': [{'emotion': 'EMPATHY', 'thought': 'ReceivedComplaint', 'strength': 100}],
     'stress': -37540, 'soldier': False},
    {'seat': 'militia', 'by': 'post', 'title': 'militia commander', 'name': 'Sibrek Ruldodok', 'profession': 'militia commander',
     'skills': [], 'facets': [], 'values': [], 'unmet': ['Fight'], 'felt': [], 'stress': 36025, 'soldier': True},
    {'seat': 'mason', 'by': 'skill', 'name': 'Zon Iladil', 'profession': 'Stoneworker',
     'skills': [{'name': 'MASONRY', 'rating': 9}], 'facets': [{'name': 'ANGER_PROPENSITY', 'value': 79}], 'values': [],
     'unmet': [], 'felt': [], 'stress': 95000, 'soldier': False, 'doing': 'Construct wall'},
]
MEMBERS = [moot.member(r) for r in RAW]
SAID = {'leader': 'I have heard too many complaints about the drink this season.',
        'militia': 'My soldiers want a real fight, not more drills in the barracks.',
        'mason': 'Give me stone and I will wall the shaft before the water finds us.'}


class Loop:
    def __init__(self, d):
        self.directory = Path(d)
        self.events = []

    def event(self, kind, **kw):
        self.events.append((kind, kw))

    def save(self):
        pass


class Client:
    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps(self.answer)))


class MootTest(unittest.TestCase):
    def test_a_member_is_told_what_their_sheet_shows_in_words(self):
        m = MEMBERS[0]
        self.assertEqual((m['name'], m['post'], m['seated_by']), ('Doren Konosdaros', 'mayor', 'holds the post'))
        self.assertEqual(m['best_skills'], ['console (legendary)'])
        self.assertEqual(m['character'], ['extremely high greed', 'extremely low bravery'])
        self.assertEqual(m['values'], ['holds tranquility above all', 'scorns sacrifice'])
        self.assertEqual(m['feelings_lately'], ['empathy: received complaint'])
        self.assertEqual(m['stress'], 'content')
        self.assertEqual(MEMBERS[2]['post'], 'master of stone')  # Seated by skill: the seat's own title.
        self.assertEqual(MEMBERS[2]['stress'], 'miserable')

    def test_every_member_must_speak_and_three_priorities_be_named(self):
        self.assertEqual(moot.clean_speeches(MEMBERS, SAID), SAID)
        self.assertIsNone(moot.clean_speeches(MEMBERS, dict(SAID, mason='Zon Iladil')))  # A name is not a speech.
        named = moot.clean_speeches(MEMBERS, dict(SAID, leader='Doren Konosdaros: ' + SAID['leader']))
        self.assertEqual(named['leader'], SAID['leader'])  # The name is not part of the speech.
        self.assertEqual(lore.plan_words('Arm the squads. Keep every hall properly ventilated.'), 'Arm the squads.')
        self.assertNotIn('plan_was', lore.last_reckoning({'last_grade': {'season': 'spring', 'grade': 'B',
                                                                         'plan_was': 'Dig.', 'results': []}}) or {})
        self.assertEqual(moot.clean_priorities(['drink', 'safety', 'drink', 'digging']), ['drink', 'safety', 'digging'])
        self.assertIsNone(moot.clean_priorities(['drink', 'drink', 'nonsense']))

    def test_the_moot_meets_and_later_councils_are_told_its_priorities(self):
        answer = {'speeches': SAID, 'priorities': ['drink', 'safety', 'digging'], 'plan': 'Brew first, then wall the shaft.',
                  'targets': {'drink_per_dwarf': 15, 'food_per_dwarf': 5, 'no_deaths': True, 'steps_to_finish': []}}
        client = Client(answer)
        c = SimpleNamespace(steward=SimpleNamespace(model='m', client=lambda: client))
        record = lore.hold_moot(c, {'officers': {'x': 'y'}, 'citizens': 64}, MEMBERS)
        sent = json.loads(client.calls[0]['messages'][1]['content'])
        self.assertNotIn('officers', sent)
        self.assertEqual([m['name'] for m in sent['members']], [m['name'] for m in MEMBERS])
        self.assertEqual(client.calls[0]['format']['properties']['speeches']['required'], ['leader', 'militia', 'mason'])
        self.assertEqual(record['priorities'], ['drink', 'safety', 'digging'])
        self.assertEqual(record['moot'][2], {'seat': 'mason', 'name': 'Zon Iladil', 'post': 'master of stone', 'said': SAID['mason']})
        told = moot.told(record)
        self.assertEqual([p['priority'] for p in told['the_moots_priorities']], ['drink', 'safety', 'digging'])
        self.assertTrue(told['the_moot_said'][0].startswith('Doren Konosdaros (mayor): '))
        self.assertEqual(moot.voices(record)[1], ('Sibrek Ruldodok, militia commander', SAID['militia']))
        self.assertEqual(moot.voices({'council': {'chief_mason': 'Dig.'}}), [('Chief mason', 'Dig.')])

    def test_a_moot_where_someone_is_silent_is_not_held(self):
        answer = {'speeches': dict(SAID, militia=''), 'priorities': ['drink', 'safety', 'digging'], 'plan': 'Brew.',
                  'targets': {'drink_per_dwarf': 15, 'food_per_dwarf': 5, 'no_deaths': True, 'steps_to_finish': []}}
        c = SimpleNamespace(steward=SimpleNamespace(model='m', client=lambda: Client(answer)))
        with self.assertRaises(ValueError):
            lore.hold_moot(c, {}, MEMBERS)

    def test_the_moot_sits_on_the_moods_and_its_words_are_kept(self):
        answer = {'speeches': SAID, 'remedies': ['drink', 'fine_meals'], 'reason': 'They are thirsty.'}
        client = Client(answer)
        with tempfile.TemporaryDirectory() as d:
            c = SimpleNamespace(a={}, loop=Loop(d), steward=SimpleNamespace(model='m', client=lambda: client))
            remedies, reason, speeches = ASK(c, {'needs': [['DrinkAlcohol', 30]], 'bad_thoughts': []}, MEMBERS,
                                                {'the_moots_priorities': [{'priority': 'drink'}]})
        self.assertEqual(remedies, ['drink', 'fine_meals'])
        self.assertEqual([s['name'] for s in speeches], ['Doren Konosdaros', 'Sibrek Ruldodok', 'Zon Iladil'])
        sent = json.loads(client.calls[0]['messages'][1]['content'])
        self.assertEqual(len(sent['members']), 3)
        self.assertIn('the_moots_priorities', sent)
        self.assertIn('Moot', client.calls[0]['messages'][0]['content'])

    def test_without_a_moot_the_mood_council_asks_as_before(self):
        client = Client({'remedies': ['drink'], 'reason': 'Thirst.'})
        with tempfile.TemporaryDirectory() as d:
            c = SimpleNamespace(a={}, loop=Loop(d), steward=SimpleNamespace(model='m', client=lambda: client))
            self.assertEqual(ASK(c, {'needs': [], 'bad_thoughts': []}), (['drink'], 'Thirst.', None))
        self.assertNotIn('speeches', client.calls[0]['format']['properties'])

    def test_members_speak_before_anything_is_decided(self):
        # The model writes the fields in order: speeches after a decision only echo it (0.100.45).
        self.assertEqual(list(lore.moot_schema(MEMBERS)['properties'])[0], 'speeches')
        client = Client({'speeches': SAID, 'remedies': ['drink'], 'reason': 'Thirst.'})
        with tempfile.TemporaryDirectory() as d:
            c = SimpleNamespace(a={}, loop=Loop(d), steward=SimpleNamespace(model='m', client=lambda: client))
            ASK(c, {'needs': [], 'bad_thoughts': []}, MEMBERS)
        self.assertEqual(list(client.calls[0]['format']['properties'])[0], 'speeches')
        self.assertIn('never names or reads out a remedy', client.calls[0]['messages'][0]['content'])

    def test_the_moot_chooses_the_next_charter(self):
        answer = {'speeches': SAID, 'ambition': 'a_great_people', 'name': 'The Crowded Halls',
                  'motto': 'Let every hall be full of our kin.', 'reason': 'We are few after the beast.'}
        client = Client(answer)
        real = moot.seat
        moot.seat = lambda controller, snapshot: MEMBERS
        try:
            with tempfile.TemporaryDirectory() as d:
                c = SimpleNamespace(a={}, loop=Loop(d), saga=SimpleNamespace(data={}),
                                    steward=SimpleNamespace(model='m', client=lambda: client, _run=None))
                choice = charter.deliberate(c, {'year': 266, 'tick': 0},
                                            {'name': 'The Deep Cellar', 'motto': 'Drink.', 'goals': []},
                                            {'citizens': 64}, {'a_great_people': {'goal': '80 citizens', 'now': 64}})
        finally:
            moot.seat = real
        self.assertEqual(choice['by'], 'moot')
        self.assertEqual(choice['moot'][0]['name'], 'Doren Konosdaros')
        self.assertEqual(list(client.calls[0]['format']['properties'])[0], 'speeches')
        self.assertIn('Moot', client.calls[0]['messages'][0]['content'])

    def test_the_found_out_do_not_sit_in_the_moot(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'revelations.json').write_text(json.dumps({'revealed': {
                '4838': {'role': 'vampire', 'shown': 'Doren Konosdaros'}, '17': {'role': 'impostor'}}}), encoding='utf-8')
            self.assertEqual(moot.unmasked(d), [4838])
            self.assertEqual(moot.unmasked(Path(d) / 'nowhere'), [])


if __name__ == '__main__':
    unittest.main()
