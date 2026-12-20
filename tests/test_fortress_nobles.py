import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

from fortress_skills import choose_officers


def cand(i, score, offices=0):
    return {'id': i, 'name': 'D%d' % i, 'score': score, 'offices': offices}


class ChooseOfficersTests(unittest.TestCase):
    def state(self, **holders):
        people = [cand(1, 15), cand(2, 4), cand(3, 6, offices=1)]
        return {'offices': [
            {'code': 'MANAGER', 'holder': holders.get('MANAGER'), 'candidates': people},
            {'code': 'BROKER', 'holder': holders.get('BROKER'), 'candidates': [cand(2, 13), cand(1, 0), cand(3, 4, 1)]},
            {'code': 'BOOKKEEPER', 'holder': None, 'candidates': people},
            {'code': 'CHIEF_MEDICAL_DWARF', 'holder': None, 'candidates': people},
            {'code': 'EXPEDITION_LEADER', 'holder': {'id': 3}}]}

    def test_best_skill_each_office_by_a_different_dwarf(self):
        self.assertEqual(choose_officers(self.state(), 7), {'MANAGER': 1, 'BROKER': 2, 'BOOKKEEPER': 3})

    def test_filled_offices_are_left_alone(self):
        picks = choose_officers(self.state(MANAGER={'id': 2}, BROKER={'id': 1}), 7)
        self.assertEqual(picks, {'BOOKKEEPER': 3})

    def test_dead_holder_without_id_counts_as_empty(self):
        picks = choose_officers(self.state(MANAGER={'histfig': 9, 'name': 'not a living citizen'}), 7)
        self.assertEqual(picks['MANAGER'], 1)

    def test_medical_office_waits_for_ten_citizens(self):
        self.assertIn('CHIEF_MEDICAL_DWARF', choose_officers(self.state(), 10))
        self.assertNotIn('CHIEF_MEDICAL_DWARF', choose_officers(self.state(), 9))


if __name__ == '__main__':
    unittest.main()
