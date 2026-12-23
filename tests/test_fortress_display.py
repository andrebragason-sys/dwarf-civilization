"""Treasures on show where a promised hall is too plain (0.100.469)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_display as fd
import fortress_petitions as fp
import fortress_quarter as fq


class Display(unittest.TestCase):
    def test_told_when_something_is_shown(self):
        out = ['DISPLAY_RESULT:{"placed": [{"what": "Usallek", "value": 12600, "on": "pedestal"}], "poor": []}', 'DISPLAY_RESULT:{"placed": {}, "poor": {}}']
        events = []
        c = SimpleNamespace(a={'skills': {}}, steward=SimpleNamespace(_run=lambda *a: out.pop(0)),
                            loop=SimpleNamespace(event=lambda k, **d: events.append(k), save=lambda: None))
        with mock.patch.object(fd, 'idle', return_value=False):
            self.assertIn('Usallek', fd.step(c, {'year': 1, 'tick': 1300, 'save': 's', 'site': 1}))
            self.assertIsNone(fd.step(c, {'year': 1, 'tick': 3000, 'save': 's', 'site': 1}))
        self.assertEqual(events, ['treasure_shown'])

    def test_nothing_in_use_is_taken(self):
        for part in ('f.owned', 'getHolderUnit(i) then return false', 'BOOK=true,BIN=true', "t=='Door'"):
            self.assertIn(part, fd.SOURCE)

    def test_the_seventh_promise_has_a_hall(self):
        self.assertGreaterEqual(len(fq.GRANTED), 40)     # as many as are needed (the owner, 2026-12-23 11:42)
        self.assertTrue(all(n in fq.WANTS for n in fq.GRANTED))

    def test_a_guild_whose_hall_stands_needs_no_council(self):
        ctx = {'known_agents': [], 'threat': False, 'citizens': 100}
        self.assertEqual(fp.hard_rule({'kind': 'Location', 'hall_stands': True}, ctx, 0)[0], 'accept')
        self.assertIsNone(fp.hard_rule({'kind': 'Location', 'hall_stands': False}, ctx, 0))


if __name__ == '__main__':
    unittest.main()
