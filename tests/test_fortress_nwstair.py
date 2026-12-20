import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.225: the northwest stair, lined up on every floor laid from now on; floors and districts laid before keep
their plans as they were."""
import unittest

import fortress_layout_bundle as lb
import fortress_levelplan as lp
import fortress_floorplans as fp
import fortress_districts as fd
import fortress_layout_files as lf


class NorthwestStairTests(unittest.TestCase):
    def test_every_grid_plan_has_the_stair_room_in_the_same_place(self):
        types = lb.read_bundle()
        for kind in ('levels', 'floors'):
            for e in types[kind]:
                g = lb.grid_of(e)
                self.assertEqual(lp.grid_problems(g), [], e['key'])
                (cx, cy), _, _ = lp.nw_tiles(g)
                sx, sy = lp.stair_of(g)
                self.assertEqual((cx - sx, cy - sy), lp.NW_STAIR, e['key'])

    def test_an_old_floor_keeps_its_plan_and_a_new_one_gets_the_stair(self):
        anchor = {'x': 100, 'y': 100}
        old = fp.Floor('crossing', anchor, 130)
        self.assertEqual(old.g, fp.BUILTIN['crossing']())        # the hall where it was built
        new = fp.Floor('crossing', anchor, 128, nw=True)
        stairs = new.stairs((130, 126))
        spot = {'x': 100 + lp.NW_STAIR[1], 'y': 100 + lp.NW_STAIR[0], 'z': 128}   # laid turned: 28 north, 7 west
        self.assertIn(dict(spot, dig='UpDownStair'), stairs)
        self.assertNotIn(dict(spot, dig='UpDownStair'), old.stairs((130, 126)))
        self.assertTrue(any(t == {'x': spot['x'] + 1, 'y': spot['y'], 'z': 128} for t in new.street_tiles()))
        self.assertLess(spot['x'], 100)
        self.assertLess(spot['y'], 100)   # north-west of the main stair on the map

    def test_strip_takes_the_room_and_passage_away(self):
        e = [x for x in lb.read_bundle()['levels'] if x['key'] == 'A'][0]
        g = lp.strip_nw(lb.grid_of(e))
        self.assertFalse(any(c in 'Nn' for r in g for c in r))
        self.assertEqual(lp.check(g), [])

    def test_a_new_floor_is_marked_when_its_plan_is_chosen(self):
        skills = {'city': {'site': {'top_z': 130}}}
        fp.plan_for(skills, 'drill')
        self.assertTrue(fp.nw_for(skills, 'drill'))
        self.assertFalse(fp.nw_for({'floors': {'plans': {'public': {'plan': 'crossing'}}}}, 'public'))

    def test_district_layouts_dig_the_stair_and_old_ones_drop_it(self):
        for kind, entries in lb.read_bundle().items():
            if kind in lb.GRID_TYPES or kind in lb.OTHER_TYPES:
                continue
            for e in entries:
                data = lf.as_layout(kind, e)
                self.assertEqual(lf.validate(data), [], e['key'])
                d = lf.from_json(data)
                recs = fd.records('dx', d, 0, 0, 120, 'x')
                tiles = recs['dx_nw_stair']['tiles']
                self.assertIn({'x': 2, 'y': 7, 'z': 120, 'dig': 'UpDownStair'}, tiles)
                stripped = fd.strip_nw(lf.from_json(data))
                self.assertNotIn('dx_nw_stair', fd.records('dx', stripped, 0, 0, 120, 'x'))
                self.assertEqual(stripped.g[10][2], 'R')

    def test_an_old_quarter_level_keeps_its_plan(self):
        import fortress_quarter as fq
        q = fq.Quarter({'quarter': {'levels': [{'plan': 'B'}, {'plan': 'B', 'nw': True}], 'given': {}}})
        self.assertEqual(q.base(0), lp.BUILTIN['B']())
        self.assertTrue(any('N' in r for r in q.base(1)))


if __name__ == '__main__':
    unittest.main()
