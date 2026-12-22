"""The floor centre cores (0.100.360; owner 2026-12-22 00:23)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest

import fortress_cores as fc
import fortress_layout_bundle as lb
import fortress_levelplan as lp


class Cores(unittest.TestCase):
    def test_five_variations_each_keep_the_core_standard(self):
        self.assertEqual(len(fc.CORES), 5)
        for key, make in fc.CORES.items():
            g = make()
            self.assertEqual(fc.problems(g), [], key)
            kinds = [s['kind'] for s in lp.slots(g)]
            self.assertGreaterEqual(kinds.count('O'), 3, key)   # three or more: the owner gave each core a fourth (2026-12-22 09:44)
            self.assertGreaterEqual(kinds.count('B'), 20, key)

    def test_the_file_holds_the_cores(self):
        self.assertEqual([e['key'] for e in lb.read_bundle()['cores']], list(fc.BUILTIN))

    def test_a_broken_core_is_refused(self):
        g = fc.CORES['core_square_cross']()
        for y, row in enumerate(g):
            for x, c in enumerate(row):
                if c == 'X':
                    g[y][x] = '='
        self.assertIn('the great stair must be one 2x2 block of X', fc.problems(g))


if __name__ == '__main__':
    unittest.main()
