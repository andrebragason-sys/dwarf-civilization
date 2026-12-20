import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path

import fortress_works as fw


class WorksTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.d = Path(folder.name)

    def write(self, name, rows):
        with (self.d / name).open('w', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(r) + '\n')

    def test_the_forts_work_since_the_last_page_in_plain_sentences(self):
        self.write('diary.jsonl', [{'written_at': 100, 'text': 'x'}])
        self.write('history.jsonl', [
            {'time': 50, 'event': 'room_progress', 'room': 'homes1', 'status': 'done'},  # Before the page.
            {'time': 150, 'event': 'room_progress', 'room': 'guild_streets', 'status': 'done'},
            {'time': 151, 'event': 'room_progress', 'room': 'civic_dump2', 'status': 'done'},
            {'time': 152, 'event': 'direct_jobs', 'jobs': {}},  # Not for a page.
            {'time': 153, 'event': 'volunteers_joined', 'names': ['Tobul Sashasbomrek "Rushedwhip", Planter',
                                                                  'Zaneg Inethzareth "Citydesert", Mason']},
            {'time': 154, 'event': 'memorial_placed', 'name': 'Ustuth Bomrekabir'},
            {'time': 155, 'event': 'room_progress', 'room': 'civic_dump2', 'status': 'done'}])  # Said once.
        self.assertEqual(fw.works(self.d), [
            "Finished: the guild floor's streets.",
            'Finished: a refuse stockpile.',
            'Tobul Sashasbomrek and Zaneg Inethzareth joined the volunteers to drill, longing for training or a fight.',
            'A memorial slab to Ustuth Bomrekabir was set up in the hall of the dead.'])

    def test_nothing_written_yet_and_no_history(self):
        self.assertEqual(fw.works(self.d), [])

    def test_room_words(self):
        self.assertEqual(fw.room_words('city_library'), "the city's library")
        self.assertEqual(fw.room_words('civic_guild3'), 'a guildhall')
        self.assertEqual(fw.room_words('odd_room7'), 'odd room')


if __name__ == '__main__':
    unittest.main()
