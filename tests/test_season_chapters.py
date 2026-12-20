import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from fortress_chronicle import SEASON, Chronicle, chapter


def snap(year, tick):
    return {'save': 's', 'site': 1, 'year': year, 'tick': tick, 'citizens': 7, 'reports': []}


class SeasonChapterTests(unittest.TestCase):
    def test_each_season_gets_a_chapter_and_the_new_year_the_long_chronicle(self):
        with tempfile.TemporaryDirectory() as folder:
            c = Chronicle(Path(folder))
            c.capture(snap(254, 10))
            c.capture(snap(254, SEASON + 5))          # Spring ended.
            c.capture(snap(254, 3 * SEASON + 5))      # Summer and autumn ended.
            c.capture(snap(255, 5))                   # The new year: the long chronicle (it tells winter).
            self.assertEqual(c.data['pending'], ['254-0', '254-1', '254-2', 254])

    def test_a_chapter_is_short_and_the_chronicle_long(self):
        with tempfile.TemporaryDirectory() as folder:
            c = Chronicle(Path(folder))
            c.capture(snap(254, 10))
            c.capture(snap(254, SEASON + 5))
            job = c.prepare_pending()
            self.assertEqual((job['kind'], job['payload']['season']), ('season', 'spring'))
            self.assertTrue(job['path'].endswith('season-254-0.txt'))
            client = MagicMock()
            client.chat.return_value.message.content = 'word ' * 600
            with self.assertRaises(ValueError):  # Over 500 words for a season.
                Chronicle.compose(client, 'm', job)
            self.assertIn('200 to 450 words', client.chat.call_args.kwargs['messages'][0]['content'])
            client.chat.return_value.message.content = 'Title\n' + 'word ' * 300
            c.commit(job, Chronicle.compose(client, 'm', job))
            self.assertEqual(c.data['pending'], [])
            self.assertEqual(chapter(254), ('year', 254, None))



class BlogChapterTests(unittest.TestCase):
    def test_chapters_sit_on_the_game_clock_and_the_year_comes_after_its_seasons(self):
        from unittest.mock import patch
        import fortress_blog
        with tempfile.TemporaryDirectory() as folder:
            chronicles = Path(folder) / 'chronicles'
            chronicles.mkdir()
            (chronicles / 'season-254-0.txt').write_text('Mud and Hope\nThe miners dug.', encoding='utf-8')
            (chronicles / 'year-254.txt').write_text('The Year of Stone\nA long tale.', encoding='utf-8')
            with patch('fortress_blog.fort_directories', return_value=[Path(folder)]):
                cards = sorted(fortress_blog.chronicle_cards([], 'x'), key=lambda pair: pair[0])
        self.assertIn('Spring of year 254', cards[0][1])
        self.assertIn('<h4>Mud and Hope</h4>', cards[0][1])
        self.assertIn('Chronicle of year 254', cards[1][1])


if __name__ == '__main__':
    unittest.main()
