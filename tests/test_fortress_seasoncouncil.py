import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_seasoncouncil as sc
import fortress_threat as ft


def skills_with(**leanings):
    base = {k: 50 for k in sc.LEANINGS}
    base.update(leanings)
    return {'character': {'profile': {'leanings': base, 'favourites': {}}}}


class SeasonCouncilTests(unittest.TestCase):
    def test_the_character_answers_when_the_model_does_not(self):
        s = skills_with(company=95)
        self.assertTrue(sc.valid(sc.from_character(s)))
        self.assertEqual(sc.from_character(s)['focus'], 'culture')
        self.assertEqual(sc.choice(s, 'visitors'), 'full')
        self.assertIsNone(sc.choice(s, 'trade_goods'))  # The character already scales stocks elsewhere.

    def test_council_answers_take_effect_and_drift_is_bounded(self):
        s = skills_with(arms=90)
        answer = dict(sc.from_character(s), focus='military', crews=2, shift_leaning='arms', shift_by=10, reason='x')
        original = sc.ask
        sc.ask = lambda c, payload: dict(answer)
        try:
            with tempfile.TemporaryDirectory() as d:
                loop = SimpleNamespace(directory=Path(d), events=[], save=lambda: None)
                loop.event = lambda k, **data: loop.events.append(k)
                c = SimpleNamespace(a={'skills': s}, dry_run=False, loop=loop)
                for season in range(3):
                    sc.step(c, {'year': 260, 'tick': season * sc.SEASON + 10, 'citizens': 100})
                self.assertEqual(sc.choice(s, 'crews'), 2)
                self.assertEqual(s['seasoncouncil']['drift']['arms'], 20)  # Bounded at 20.
        finally:
            sc.ask = original


class ThreatTests(unittest.TestCase):
    def test_martial_hold_fights_without_an_answer(self):
        state = {'status': 'under_threat', 'threat_count': 10, 'ready': 6}
        self.assertEqual(ft.fallback(skills_with(arms=90), state)[0], 'fight')
        self.assertEqual(ft.fallback(skills_with(arms=40), state)[0], 'fight_if_strong')

    def test_asked_once_per_threat_unless_it_grows(self):
        memory = {}
        state = {'status': 'under_threat', 'threat_count': 10, 'inside': False}
        self.assertTrue(ft.needs_answer(memory, state))
        memory['threat_answer'] = {'threats': 10}
        self.assertFalse(ft.needs_answer(memory, state))
        self.assertTrue(ft.needs_answer(memory, dict(state, threat_count=15)))
        self.assertFalse(ft.needs_answer({}, dict(state, inside=True)))  # Inside: always fought, not asked.

    def test_the_game_is_paused_while_asking(self):
        calls = []
        steward = SimpleNamespace(_run=lambda kind, code: calls.append(code) or '')
        skills = skills_with()
        loop = SimpleNamespace(events=[], event=lambda k, **d: None)
        c = SimpleNamespace(a={'skills': skills}, steward=steward, dry_run=False, loop=loop)
        original = ft.ask
        ft.ask = lambda controller, payload, stances=None: {'stance': 'hold_inside', 'reason': 'Too many.'}
        try:
            stance = ft.decide(c, {'citizens': 100}, {'status': 'under_threat', 'threat_count': 24, 'ready': 5})  # weak: all stances open (0.100.254)
        finally:
            ft.ask = original
        self.assertEqual(stance, 'hold_inside')
        self.assertIn('pause_state=true', calls[0])
        self.assertIn('pause_state=false', calls[-1])
        self.assertTrue(skills['defence']['threat_answer']['paused'])


if __name__ == '__main__':
    unittest.main()
