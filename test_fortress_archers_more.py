import unittest
from pathlib import Path

import fortress_killbox as fk

ROOT = Path(__file__).resolve().parent
DEF = (ROOT / 'defence.lua').read_text(encoding='utf-8')
ARCH = (ROOT / 'archers.lua').read_text(encoding='utf-8')


def skills(n):
    return {'defence': {'last': {'squads': [{'id': i, 'members': 10} for i in range(n)]}}}


class ArchersMoreTest(unittest.TestCase):
    def test_one_archer_squad_in_three(self):
        self.assertEqual(fk.archer_squads(skills(0)), 1)
        self.assertEqual(fk.archer_squads(skills(2)), 1)
        self.assertEqual(fk.archer_squads(skills(6)), 2)
        self.assertEqual(fk.archer_squads(skills(9)), 3)
        self.assertIn('p.exclude', ARCH)

    def test_archers_shoot_foul_beasts_melee_never(self):
        self.assertIn("'Overseer: shoot the beast'", DEF)
        self.assertIn("'secretion'", DEF)
        self.assertIn('if not dusty[id] then table.insert(fight,id) end', DEF)


if __name__ == '__main__':
    unittest.main()
