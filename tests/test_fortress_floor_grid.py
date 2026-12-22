"""Floors as grids of layouts: the frames (0.100.356)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest

import fortress_floor_grid as fg
import fortress_layout_catalog as cat
import fortress_levelplan as lp

KEYS = ['guildrow', 'vaults', 'grand_tavern', 'terraces', 'terraces', 'parade', 'manor_dining', 'forum', 'cloister']


def floor(keys=KEYS, rows=3, cols=3):
    placed, _ = cat.place(keys, rows, cols)
    return fg.compose({(i, j): k for (z, i, j), k in placed.items()}, rows, cols)


class FloorGrid(unittest.TestCase):
    def test_a_three_by_three_floor_keeps_the_layout_rules_and_every_door_is_reached(self):
        g, crossings, xs, ys = floor()
        self.assertEqual(lp.check(g, stair=False), [])
        reached, missed = fg.reachable(g, (1, 1))   # from an avenue
        self.assertEqual(missed, [])
        self.assertGreater(len(reached), 150)

    def test_frames_are_as_wide_as_their_widest_layout_and_avenues_three_wide(self):
        g, crossings, xs, ys = floor()
        widths, heights = fg.sizes({(0, 0): 'guildrow', (1, 0): 'terraces'}, 2, 1, fg.plans())
        self.assertEqual(widths, [57])
        self.assertEqual(xs[1] - xs[0] - fg.AVENUE, max(len(fg.plans()[k][0]) for k in ('terraces', 'grand_tavern', 'forum')))
        self.assertTrue(all(g[0][x] == '=' for x in range(len(g[0]))))

    def test_floors_with_the_same_frames_have_their_crossing_stairs_over_each_other(self):
        grids = fg.plans()
        a = {(i, j): 'terraces' for i in range(3) for j in range(3)}
        b = {(i, j): 'guildrow' for i in range(3) for j in range(3)}
        w, h = fg.sizes({**a, **{(9, 9): 'manor_dining'}}, 3, 3, grids)
        _, ca, _, _ = fg.compose(a, 3, 3, grids, widths=w, heights=h)
        _, cb, _, _ = fg.compose(b, 3, 3, grids, widths=w, heights=h)
        self.assertEqual(ca, cb)
        self.assertEqual(len(ca), 18)          # 0.100.360: two corner stair rooms in every frame

    def test_fits_the_map_and_keeps_clear_of_hazards(self):
        self.assertTrue(fg.fits((0, 0), (186, 150), (192, 192)))
        self.assertFalse(fg.fits((10, 0), (186, 150), (192, 192)))
        self.assertFalse(fg.fits((0, 0), (100, 100), (192, 192), hazards={(50, 50)}))

    def test_fit_finds_an_arrangement_inside_the_map_and_clear_of_hazards(self):
        got = fg.fit(KEYS, 3, 3, (192, 192))
        self.assertIsNotNone(got)
        self.assertLessEqual(got['size'][0], 192)
        self.assertLessEqual(got['size'][1], 192)
        self.assertEqual(sorted(got['placement'].values()), sorted(KEYS))
        g, crossings, _, _ = fg.compose(got['placement'], 3, 3)
        self.assertEqual(fg.reachable(g, (1, 1))[1], [])
        # A cave in the middle of the map: the floor moves off it, or there is no room.
        cave = fg.hazard_tiles({'blocks': [[5, 5], [6, 6]]})
        moved = fg.fit(KEYS, 3, 3, (192, 192), hazards=cave)
        if moved:
            ox, oy = moved['origin']
            w, h = moved['size']
            self.assertFalse(any(ox <= x < ox + w and oy <= y < oy + h for x, y in cave))
        self.assertIsNone(fg.fit(KEYS, 3, 3, (150, 150)))

    def test_hazard_blocks_become_tiles(self):
        tiles = fg.hazard_tiles({'blocks': [[1, 2]]})
        self.assertEqual(len(tiles), 256)
        self.assertIn((16, 32), tiles)
        self.assertIn((31, 47), tiles)

    def test_a_fitted_floor_becomes_room_records_on_the_map(self):
        import fortress_layout_rules as lr
        keys = ['vaults', 'vaults', 'terraces', 'guildrow', 'grand_tavern', 'terraces', 'vaults', 'cloister']
        fitted = fg.fit(keys, 3, 3, (230, 230), core='core_round_star')
        self.assertEqual(fitted['placement'][(1, 1)], 'core_round_star')
        recs = fg.floor_records(fitted, 3, 3, 120, store_codes=['u', 'g', 'f'])
        tiles = [t for r in recs.values() for t in r.get('tiles', [])]
        ox, oy = fitted['origin']
        w, h = fitted['size']
        self.assertTrue(all(ox <= t['x'] < ox + w and oy <= t['y'] < oy + h and t['z'] == 120 for t in tiles))
        stores = [r for n, r in recs.items() if '_store' in n]
        want = sum(1 for k in keys for sl in lp.slots(fg.plans()[k]) if sl['kind'] == 'S')
        self.assertEqual(len(stores), want)            # every storeroom of every layout on the floor
        self.assertEqual([r['stockpiles'][0]['code'] for r in stores[:4]], ['u', 'g', 'f', 'u'])
        self.assertTrue(any('_homes' in n for n in recs))
        streets = recs['grid_streets120']
        self.assertEqual(sum(1 for t in streets['tiles'] if t.get('dig') == 'UpDownStair'), 4)    # the great stair
        corner = recs['grid_stairs120']
        self.assertEqual(sum(1 for t in corner['tiles'] if t.get('dig') == 'UpDownStair'), 16)   # 8 frames x 2
        self.assertEqual(len(corner['furniture']), 16)
        self.assertEqual(lr.zone_breaches(recs), [])
        self.assertEqual(lr.strict(recs), ([], []))

    def test_stairs_stand_in_corner_rooms_not_in_the_hallways(self):
        placement = {(0, 0): 'guildrow', (0, 1): 'core_square_cross', (0, 2): 'terraces'}
        g, stairs, xs, ys = fg.compose(placement, 1, 3)
        corners = [p for p in stairs if g[p[1]][p[0]] == 'V']
        self.assertEqual(len(corners), 4)
        for x, y in corners:      # each in a walled 3x3 room
            self.assertTrue(all(g[y + dy][x + dx] == 'V' for dx in (-1, 0, 1) for dy in (-1, 0, 1)))
        self.assertEqual(sum(1 for p in stairs if g[p[1]][p[0]] == 'X'), 4)   # the core's great stair, 2x2
        self.assertEqual(lp.check(g, stair=False), [])
        self.assertEqual(fg.reachable(g, (1, 1))[1], [])


if __name__ == '__main__':
    unittest.main()
