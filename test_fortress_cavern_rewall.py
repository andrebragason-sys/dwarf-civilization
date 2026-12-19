import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEF = (ROOT / 'defence.lua').read_text(encoding='utf-8')
TRAP = (ROOT / 'trapped.lua').read_text(encoding='utf-8')
TRAPPY = (ROOT / 'fortress_trapped.py').read_text(encoding='utf-8')


class CavernRewallTest(unittest.TestCase):
    def test_the_wall_behind_a_cavern_door_is_rebuilt(self):
        part = DEF.split('0.100.258', 1)[1].split('out.beast_about', 1)[0]
        self.assertIn('constructBuilding', part)
        self.assertIn('waiting for the dwarves outside', part)
        self.assertIn("shape:find('STAIR')", part)

    def test_no_letting_in_while_a_beast_is_about(self):
        self.assertIn('wall and cavern and p.beast', TRAP)
        self.assertIn("beast=last.get('beast_about')", TRAPPY)


if __name__ == '__main__':
    unittest.main()
