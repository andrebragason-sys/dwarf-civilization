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

    def test_the_only_way_in_is_never_walled(self):
        lua = (fe.ROOT / 'lua' / 'enclose.lua').read_text(encoding='utf-8')
        # 0.100.380: a door counts as a way in only when the fort is reached through it with the gaps closed.
        self.assertLess(lua.index('if not gets_out(z,shut) then has_door=false'), lua.index('local door=(beyond>=2'))
        self.assertIn('goto next_gap', lua)                     # no doorway to come: the gap stays open
        self.assertIn("(unbuilt or mine~=home) and not gets_out(z,{})", lua)     # a room shut already is opened again
        quarry = (fe.ROOT / 'lua' / 'stonestore.lua').read_text(encoding='utf-8')
        self.assertIn('#(dfhack.buildings.findCivzonesAt(q) or {})==0', quarry)

    def test_where_somebody_was_shut_in_no_wall_is_built_again(self):
        import json
        import fortress_trapped as ft
        c = SimpleNamespace(a={'skills': {}}, steward=MagicMock(), loop=MagicMock(), dry_run=False)
        got = {'trapped': [{'name': 'Urist', 'pos': {'x': 1, 'y': 2, 'z': 3}, 'wall': {'x': 95, 'y': 88, 'z': 136}, 'opened': True}]}
        with patch.object(ft, 'idle', return_value=False), patch.object(ft, 'due', return_value=True), \
                patch.object(ft, 'run', return_value=got), patch.object(ft, 'seal_breaches', return_value=None):
            ft.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': 1})
            ft.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': 1})
        self.assertEqual(c.a['skills']['trapped']['doorways'], [[95, 88, 136]])
        c.steward._run.side_effect = ['REPLAN_RESULT:{}', 'ENCLOSE_RESULT:{"rooms": 1}']
        with patch.object(fe, 'idle', return_value=False), patch.object(fe, 'due', return_value=True):
            fe.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': 1})
        sent = c.steward._run.call_args_list[-1][0][1]
        self.assertIn('never[x', sent)
        self.assertIn('if inner then', (fe.ROOT / 'lua' / 'rooms.lua').read_text(encoding='utf-8'))

    def test_stale_plans_are_laid_again_first(self):
        c = SimpleNamespace(a={'skills': {}}, steward=MagicMock(), loop=MagicMock(), dry_run=False)
        c.steward._run.side_effect = ['REPLAN_RESULT:{"looked": 15, "stale": 12, "replanned": 12}',
                                      'ENCLOSE_RESULT:{"rooms": 323, "open": 6, "walls": 0, "doors": 0}']
        with patch.object(fe, 'idle', return_value=False), patch.object(fe, 'due', return_value=True):
            fe.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': 1})
        self.assertIn('REPLAN_RESULT', fe.REPLAN)
        self.assertIn('REPLAN_RESULT', c.steward._run.call_args_list[0][0][1])
        c.loop.event.assert_any_call('plans_relaid', stale=12, replanned=12)
        self.assertTrue(fe.REPLAN_ACT)   # 0.100.373: on again; the freezes were dead clouds
        self.assertEqual(c.a['skills']['enclose']['last']['relaid'], 12)

    def test_replan_only_touches_unbuilt_constructions_with_unfetchable_items(self):
        lua = fe.REPLAN
        self.assertIn('b:getBuildStage()==0', lua)
        self.assertIn('it.flags.construction', lua)
        self.assertIn("items={pick.i}", lua)   # 0.100.373: a block that can be fetched, not the planner's choice
        self.assertIn("f.construction or f.in_job or f.forbid", lua)
        self.assertNotIn("addPlannedBuilding(nb)", lua)

    def test_dormitories_and_barracks_are_walled_in_but_a_barracks_never_redrawn(self):
        lua = (fe.ROOT / 'lua' / 'enclose.lua').read_text(encoding='utf-8')
        self.assertIn('Dormitory=true,Barracks=true', lua)
        self.assertIn('if NOSHRINK[df.civzone_type[z.type]] then free=false end', lua)
        self.assertIn("Dormitory='D'", lua)


if __name__ == '__main__':
    unittest.main()
