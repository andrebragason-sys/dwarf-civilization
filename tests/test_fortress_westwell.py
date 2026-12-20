import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from unittest import mock
from types import SimpleNamespace

import fortress_westwell as ww


class Loop:
    def __init__(self):
        self.events = []

    def event(self, kind, **kw):
        self.events.append((kind, kw))

    def save(self):
        pass


class WestWellTests(unittest.TestCase):
    def setUp(self):  # 0.100.98: these are Phantomstandard's own.
        p = mock.patch('fortress_rules.fort_name', return_value='Phantomstandard')
        p.start()
        self.addCleanup(p.stop)

    def test_phases_in_the_owners_order(self):
        self.assertEqual(ww.PHASES[2:5], ['aq_49', 'aq_50', 'aq_51'])     # Far line, middle, near.
        self.assertLess(ww.PHASES.index('stair_down'), ww.PHASES.index('deep_49'))
        self.assertLess(ww.PHASES.index('wells'), ww.PHASES.index('smooth'))

    def test_advances_only_when_done(self):
        seen = []
        real = ww.run
        answers = iter([{'done': False}, {'done': True, 'water': 0}])
        ww.run = lambda steward, snapshot, phase, act, started=False: seen.append(phase) or next(answers)
        try:
            c = SimpleNamespace(a={}, loop=Loop(), steward=None, dry_run=False)
            snap = lambda t: {'year': 269, 'tick': t, 'save': 's', 'site': ww.PHANTOMSTANDARD_SITE}
            self.assertIsNone(ww.step(c, snap(1000)))
            said = ww.step(c, snap(1500))
            self.assertIn('next, the dry chamber', said)
            self.assertEqual(c.a['skills']['westwell']['phase'], 'dry')
        finally:
            ww.run = real


if __name__ == '__main__':
    unittest.main()
