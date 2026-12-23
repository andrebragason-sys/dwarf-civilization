import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.177: the Refuge burrow and a hatch on every way down (defence plan steps 1 and 2)."""
import unittest
from pathlib import Path
from unittest import mock

import fortress_refuge as fr

ROOT = Path(__file__).resolve().parent.parent


class RefugeTests(unittest.TestCase):
    def test_tiles_only_finished_city_rooms(self):
        rooms = {'city_tavern': {'tiles': [{'x': 1, 'y': 1, 'z': 130}, {'x': 1, 'y': 1, 'z': 130}]},
                 'city_homes1': {'tiles': [], 'cells': [{'tiles': [{'x': 2, 'y': 2, 'z': 129}]}]},
                 'great1': {'tiles': [{'x': 3, 'y': 3, 'z': None}]},
                 'city_soap': {'tiles': [{'x': 4, 'y': 4, 'z': 128}]}}
        skills = {'rooms': {'rooms': {'city_tavern': {'status': 'done'}, 'city_homes1': {'status': 'furnishing'},
                                      'great1': {'status': 'done'}, 'city_soap': {'status': 'digging'}}}}
        with mock.patch('fortress_rooms.city_rooms', return_value=rooms):
            got = fr.tiles(skills)
        self.assertEqual(got, [{'x': 1, 'y': 1, 'z': 130}, {'x': 2, 'y': 2, 'z': 129}])

    def test_lua_and_locks(self):
        self.assertIn("name=\"Refuge\"", fr.SOURCE)
        self.assertIn('claude_surface_hatches', fr.SOURCE)
        for f in ('defence.lua', 'pause_watch.lua'):
            self.assertIn('claude_surface_hatches', (ROOT / 'lua' / f).read_text(encoding='utf-8'))
        self.assertIn("service('refuge'", (ROOT / 'harness' / 'fortress_autonomy.py').read_text(encoding='utf-8'))


class ChokePoints(unittest.TestCase):
    def test_hatches_only_where_the_fort_meets_the_surface_or_the_cavern(self):
        """0.100.460 (the owner, 2026-12-23 09:52): sixteen hatches at Hallcages, twelve of them over dead ends and old lowest halls."""
        self.assertLess(fr.SOURCE.index('function CHOKE.worth'), fr.SOURCE.index('local leads=CHOKE.worth(x,y,gz)~=nil'))
        self.assertIn('elseif not b and leads and p.act then', fr.SOURCE)
        self.assertIn('if not keep[k] and b:getBuildStage()==b:getMaxBuildStage() then', fr.SOURCE)


if __name__ == '__main__':
    unittest.main()
