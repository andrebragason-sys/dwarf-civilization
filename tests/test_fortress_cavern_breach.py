import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import types
import unittest
from pathlib import Path
from unittest import mock

import fortress_trapped as ft

SRC = (Path(__file__).resolve().parent.parent / 'lua' / 'cavern_breach.lua').read_text(encoding='utf-8')


class CavernBreachTest(unittest.TestCase):
    def test_the_lua_walls_entries_and_waits_for_citizens(self):
        self.assertIn('a citizen is in the cavern', SRC)
        self.assertIn('constructBuilding', SRC)
        self.assertIn('f.feature_global', SRC)

    def test_seal_breaches_reports_walls(self):
        class Steward:
            def _run(self, kind, code):
                return 'CAVERN_BREACH_RESULT:{"status": "open", "walled": 2, "breaches": []}'
        events = []
        c = types.SimpleNamespace(a={'skills': {'quarry': {'plan': {'start': {'x': 1, 'y': 2, 'z': 3}}}}}, steward=Steward(),
                                  loop=types.SimpleNamespace(event=lambda n, **k: events.append(n)))
        with mock.patch('fortress_deep.CAVERN_SHUT', True):  # 0.100.285: only while the cavern is shut
            note = ft.seal_breaches(c, {'save': 's', 'site': 1}, {})
        self.assertIn('2 walls ordered', note)
        self.assertEqual(events, ['cavern_breach_walled'])
        with mock.patch('fortress_deep.CAVERN_SHUT', False):
            self.assertIsNone(ft.seal_breaches(c, {'save': 's', 'site': 1}, {}))


if __name__ == '__main__':
    unittest.main()
