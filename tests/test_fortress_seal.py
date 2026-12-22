"""The cavern's seal goes over the cavern the fort has found, never above the city on the same stair (0.100.375)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import fortress_rooms as fr

C = SimpleNamespace(loop=SimpleNamespace(directory='x'))
BYPASS = {'level': 4, 'x': 119, 'y': 35}


class Seal(unittest.TestCase):
    def test_straight_over_the_known_cavern(self):
        with patch('fortress_works3d.cavern_top', return_value=123):
            self.assertEqual(fr.known_cavern_seal(C, BYPASS, 135), 124)
            self.assertIsNone(fr.known_cavern_seal(C, BYPASS, 124))     # already where it belongs
            self.assertIsNone(fr.known_cavern_seal(C, None, 135))       # the first stair: the old reckoning holds

    def test_no_cavern_found_changes_nothing(self):
        with patch('fortress_works3d.cavern_top', return_value=None):
            self.assertIsNone(fr.known_cavern_seal(C, BYPASS, 135))
        with patch('fortress_works3d.cavern_top', side_effect=OSError):
            self.assertIsNone(fr.known_cavern_seal(C, BYPASS, 135))

    def test_a_hatch_needs_a_floor_beside_it(self):
        lua = (_pl.Path(fr.__file__).resolve().parent.parent / 'lua' / 'rooms.lua').read_text(encoding='utf-8')
        self.assertIn('r.nowhere=true', lua)


if __name__ == '__main__':
    unittest.main()
