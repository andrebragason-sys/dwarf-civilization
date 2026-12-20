import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path


class LessonGuardTests(unittest.TestCase):
    def test_model_lessons_wait_for_a_check_harness_facts_do_not(self):
        from fortress_lessons import Lessons
        path = Path(tempfile.mkdtemp()) / 'lessons.json'
        book = Lessons(path)
        book.add(['Check for ventilation in all new rooms before settling dwarves.'], 'f', 260, 'year_review')
        book.add(['A tunnel well worked: water flowed within 3 days of choosing it.'], 'f', 260, 'well_attempt')
        self.assertEqual(book.recent(), ['A tunnel well worked: water flowed within 3 days of choosing it.'])
        self.assertEqual([i for i, _ in book.pending()], [0])
        book.verify(0, 'fix', 'No ventilation in DF; miasma comes from rotting things indoors.',
                    'Keep rotting things out of the halls; there is no ventilation.')
        self.assertEqual(book.pending(), [])
        self.assertIn('Keep rotting things out of the halls; there is no ventilation.', book.recent())
        saved = json.loads(path.read_text(encoding='utf-8'))['lessons'][0]
        self.assertEqual((saved['status'], saved['corrected_from'][:9]), ('corrected', 'Check for'))
        book.add(['Pray to the air spirits for luck.'], 'f', 261, 'year_review')
        book.verify(2, 'reject', 'Not a mechanic.')
        self.assertNotIn('Pray to the air spirits for luck.', book.recent(20))

    def test_the_book_of_grudges_shows_only_checked_lessons(self):
        from fortress_lore import book_of_grudges
        lessons = {'lessons': [{'text': 'Brew before digging bedrooms.', 'status': 'verified'},
                               {'text': 'Check rooms for ventilation.', 'status': 'unverified'},
                               {'text': 'Wall rooms against air.', 'status': 'rejected'}]}
        self.assertEqual(book_of_grudges({}, lessons), ['Brew before digging bedrooms.'])


if __name__ == '__main__':
    unittest.main()
