"""Hallways reach the plan's edges (0.100.350; owner 2026-12-21 22:16)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest

import fortress_layout_bundle as b
import fortress_levelplan as lp
import fortress_floorplans as fp


class EdgeHallways(unittest.TestCase):
    def test_a_dead_end_is_carried_to_the_edge_but_never_against_a_room(self):
        rows = ['#########',
                '#########',
                '##=X==###',
                '#########',
                '###RRR###',
                '###+#####']
        g, carved = lp.reach_edges(rows)
        self.assertEqual(''.join(g[2]), '===X=====')        # both ways to the edges
        self.assertTrue(carved)
        blocked = ['#####', '#=X=#', '#####', '##R##']
        g2, _ = lp.reach_edges(blocked)
        self.assertEqual([''.join(r) for r in g2][3], '##R##')   # nothing carved into the room

    def test_every_layout_in_the_file_has_its_hallways_at_the_edges(self):
        for kind in ('levels', 'floors'):
            for e in b.read_bundle()[kind]:
                g = b.grid_of(e)
                _, carved = lp.reach_edges(g)
                self.assertEqual(carved, [], (kind, e['key']))
                self.assertEqual(lp.check(g), [], (kind, e['key']))

    def test_plans_loaded_from_the_file_are_carried_too(self):
        self.assertEqual(lp.reach_edges(fp.make('terraces'))[1], [])
        top = fp.make('terraces')[0]
        self.assertIn('=', ''.join(top))


if __name__ == '__main__':
    unittest.main()
