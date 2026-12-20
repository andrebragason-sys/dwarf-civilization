import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.237: squads are not given rooms through dfhack.military.updateRoomAssignments (two crashes while saving)."""
import re
import unittest
from pathlib import Path


class RoomApiOffTests(unittest.TestCase):
    def test_the_barracks_call_waits_for_an_explicit_switch(self):
        src = (Path(__file__).resolve().parent.parent / 'lua' / 'defence.lua').read_text(encoding='utf-8')
        for m in re.finditer(r'.*updateRoomAssignments.*', src):
            line = m.group(0)
            if line.strip().startswith('--'):
                continue
            start = src.rfind('if not assigned and p.act', 0, m.start())
            self.assertIn('p.assign_rooms', src[start:m.start()])

    def test_the_harness_never_switches_it_on(self):
        for py in Path(__file__).resolve().parent.parent.glob('fortress_*.py'):
            self.assertNotIn('assign_rooms', py.read_text(encoding='utf-8', errors='replace'), py.name)


if __name__ == '__main__':
    unittest.main()
