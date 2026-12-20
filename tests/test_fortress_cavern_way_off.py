import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_delve as fd


class CavernWayOffTest(unittest.TestCase):
    def test_no_passage_is_planned(self):
        self.assertFalse(fd.WAY)
        skills = {'delve': {'cavern': {'floor_z': 121, 'nearest': [{'x': 89, 'y': 35, 'distance': 6}]}}}
        self.assertEqual(fd.way(skills, {}), {})


if __name__ == '__main__':
    unittest.main()
