import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class FellBeforeWallsTest(unittest.TestCase):
    def test_surface_wall_builders_fell_trees_first(self):
        for name in ('killbox.lua', 'gatehouse.lua'):
            src = (ROOT / 'lua' / name).read_text(encoding='utf-8')
            self.assertIn('local function tree_in_way', src, name)
            self.assertIn('dfhack.designations.markPlant', src, name)
            self.assertIn("TWIG=true", src, name)
        self.assertIn('if tree_in_way(x,y,z) then', (ROOT / 'lua' / 'killbox.lua').read_text(encoding='utf-8'))
        self.assertIn('if not b and tree_in_way(x,y,z) then', (ROOT / 'lua' / 'gatehouse.lua').read_text(encoding='utf-8'))

    def test_no_felling_while_enemies_are_out(self):
        for name in ('killbox.lua', 'gatehouse.lua'):
            src = (ROOT / 'lua' / name).read_text(encoding='utf-8')
            self.assertIn('if p.act and not enemies_out then', src, name)
            self.assertIn('f.outside then enemies_out=true', src, name)


if __name__ == '__main__':
    unittest.main()
