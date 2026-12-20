import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEF = (ROOT / 'lua' / 'defence.lua').read_text(encoding='utf-8')
TRAP = (ROOT / 'lua' / 'trapped.lua').read_text(encoding='utf-8')


class CavernHomeTest(unittest.TestCase):
    """0.100.272: dwarves shut out in the cavern can walk home."""

    def test_doors_unlock_for_the_shut_out_when_no_beast(self):
        part = DEF.split('0.100.272', 1)[1].split('0.100.258', 1)[0]
        self.assertIn('let_home=shut_out and not beast', part)
        self.assertIn('h.door_flags.forbidden=false', part)
        self.assertIn('local near=(p.cavern_shut and not let_home) or inside_wild or foul_seen', DEF)
        self.assertNotIn('local near=true or inside_wild', DEF)

    def test_walk_goes_through_a_walled_pocket(self):
        self.assertIn('pocket', TRAP)
        self.assertIn('#t[4]<3', TRAP)
        self.assertIn('for _,c in ipairs(chain or {}) do', TRAP)
        self.assertIn('#q<20000', TRAP)

    def test_no_rewall_on_a_dwarf_beyond_the_wall(self):
        part = DEF.split('0.100.275', 1)[1].split('constructBuilding', 1)[0]
        self.assertIn('(wx-cx)*d[1]>=0', part)
        self.assertIn("state='waiting for the dwarves outside'", part)

    def test_predators_near_dwarves_in_the_cavern_are_met(self):
        part = DEF.split('0.100.277', 1)[1].split('if kind and not reachable(u)', 1)[0]
        self.assertIn('cs.flags.LARGE_PREDATOR', part)
        self.assertIn('f.feature_global', part)
        self.assertIn("kind='predator near our dwarves'", part)

    def test_beast_still_holds_the_wall(self):
        self.assertIn('wall and cavern and p.beast', TRAP)


if __name__ == '__main__':
    unittest.main()
