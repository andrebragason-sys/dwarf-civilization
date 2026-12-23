"""A save once a month, and a crashed game noticed at once (0.100.473)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_safesave as ss


class SafeSave(unittest.TestCase):
    def test_once_a_month_since_the_last_save(self):
        asked = []
        c = SimpleNamespace(a={'skills': {}}, steward=SimpleNamespace(_run=lambda *a: asked.append(a)),
                            loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        with mock.patch.object(ss, 'idle', return_value=False):
            for day in range(0, 40):
                ss.step(c, {'year': 1, 'tick': day * 1300, 'save': 'autosave 1' if day < 20 else 'autosave 2', 'site': 1})
        self.assertEqual(len(asked), 0)          # the game saved by itself on day 20
        with mock.patch.object(ss, 'idle', return_value=False):
            for day in range(40, 60):
                ss.step(c, {'year': 1, 'tick': day * 1300, 'save': 'autosave 2', 'site': 1})
        self.assertEqual(len(asked), 1)

    def test_a_crash_ends_the_round(self):
        src = (_pl.Path(__file__).resolve().parent.parent / 'harness' / 'fortress_autonomy.py').read_text(encoding='utf-8')
        self.assertIn("raise RuntimeError('Could not connect: the game has crashed')", src)


if __name__ == '__main__':
    unittest.main()
