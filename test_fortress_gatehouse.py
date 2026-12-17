"""0.100.180: the surface gatehouse (defence plan step 3)."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import fortress_gatehouse as fg

ROOT = Path(__file__).resolve().parent


class GatehouseTests(unittest.TestCase):
    def test_layout_seeded_then_kept(self):
        seen = []
        c = SimpleNamespace(a={'skills': {'rooms': {'gate': {'x': 94, 'y': 94, 'z': 151}}}}, steward=None,
                            loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        def run(st, snap, act, layout, gate):
            seen.append(layout)
            return {'rect': {'x1': 1}, 'wagon': {'x': 1}, 'foot': {'x': 2}, 'planned': 3, 'bridge': 'placed'}
        with mock.patch.object(fg, 'run', side_effect=run), mock.patch.object(fg, 'idle', return_value=False):
            msg = fg.step(c, {'site': 2192, 'year': 266, 'tick': 1000, 'save': 'x'})
            c.a['skills']['gatehouse']['checked_at'] = -99999
            fg.step(c, {'site': 2192, 'year': 266, 'tick': 3000, 'save': 'x'})
        self.assertEqual(seen[0], fg.SEEDS[2192])
        self.assertEqual(seen[1], {'rect': {'x1': 1}, 'wagon': {'x': 1}, 'foot': {'x': 2}})
        self.assertIn('3 more stretches', msg)

    def test_lua_rules(self):
        src = fg.SOURCE
        self.assertIn('building_type.Bridge', src)
        self.assertIn("sh=='SAPLING'", src)
        self.assertIn('cliffs', src)
        self.assertIn("service('gatehouse'", (ROOT / 'fortress_autonomy.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
