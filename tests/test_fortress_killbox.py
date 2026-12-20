import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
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
        bows = mock.Mock(return_value={'squad': 381, 'changed': True, 'members': 10})
        with mock.patch.object(fk, 'run', side_effect=run), mock.patch.object(fk, 'idle', return_value=False), \
                mock.patch.object(fk, 'archers', bows), \
                mock.patch.object(fk, 'lua', return_value={'zone': 1, 'assigned': True}):
            msg = fk.step(c, {'site': 2192, 'year': 1, 'tick': 1000, 'save': 'x'})
        self.assertEqual(seen[0]['lane']['x'], 91)
        self.assertIn('8 cage traps', msg)
        self.assertEqual(c.a['skills']['killbox']['archers'], 381)
        self.assertIsNone(bows.call_args[0][3])

    def test_post_is_the_towers_middle(self):
        self.assertEqual(fk.post(fk.SEEDS[2192]), {'x': 88, 'y': 114, 'z': 151})

    def test_archery_range(self):
        self.assertIn("ArcheryRange", fk.ARCHERY)
        self.assertIn("updateRoomAssignments", fk.ARCHERY)
        self.assertFalse(fk.RANGE_ENABLED)  # 0.100.201: off after the save crash

    def test_archers_lua(self):
        self.assertIn('ITEM_WEAPON_CROSSBOW', fk.ARCHERS)
        self.assertIn("'Overseer: archer'", fk.ARCHERS)

    def test_lua(self):
        self.assertIn('CageTrap', fk.SOURCE)
        self.assertIn('Fortification', fk.SOURCE)
        self.assertIn('TRAPCOMP', fk.SOURCE)


    def test_defence_sends_archers_to_the_tower(self):
        src = (fk.ROOT / 'lua' / 'defence.lua').read_text(encoding='utf-8')
        self.assertIn('claude_archer_post', src)
        self.assertIn('squad_order_movest:new()', src)
        self.assertIn("archer and w[1]=='weapon'", src)


if __name__ == '__main__':
    unittest.main()
