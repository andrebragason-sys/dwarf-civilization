import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_herd as herd


class Loop:
    def __init__(self, d):
        self.directory, self.events = Path(d), []

    def event(self, kind, **kw):
        self.events.append((kind, kw))

    def save(self):
        pass


class HerdTests(unittest.TestCase):
    def test_grazers_are_led_to_grass(self):
        """0.100.400: Hallcages' horse and alpacas starved, for nobody had ever laid a pasture."""
        import json
        sent = []
        answers = iter([{'grazers': 3, 'unpenned': 3, 'assigned': 3, 'made': 1, 'pens': 0}, {'grazers': 3, 'unpenned': 0, 'assigned': 0, 'made': 0},
                        {'grazers': 2, 'unpenned': 2, 'assigned': 0, 'made': 0, 'no_grass': True}])
        steward = SimpleNamespace(_run=lambda kind, source: sent.append(source) or 'PASTURE_RESULT:' + json.dumps(next(answers)))
        with tempfile.TemporaryDirectory() as d:
            c = SimpleNamespace(a={'skills': {'rooms': {'gate': {'x': 1, 'y': 2, 'z': 47, 'type': 'Hatch'}}}}, loop=Loop(d), steward=steward)
            snap = {'save': 's', 'site': 1}
            self.assertIn('3 grazing animals led out', herd.pasture(c, snap))
            self.assertIsNone(herd.pasture(c, snap))
            self.assertIn('butcher', herd.pasture(c, snap))
        self.assertIn('df.general_ref_building_civzone_assignedst:new()', sent[0])

    def test_surplus_marked_once_a_day_and_told(self):
        calls = []
        real = herd.run
        herd.run = lambda steward, snapshot, act, famine=False, bone_mood=False: calls.append(act) or {
            'kinds': {'PIG': {'adults': 7, 'marked': 0}}, 'marked': [{'id': 1, 'kind': 'PIG', 'male': True}]}
        try:
            with tempfile.TemporaryDirectory() as d:
                c = SimpleNamespace(a={}, dry_run=False, loop=Loop(d), steward=None)
                message = herd.step(c, {'year': 266, 'tick': 1000})
                self.assertEqual(message, 'Herds: 1 pig from the surplus marked for the butcher (six adults of each kind are kept, and no more than 50 dogs).')
                self.assertEqual(calls, [True])
                self.assertIsNone(herd.step(c, {'year': 266, 'tick': 1500}))  # Once a game day.
                self.assertEqual(c.a['skills']['herd']['marked'], [1])
        finally:
            herd.run = real

    def test_the_butcher_is_sent_for_when_a_mood_wants_a_bone(self):
        """0.100.485."""
        asked, events = [], []
        real, herd.run = herd.run, lambda st, sn, act, famine=False, bone_mood=False: asked.append(bone_mood) or {
            'kinds': {}, 'bones': 0, 'for_bones': 'PIG', 'marked': [{'id': 1, 'kind': 'PIG', 'male': True}]}
        try:
            c = SimpleNamespace(a={'skills': {'strangemood': {'seen': {'7': {'short': ['any item (bone)']}}}}}, dry_run=False, steward=None,
                                loop=SimpleNamespace(event=lambda k, **d: events.append(k), save=lambda: None))
            herd.step(c, {'year': 266, 'tick': 1000})
        finally:
            herd.run = real
        self.assertEqual(asked, [True])
        self.assertIn('butchered_for_bones', events)
        import fortress_chains, fortress_strangemood
        for source in (herd.SOURCE, fortress_chains.SOURCE, fortress_strangemood.SOURCE):
            self.assertIn('RAWPART={}', source)

    def test_words(self):
        self.assertEqual(herd.words([{'kind': 'BIRD_TURKEY'}, {'kind': 'PIG'}, {'kind': 'PIG'}]), '2 pig, 1 turkey')


if __name__ == '__main__':
    unittest.main()
