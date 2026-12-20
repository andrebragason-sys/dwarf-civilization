import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_burial as fb
from fortress_layout_rules import breaches


class CryptTests(unittest.TestCase):
    def test_halls_keep_the_wall_rules(self):
        rooms = {}
        corridor_tiles = set()
        for k in range(1, fb.CRYPT_HALLS + 1):
            corridor, hall, door, coffins = fb.crypt_shape(10, k)
            corridor_tiles |= corridor
            rooms['hall%d' % k] = {'tiles': [{'x': u, 'y': v, 'z': 1} for u, v in hall | {door}],
                                   'furniture': [{'x': door[0], 'y': door[1], 'z': 1, 'type': 'Door'}]}
            self.assertEqual(len(coffins), 49)
            self.assertTrue(set(coffins) <= hall)
        rooms['streets'] = {'tiles': [{'x': u, 'y': v, 'z': 1} for u, v in corridor_tiles]}
        self.assertEqual(breaches(rooms), [])

    def test_six_halls_hold_the_backlog(self):
        self.assertGreaterEqual(fb.CRYPT_HALLS * 49, 293)


if __name__ == '__main__':
    unittest.main()
