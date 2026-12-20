import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_skills as S


def office(code, holder=None):
    return {'code': code, 'holder': holder,
            'candidates': [{'id': 1, 'name': 'Urist', 'score': 30, 'offices': 0},
                           {'id': 2, 'name': 'Domas', 'score': 12, 'offices': 0}]}


class DungeonMasterTest(unittest.TestCase):
    def test_the_office_is_filled_in_a_big_fort(self):
        picks = S.choose_officers({'offices': [office('DUNGEON_MASTER')]}, 150)
        self.assertEqual(picks.get('DUNGEON_MASTER'), 1)

    def test_not_before_a_hundred_dwarves(self):
        self.assertNotIn('DUNGEON_MASTER', S.choose_officers({'offices': [office('DUNGEON_MASTER')]}, 60))

    def test_the_lua_scores_animal_skills(self):
        self.assertIn("DUNGEON_MASTER={'ANIMALTRAIN'", S.NOBLES_SOURCE)


if __name__ == '__main__':
    unittest.main()
