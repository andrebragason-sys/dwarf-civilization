import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.178: district layouts chosen for the dwarves who will use them, by Ollama with their numbers, or by rule."""
import json
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_architect as fa


def group(traits=None, values=None, gods=None, n=10):
    return {'count': n, 'traits': traits or {}, 'values': values or {}, 'gods': gods or [], 'leaders': []}


class ArchitectTests(unittest.TestCase):
    def test_rule_follows_character(self):
        self.assertEqual(fa.by_rule('barracks', group({'BRAVERY': 80, 'VANITY': 70}, {'MARTIAL_PROWESS': 30}))[0], 'heroes')
        self.assertEqual(fa.by_rule('barracks', group({'ANXIETY_PROPENSITY': 85}, {'FAMILY': 20}))[0], 'ready')
        self.assertEqual(fa.by_rule('guilds', group({'GREGARIOUSNESS': 20}, {'TRADITION': 10}))[0], 'cloister')
        self.assertEqual(fa.by_rule('guilds', group({}, {'COMMERCE': 30}))[0], 'square')
        one = [{'n': 90, 'name': 'A'}, {'n': 5, 'name': 'B'}, {'n': 5, 'name': 'C'}]
        many = [{'n': 30, 'name': 'A'}, {'n': 25, 'name': 'B'}, {'n': 25, 'name': 'C'}, {'n': 20, 'name': 'D'}]
        self.assertEqual(fa.by_rule('temple', group(gods=one))[0], 'high')
        self.assertEqual(fa.by_rule('temple', group(gods=many))[0], 'pantheon')

    def test_ollama_gets_the_numbers_and_its_choice_is_kept(self):
        seen = {}

        def chat(**kw):
            seen['payload'] = json.loads(kw['messages'][1]['content'])
            return SimpleNamespace(message=SimpleNamespace(content=json.dumps({'layout': 'cloister', 'reason': 'shy masters'})))
        events = []
        c = SimpleNamespace(a={}, steward=SimpleNamespace(client=lambda: SimpleNamespace(chat=chat), model='m'),
                            loop=SimpleNamespace(event=lambda k, **d: events.append(k), save=lambda: None))
        g = group({'GREGARIOUSNESS': 25, 'ORDERLINESS': 72}, {'COMMERCE': 12}, n=19)
        with mock.patch.object(fa, 'group_of', return_value=g):
            got = fa.choose(c, {'save': 'x', 'site': 1}, 'guilds')
            again = fa.choose(c, {'save': 'x', 'site': 1}, 'guilds')
        self.assertEqual(got['layout'], 'cloister')
        self.assertEqual(got['by'], 'architect')
        self.assertIs(again, got)
        facts = seen['payload']['their_character']
        self.assertEqual(facts['dwarves'], 19)
        self.assertEqual(facts['facets_away_from_ordinary']['GREGARIOUSNESS'], 25)
        self.assertEqual(facts['values_held']['COMMERCE'], 12)
        self.assertEqual(set(seen['payload']['layouts']), {'row', 'square', 'cloister'})
        self.assertEqual(events, ['district_layout_chosen'])

    def test_no_answer_falls_back_to_rule(self):
        def chat(**kw):
            raise RuntimeError('ollama down')
        c = SimpleNamespace(a={}, steward=SimpleNamespace(client=lambda: SimpleNamespace(chat=chat), model='m'),
                            loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        with mock.patch.object(fa, 'group_of', return_value=group({'BRAVERY': 85}, {'MARTIAL_PROWESS': 40})):
            got = fa.choose(c, {'save': 'x', 'site': 1}, 'barracks')
        self.assertEqual((got['layout'], got['by']), ('heroes', 'character'))


if __name__ == '__main__':
    unittest.main()
