import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_institutions as fi


class FakeLoop:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.events = []

    def event(self, kind, **data):
        self.events.append((kind, data))

    def save(self):
        pass


STATE = {'caps': {'before': {'population': 300}, 'now': {'population': 1000}},
         'residents': {'total': 2, 'by_reason': {'entertain_people': 2}},
         'petitions': [{'id': 1, 'kind': 'residency', 'reason': 'entertain_people'}],
         'positions': [{'code': 'SHERIFF', 'filled': 0}, {'code': 'MAYOR', 'filled': 1}],
         'locations': [{'type': 'INN_TAVERN', 'staff': []}], 'justice': {'chains': 0, 'cages': 0}, 'zones': {}}


class InstitutionTests(unittest.TestCase):
    def test_share_stays_within_the_owners_range(self):
        self.assertEqual(fi.visitor_share({}), 0.10)
        self.assertEqual(fi.visitor_share({'council': {'visitor_share_change': 0.05}}), 0.15)
        self.assertEqual(fi.visitor_share({'council': {'visitor_share_change': -0.2}}), 0.05)

    def test_room_counts_living_performers_and_slayers(self):
        self.assertEqual(fi.visitor_room({}, STATE, 130), 11)
        self.assertEqual(fi.visitor_room({'council': {'visitor_share_change': -0.05}}, STATE, 40), 0)

    def test_gaps_in_words(self):
        missing = fi.gaps(STATE)
        self.assertIn('no sheriff', missing)
        self.assertIn('no jail', missing)
        self.assertIn('1 halls without staff', missing)
        self.assertIn('1 petitions unanswered', missing)
        self.assertIn('no refuse dump', missing)

    def test_valid_council_answer(self):
        good = {'order': list(fi.PROJECTS), 'visitor_share_change': 0.025, 'reason': 'x'}
        self.assertTrue(fi.valid(good))
        self.assertFalse(fi.valid(dict(good, visitor_share_change=0.3)))
        self.assertFalse(fi.valid(dict(good, order=['justice'])))

    def test_step_sets_cap_and_holds_council_once_a_season(self):
        original_read, original_ask = fi.read, fi.ask_council
        fi.read = lambda steward, snapshot, act: json.loads(json.dumps(STATE))
        asked = []
        fi.ask_council = lambda c, facts: asked.append(facts) or {
            'order': list(reversed(list(fi.PROJECTS))), 'visitor_share_change': 0.05, 'reason': 'Music lifts them.'}
        try:
            with tempfile.TemporaryDirectory() as d:
                c = SimpleNamespace(a={}, dry_run=False, loop=FakeLoop(d), steward=None)
                snap = {'year': 260, 'tick': 1200, 'save': 's', 'site': 1, 'citizens': 130}
                message = fi.step(c, snap)
                self.assertIn('population cap is 1000', message)
                self.assertIn('up to 15%', message)
                self.assertEqual(len(asked), 1)
                fi.step(c, dict(snap, tick=2500))
                self.assertEqual(len(asked), 1)  # Same season.
                self.assertEqual(c.a['skills']['institutions']['visitor_room'], 17)
        finally:
            fi.read, fi.ask_council = original_read, original_ask


if __name__ == '__main__':
    unittest.main()
