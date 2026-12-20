import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from types import SimpleNamespace

import fortress_cleanup as fc


class Loop:
    def __init__(self):
        self.events = []

    def event(self, kind, **kw):
        self.events.append((kind, kw))

    def save(self):
        pass


class CleanupTests(unittest.TestCase):
    def test_daily_and_dead_units_monthly(self):
        calls = []
        real = fc.run
        fc.run = lambda steward, snapshot, act, months: calls.append(months) or (
            {'dead_units': 12, 'bodies_gone': 3, 'smoke_aged': 0} if months >= 1 else {'bodies_gone': 0})
        try:
            c = SimpleNamespace(a={}, loop=Loop(), steward=None, dry_run=False)
            snap = lambda t: {'year': 269, 'tick': t, 'save': 's', 'site': 1}
            said = fc.step(c, snap(1000))
            self.assertIn('struck from the rolls', said)
            self.assertIsNone(fc.step(c, snap(1500)))          # Not a day later yet.
            fc.step(c, snap(2300))
            self.assertEqual(calls, [1, 0])                    # The dead-units pass waits a month.
        finally:
            fc.run = real

    def test_lua_spares_dwarves_and_coffins(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parent.parent / 'lua' / 'cleanup.lua').read_text(encoding='utf-8')
        self.assertIn('if i.race==DWARF then return end', source)
        self.assertIn('i.flags.in_building', source)
        self.assertIn("fix/dead-units','--active'", source)

    def test_lua_lifts_the_specialist_lock(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parent.parent / 'lua' / 'cleanup.lua').read_text(encoding='utf-8')
        self.assertIn('u.flags4.only_do_assigned_jobs=false', source)
        self.assertIn('dfhack.units.isCitizen(u)', source)


if __name__ == '__main__':
    unittest.main()
