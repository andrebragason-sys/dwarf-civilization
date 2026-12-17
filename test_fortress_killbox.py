"""0.100.188: the killbox lane (defence plan step 4)."""
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_killbox as fk


class KillboxTests(unittest.TestCase):
    def test_seeded_and_reported(self):
        c = SimpleNamespace(a={}, steward=None, loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        seen = []
        def run(st, snap, layout):
            seen.append(layout)
            return {'planned': 36, 'cages': 8, 'weapon_traps': 5}
        with mock.patch.object(fk, 'run', side_effect=run), mock.patch.object(fk, 'idle', return_value=False):
            msg = fk.step(c, {'site': 2192, 'year': 1, 'tick': 1000, 'save': 'x'})
        self.assertEqual(seen[0]['lane']['x'], 91)
        self.assertIn('8 cage traps', msg)

    def test_lua(self):
        self.assertIn('CageTrap', fk.SOURCE)
        self.assertIn('Fortification', fk.SOURCE)
        self.assertIn('TRAPCOMP', fk.SOURCE)


if __name__ == '__main__':
    unittest.main()
