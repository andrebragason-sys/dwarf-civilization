"""Rooms for every squad (0.100.331)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_squadrooms as fs


class SquadRoomsTest(unittest.TestCase):
    def test_gives_rooms_and_passes_the_last_save(self):
        c = SimpleNamespace(a={'skills': {}, 'last_save_tick': 999}, steward=MagicMock(), loop=MagicMock(), dry_run=False)
        c.steward._run.return_value = ('SQUADROOMS_RESULT:{"assigned": [{"squad": 389, "zone": 17593, "what": "barracks"}],'
                                       ' "waiting": {}, "squads": 8}')
        with patch.object(fs, 'idle', return_value=False), patch.object(fs, 'due', return_value=True):
            self.assertEqual(fs.step(c, {'save': 's', 'site': 1, 'year': 282, 'tick': 1}),
                             'Squads: squad 389 trains at the barracks.')
        self.assertIn('\\057\\057\\057', c.steward._run.call_args[0][1])   # 999, as the lua string spells it

    def test_lua_waits_for_a_save(self):
        lua = (fs.ROOT / 'lua' / 'squadrooms.lua').read_text(encoding='utf-8')
        self.assertIn("if not (saved('squad',sq.id) and saved('zone',zone.id))", lua)
        self.assertIn('#sq.ammo.ammunition>0', lua)


if __name__ == '__main__':
    unittest.main()
