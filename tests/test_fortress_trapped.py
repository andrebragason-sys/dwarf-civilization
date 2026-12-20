import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_trapped as ft

SNAP = {'save': 'x', 'site': 1, 'year': 262, 'tick': 1000}


class TrappedTests(unittest.TestCase):
    def test_a_trapped_dwarf_is_told_and_freed(self):
        events = []
        c = SimpleNamespace(a={'skills': {}}, steward=None,
                            loop=SimpleNamespace(event=lambda k, **d: events.append(k), save=lambda: None))
        got = {'trapped': [{'name': 'Etur Stelidûrith "Washedlabors", Miner', 'pos': {'x': 119, 'y': 33, 'z': 132},
                            'wall': {'x': 119, 'y': 34, 'z': 132}}], 'opened': [{'x': 119, 'y': 34, 'z': 132}]}
        with mock.patch.object(ft, 'idle', return_value=False), mock.patch.object(ft, 'due', return_value=True), \
                mock.patch.object(ft, 'run', return_value=got):
            text = ft.step(c, SNAP)
        self.assertIn('Etur Stelidûrith is shut in at z132; the wall at 119,34 is taken down', text)
        self.assertEqual(events, ['citizens_trapped'])

    def test_nobody_trapped_says_nothing(self):
        c = SimpleNamespace(a={'skills': {}}, steward=None, loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        with mock.patch.object(ft, 'idle', return_value=False), mock.patch.object(ft, 'due', return_value=True), \
                mock.patch.object(ft, 'run', return_value={'trapped': [], 'opened': []}):
            self.assertIsNone(ft.step(c, SNAP))


if __name__ == '__main__':
    unittest.main()
