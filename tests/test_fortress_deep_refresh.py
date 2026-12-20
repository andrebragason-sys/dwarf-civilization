import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_deep as fd


def skills(bp=None):
    return {'quarry': {'plan': {'start': {'x': 95, 'y': 86, 'z': 150}, 'quarry_z': 145, 'mine_z': 139}},
            'rooms': {'quarter_mode': 'full', 'mine_bypass': bp, 'deep': {}}}


class DeepRefreshTests(unittest.TestCase):
    def test_shafts_begin_again_from_the_stair_in_use(self):
        # 0.100.162: begun at the old stair for an old breach (mine8); the mine now goes down 119,35 to a cavern at mine16.
        sk = skills()
        recs = {'deepA0': {'status': 'done'}, 'deepB3': {'status': 'digging'}, 'deep_hall': {'status': 'done'}}
        sk['rooms']['deep'] = {'attempts': [fd.start(sk, recs, sk['quarry']['plan'], 8)], 'basis': [8, 95, 86]}
        sk['rooms']['mine_bypass'] = {'level': 4, 'x': 119, 'y': 35}
        dropped = fd.refresh(sk, recs, sk['quarry']['plan'], 16)
        self.assertEqual(sorted(dropped), ['deepA0', 'deepB3'])
        self.assertIn('deep_hall', recs)
        a = fd.current(sk, sk['quarry']['plan'], 16)
        self.assertEqual((a['origin']['x'], a['origin']['y'], a['origin']['z']), (119, 35, 124))
        self.assertEqual(fd.refresh(sk, recs, sk['quarry']['plan'], 16), [])   # Once.


if __name__ == '__main__':
    unittest.main()
