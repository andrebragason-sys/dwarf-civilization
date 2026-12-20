import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.305 (owner 2026-12-20 22:38-22:47): archery ranges shoot toward their targets; memorials in round or diamond
memorial halls, not the hallways; the deep search grids' veins carry the game's automated vein mining."""
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
ARCH = (ROOT / 'lua' / 'archery.lua').read_text(encoding='utf-8')
KILL = (ROOT / 'harness' / 'fortress_killbox.py').read_text(encoding='utf-8')
PROS = (ROOT / 'lua' / 'prospect.lua').read_text(encoding='utf-8')
ROOMS = (ROOT / 'harness' / 'fortress_rooms.py').read_text(encoding='utf-8')
MEM = (ROOT / 'harness' / 'fortress_memorial.py').read_text(encoding='utf-8')


class ArcheryTest(unittest.TestCase):
    def test_every_range_turned_toward_its_targets(self):
        part = ARCH.split('0.100.305', 1)[1].split("if not R then", 1)[0]
        self.assertIn('df.building_type.ArcheryTarget', part)
        self.assertIn('local mx,my=sx/n-(b.x1+b.x2)/2,sy/n-(b.y1+b.y2)/2', part)
        self.assertIn('dx=mx>0 and 1 or -1', part)
        self.assertIn('a.dir_x=dx;a.dir_y=dy', part)
        self.assertLess(ARCH.index('0.100.305'), ARCH.index("if not R then"))   # Even with no range of our own.

    def test_killbox_runs_it_without_a_range(self):
        self.assertIn("if rng:\n                payload['range'] = rng", KILL)
        self.assertIn("controller.loop.event('archery_turned'", KILL)


class MemorialHallTest(unittest.TestCase):
    Q = {'start': {'x': 95, 'y': 86, 'z': 140}, 'mine_z': 139}

    def test_round_and_diamond(self):
        import fortress_rooms
        for shape in ('round', 'diamond'):
            h = fortress_rooms.memorial_hall(self.Q, 1, 150, -1, shape)
            self.assertEqual(h['name'], 'memhall1n')
            self.assertGreater(len(h['places']), 60)
            self.assertTrue(all(p['x'] != 95 for p in h['places']))        # The aisle from the door kept clear.
            self.assertTrue(all(p['y'] < 86 - 13 for p in h['places']))    # North, past the level's quarters.
            self.assertEqual(h['furniture'][0]['type'], 'Door')
            self.assertTrue(h['urgent'])
        south = fortress_rooms.memorial_hall(self.Q, 2, 150, 1, 'round')
        self.assertTrue(all(p['y'] > 86 + 13 for p in south['places']))

    def test_planned_only_on_whole_rock_and_when_short(self):
        self.assertIn("if not solid_ground(controller, room):", ROOMS)
        self.assertIn("short = ((skills.get('memorial') or {}).get('short'))", ROOMS)
        self.assertIn("memory['short'] = (bool(result.get('ready')) and not result.get('placed'))", MEM)

    def test_never_in_hallways(self):   # 0.100.309
        self.assertIn("return hall_places(skills) + hall_of_dead(skills) + crypt_places(skills)", MEM)
        part = MEM.split('def places(skills):', 1)[1].split('\ndef ', 1)[0]
        self.assertNotIn('elsewhere(', part)
        self.assertNotIn('old_places(', part)
        self.assertIn("(result.get('free_places') or 0) < 10", MEM)


class GridVeinsTest(unittest.TestCase):
    def test_auto_mark_on_finished_grids(self):
        self.assertIn('occ.dig_auto=true', PROS)
        self.assertIn("got = prospect(controller.steward, snapshot, garea, keep, veins, auto=True)", ROOMS)
        self.assertIn("if (records.get(gname) or {}).get('status') != 'done' or gname in gdone or gleft <= 0:", ROOMS)


if __name__ == '__main__':
    unittest.main()
