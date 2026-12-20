import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import types
import unittest
from pathlib import Path
from unittest import mock

import fortress_skills as fs
import fortress_threat as ft

DEF = (Path(__file__).resolve().parent.parent / 'lua' / 'defence.lua').read_text(encoding='utf-8')


class StrengthFightsTest(unittest.TestCase):
    def test_more_squads_with_more_dwarves(self):
        self.assertEqual(fs.squad_count(187), 5)
        self.assertEqual(fs.squad_count(300), 9)
        self.assertEqual(fs.volunteer_squads(240), 6)
        self.assertNotIn('math.min(6', DEF)
        self.assertNotIn('math.min(4,tonumber(p.volunteers)', DEF)

    def test_stances_follow_strength(self):
        self.assertEqual(ft.offered({'ready': 40, 'threat_count': 30}), ['fight'])
        self.assertEqual(ft.offered({'ready': 20, 'threat_count': 30}), ['fight', 'fight_if_strong'])
        self.assertEqual(ft.offered({'ready': 5, 'threat_count': 30}), ft.STANCES)

    def test_a_strong_fort_fights_without_asking(self):
        c = types.SimpleNamespace(a={'skills': {}}, events=[], steward=None, dry_run=True)
        c.loop = types.SimpleNamespace(event=lambda name, **kw: c.events.append(name))
        with mock.patch('fortress_threat.ask', side_effect=AssertionError('asked')):
            self.assertEqual(ft.decide(c, {}, {'ready': 46, 'threat_count': 24}), 'fight')
        self.assertEqual(c.a['skills']['defence']['threat_answer']['by'], 'strength')


if __name__ == '__main__':
    unittest.main()
