import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.240: below the first cavern, a grid of tunnels two tiles apart around each sound shaft level."""
import unittest

import fortress_deep as fd


def skills(floor=119):
    return {'delve': {'cavern': {'floor_z': floor}},
            'rooms': {'deep': {'attempts': [{'letter': 'D', 'origin': {'x': 119, 'y': 35, 'z': 124}, 'offset': 3}]}}}


class SearchGridTests(unittest.TestCase):
    def test_every_rock_tile_lies_beside_a_tunnel(self):
        tiles = fd.grid_tiles(95, 35, 110)
        S = {(t['x'], t['y']) for t in tiles}
        r = fd.GRID_REACH
        box = [(x, y) for x in range(95 - r, 95 + r + 1) for y in range(35 - r, 35 + r + 1)]
        unseen = [p for p in box if p not in S and p != (95, 35)
                  and not any((p[0] + dx, p[1] + dy) in S for dx in (-1, 0, 1) for dy in (-1, 0, 1))]
        self.assertEqual(unseen, [])
        self.assertNotIn((95, 35), S)                       # The stair itself is left alone.
        self.assertNotIn((96, 36), S)                       # Two tiles of rock between tunnels.
        self.assertIn((98, 36), S)

    def test_only_sound_levels_below_the_first_cavern(self):
        s = skills()
        records = {'deepD%d' % k: {'status': 'done'} for k in range(1, 12)}
        records['deepD9'] = {'status': 'breached'}
        names = list(fd.grids(s, records))
        top = fd.grid_top(s)                                # 117: two below the cavern's lowest floor.
        self.assertEqual(top, 117)
        self.assertEqual(names[0], 'gridD7')                # z117, the shallowest first.
        self.assertNotIn('gridD6', names)                   # z118: too near the cavern.
        self.assertNotIn('gridD9', names)                   # Its level met something.
        self.assertTrue(fd.is_grid('gridD10'))
        self.assertFalse(fd.is_shaft('gridD10'))            # A grid never moves the shaft on.

    def test_no_grid_before_the_cavern_floor_is_seen(self):
        self.assertEqual(fd.grids({'rooms': {'deep': {'attempts': []}}}, {}), {})


if __name__ == '__main__':
    unittest.main()
