import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JL = (ROOT / 'lua' / 'justice.lua').read_text(encoding='utf-8')
JP = (ROOT / 'harness' / 'fortress_justice.py').read_text(encoding='utf-8')


class JailKeepZoneTest(unittest.TestCase):
    """0.100.279: the district jail's zone is not retired as the old jail."""

    def test_room_zones_passed(self):
        part = JP.split('0.100.279', 1)[1]
        self.assertIn("payload['keep_zones']", part)
        self.assertIn("n != 'civic_jail'", part)

    def test_lua_keeps_them(self):
        self.assertIn('not keep[z.id] and not held_in(z)', JL)


if __name__ == '__main__':
    unittest.main()
