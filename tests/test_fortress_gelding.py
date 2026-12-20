import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import types
import unittest
from pathlib import Path
from unittest import mock

import fortress_herd as fh

ROOT = Path(__file__).resolve().parent.parent
HL = (ROOT / 'lua' / 'herd.lua').read_text(encoding='utf-8')


class GeldingTest(unittest.TestCase):
    """0.100.286: male dogs and cats are marked for gelding, one adult male of each kind kept whole."""

    def test_lua(self):
        part = HL.split('0.100.286', 1)[1]
        self.assertIn('local GELD={DOG=true,CAT=true}', part)
        self.assertIn('cs.flags.GELDABLE and not u.flags3.gelded', part)
        self.assertIn('u.flags3.marked_for_gelding=true', part)
        self.assertIn('whole[id]=u.id', part)

    def test_reported(self):
        events = []
        loop = types.SimpleNamespace(event=lambda kind, **d: events.append((kind, d)), save=lambda: None)
        c = types.SimpleNamespace(a={'skills': {}}, loop=loop, steward=None)
        with mock.patch.object(fh, 'run', lambda *a, **k: {'kinds': {}, 'marked': [], 'gelding': {'DOG': 40, 'CAT': 30}}), \
                mock.patch.object(fh, 'idle', lambda c: False), mock.patch.object(fh, 'due', lambda m, n, p: True), \
                mock.patch('fortress_forage.famine', lambda *a: False):
            note = fh.step(c, {'citizens': 200, 'tick': 1, 'year': 278})
        self.assertIn('30 cats, 40 dogs marked for gelding', note)
        self.assertEqual(events[0][0], 'herd_gelding')


if __name__ == '__main__':
    unittest.main()
