import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_depths as fd


def reading(top, aquifer=(), caverns=(), magma=(), seen_down_to=None):
    levels = []
    for z in range(top, -1, -1):
        f = {}
        for i, (a, b) in enumerate(caverns):
            if b <= z <= a:
                f['cavern:%d' % i] = 5
        if magma and magma[1] <= z <= magma[0]:
            f['magma sea'] = 5
        levels.append({'z': z, 'features': f, 'aquifer': 4 if any(b <= z <= a for a, b in aquifer) else 0,
                       'seen': 4 if seen_down_to is None or z >= seen_down_to else 0})
    return {'levels': levels}


class DepthsTest(unittest.TestCase):
    def test_bands_follow_the_land_not_the_numbers(self):
        high = fd.bands(reading(160, aquifer=[(148, 146)], caverns=[(130, 122)], seen_down_to=120), 150)
        low = fd.bands(reading(80, aquifer=[(68, 66)], caverns=[(50, 42)], seen_down_to=40), 70)
        self.assertEqual([b['name'] for b in high], [b['name'] for b in low])
        self.assertEqual(fd.depth(149, high), fd.depth(69, low))

    def test_unseen_is_the_unknown_deep(self):
        t = fd.bands(reading(100, caverns=[(80, 75), (60, 55)], seen_down_to=74), 95)
        self.assertEqual(fd.depth(78, t), 'midway down the first cavern')
        self.assertEqual(fd.depth(58, t), 'in the unknown deep')

    def test_no_aquifer_and_directions(self):
        t = fd.bands(reading(60, caverns=[(40, 35)]), 55)
        self.assertEqual(t[1]['name'], 'the upper halls')
        self.assertEqual(fd.direction(120, 50, {'x': 100, 'y': 100}), 'far to the north-east of the gate')
        self.assertEqual(fd.direction(104, 97, {'x': 100, 'y': 100}), 'near the gate')
        self.assertEqual(fd.direction(100, 80, {'x': 100, 'y': 100}), 'north of the gate')


if __name__ == '__main__':
    unittest.main()
