"""Rooms walled in (0.100.339)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_enclose as fe


class EncloseTest(unittest.TestCase):
    def test_reports_what_was_planned(self):
        c = SimpleNamespace(a={'skills': {}}, steward=MagicMock(), loop=MagicMock(), dry_run=False)
        c.steward._run.return_value = 'ENCLOSE_RESULT:{"rooms": 322, "open": 42, "walls": 3, "doors": 17, "left": 31}'
        with patch.object(fe, 'idle', return_value=False), patch.object(fe, 'due', return_value=True):
            self.assertEqual(fe.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': 1}),
                             'Rooms: 42 of 322 rooms stood open; 17 doors and 3 walls planned to close them in.')

    def test_lua_never_walls_a_corridor_and_keeps_a_way_in(self):
        lua = (fe.ROOT / 'lua' / 'enclose.lua').read_text(encoding='utf-8')
        self.assertIn('if not corner and corridor(x,y) then', lua)
        self.assertIn('(not has_door and beyond>=1)', lua)
        self.assertIn('z.x2>z.x1 and z.y2>z.y1', lua)
        # 0.100.340: a side open on a corridor gets its own wall row with a door, and the zone is drawn smaller.
        self.assertIn("table.insert(shrink,{zone=z,side=side})", lua)
        self.assertIn("if s.side=='W' then x1=x1+1", lua)


if __name__ == '__main__':
    unittest.main()
