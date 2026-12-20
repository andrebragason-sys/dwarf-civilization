import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from fortress_chronicle import Chronicle
from fortress_scribe import Scribe, request_chapters, request_diary, step, trim, words
from fortress_story import Diary, Saga

YEAR = 403200


class Loop:
    def __init__(self, directory):
        self.directory, self.events, self.memory = directory, [], {}

    def event(self, kind, **fields):
        self.events.append((kind, fields))

    def save(self):
        pass


class Client:
    def __init__(self, text='I counted the barrels myself today.'):
        self.text, self.calls = text, 0

    def chat(self, **kwargs):
        self.calls += 1
        return SimpleNamespace(message=SimpleNamespace(content=self.text))


def controller(directory, client=None):
    loop = Loop(directory)
    c = SimpleNamespace(loop=loop, saga=Saga(directory), diary=Diary(directory), chronicle=Chronicle(directory),
                        scribe=Scribe(directory, wait_minutes=45), a={}, tell_story=False, _writing=None,
                        writer_model=None, deliver_chronicle=False,
                        steward=SimpleNamespace(model='test', client=lambda timeout=180: client or Client()))

    def write(name, work, commit, fail=None):
        try:
            return commit(work())
        except Exception:
            if fail:
                fail()
            raise
    c.write = write
    return c


def settle(scribe):
    """Finished stories count once their file is two seconds old."""
    for path in scribe.done.glob('*.md'):
        os.utime(path, (time.time() - 5, time.time() - 5))


def diary_job(kind='entry', tick=1200, cursor=3):
    return {'kind': kind, 'year': 255, 'tick': tick, 'cursor': cursor,
            'payload': {'date': '2 Granite, year 255', 'events_since_last_entry': ['Urist the mason joined the fortress.'],
                        'drink': 40, 'job_code': 'ConstructThrone'}}


class ScribeTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.directory = Path(self.folder.name)
        self.c = controller(self.directory)

    def test_a_diary_request_is_queued_once_and_moves_the_diary_on(self):
        request_diary(self.c, diary_job())
        request_diary(self.c, diary_job())  # The same moment again: nothing new.
        waiting = self.c.scribe.waiting()
        self.assertEqual([r['id'] for r in waiting], ['entry-255-001200'])
        self.assertEqual(self.c.saga.data['diary_cursor'], 3)
        self.assertEqual(self.c.saga.data['last_entry_at'], 255 * YEAR + 1200)
        # The writer sees plain words, never the game's codes.
        self.assertEqual(waiting[0]['facts']['job_code'], 'making a chair')
        self.assertFalse(self.c.diary.entries())  # Nothing is written until the story arrives.

    def test_a_story_from_claude_is_committed_like_any_diary_entry(self):
        request_diary(self.c, diary_job('dispatch'))
        (self.c.scribe.done / 'dispatch-255-001200.md').write_text('Urist arrived today. I am glad of a mason.', encoding='utf-8')
        self.assertIsNone(step(self.c, {}))  # Not settled yet: the file may still be being written.
        settle(self.c.scribe)
        self.assertIn('written by Claude', step(self.c, {}))
        entry = self.c.diary.entries()[0]
        self.assertEqual((entry['kind'], entry['text']), ('dispatch', 'Urist arrived today. I am glad of a mason.'))
        self.assertIn('Urist arrived', (self.directory / 'dispatches.md').read_text(encoding='utf-8'))
        self.assertFalse(self.c.scribe.waiting())
        archived = json.loads((self.c.scribe.archive / 'dispatch-255-001200.json').read_text(encoding='utf-8'))
        self.assertEqual(archived['written_by'], 'claude')
        self.assertFalse((self.c.scribe.done / 'dispatch-255-001200.md').exists())

    def test_a_late_story_never_moves_the_diary_back(self):
        from unittest import mock
        with mock.patch('fortress_chronicler.story_rules', return_value=(0, True)):  # Every entry is asked for.
            request_diary(self.c, diary_job(tick=1200, cursor=3))
            request_diary(self.c, diary_job(tick=40000, cursor=9))
        (self.c.scribe.done / 'entry-255-001200.md').write_text('I write of the first week.', encoding='utf-8')
        settle(self.c.scribe)
        step(self.c, {})
        self.assertEqual(self.c.saga.data['diary_cursor'], 9)
        self.assertEqual(self.c.saga.data['last_entry_at'], 255 * YEAR + 40000)

    def test_an_overlong_story_is_sent_back_then_trimmed(self):
        request_diary(self.c, diary_job())
        long_text = ' '.join(['I counted one more barrel.'] * 80)  # 400 words; the limit is 220.
        done = self.c.scribe.done / 'entry-255-001200.md'
        for attempt in (1, 2):
            done.write_text(long_text, encoding='utf-8')
            settle(self.c.scribe)
            step(self.c, {})
            record = self.c.scribe.waiting()[0]
            self.assertEqual(len(record['rejected']), attempt)
            self.assertIn('limit is 220', record['rejected'][-1]['problems'][0])
            self.assertFalse(done.exists())
        done.write_text(long_text, encoding='utf-8')  # Third time: accepted, cut at a sentence.
        settle(self.c.scribe)
        step(self.c, {})
        self.assertLessEqual(words(self.c.diary.entries()[0]['text']), 220)
        self.assertTrue(self.c.diary.entries()[0]['text'].endswith('barrel.'))

    def test_an_unanswered_request_falls_back_to_the_local_model(self):
        client = Client()
        self.c = controller(self.directory, client)
        request_diary(self.c, diary_job())
        step(self.c, {})
        self.assertEqual(client.calls, 0)  # Still within the wait.
        record = self.c.scribe.waiting()[0]
        record['requested_at'] = time.time() - 46 * 60
        self.c.scribe.path(record['id']).write_text(json.dumps(record), encoding='utf-8')
        message = step(self.c, {})
        self.assertEqual(client.calls, 1)
        self.assertIn('the local model', message)
        self.assertEqual(self.c.diary.entries()[0]['text'], 'I counted the barrels myself today.')
        self.assertIn('story_fallback', [name for name, _ in self.c.loop.events])
        self.assertFalse(self.c.scribe.waiting())

    def test_a_story_nobody_can_write_is_closed_with_an_event(self):
        self.c = controller(self.directory, Client(''))  # The local model answers with nothing.
        request_diary(self.c, diary_job())
        record = self.c.scribe.waiting()[0]
        record['requested_at'] = time.time() - 46 * 60
        self.c.scribe.path(record['id']).write_text(json.dumps(record), encoding='utf-8')
        for _ in range(2):
            with self.assertRaises(ValueError):
                step(self.c, {})
        self.assertFalse(self.c.scribe.waiting())
        self.assertIn('story_abandoned', [name for name, _ in self.c.loop.events])

    def test_every_due_chapter_is_queued_and_committed_to_the_chronicles(self):
        chronicle = self.c.chronicle
        chronicle.data.update(fortress=['save', 1], pending=['254-2', 254])
        chronicle.data['years']['254'] = {'first_tick': 0, 'last_tick': YEAR - 1, 'omitted_samples': 0,
                                          'samples': [{'tick': 210000, 'citizens': 18}, {'tick': 400000, 'citizens': 19}],
                                          'events': [{'year': 254, 'id': 1, 'tick': 250000, 'text': 'A caravan arrived.'}]}
        request_chapters(self.c, {'save': 'save', 'site': 1})
        request_chapters(self.c, {'save': 'save', 'site': 1})  # Already waiting: not queued twice.
        waiting = {r['id']: r for r in self.c.scribe.waiting()}
        self.assertEqual(sorted(waiting), ['season-254-2', 'year-254'])
        self.assertEqual(waiting['season-254-2']['facts']['season'], 'autumn')
        self.assertEqual(len(waiting['season-254-2']['facts']['samples']), 1)  # Only the autumn's.
        (self.c.scribe.done / 'season-254-2.md').write_text('The Caravan\n\nA caravan arrived in autumn.', encoding='utf-8')
        (self.c.scribe.done / 'year-254.md').write_text('No title, one line only.', encoding='utf-8')
        settle(self.c.scribe)
        step(self.c, {})
        self.assertEqual((chronicle.directory / 'season-254-2.txt').read_text(encoding='utf-8'),
                         'The Caravan\n\nA caravan arrived in autumn.')
        self.assertEqual(chronicle.data['pending'], [254])  # The year is still waiting: it was sent back.
        self.assertIn('title', self.c.scribe.waiting()[0]['rejected'][0]['problems'][0])

    def test_pages_from_dwarves_are_kept_apart_from_the_overseers_diary(self):
        import fortress_lore
        self.c.tell_story = True
        self.c.history = SimpleNamespace(predecessors=lambda s: [], data={})
        self.c.lessons = SimpleNamespace(data={'lessons': []})
        self.c.diary.commit(self.c.saga, diary_job(tick=210000), 'I counted the barrels.')
        fortress_lore.commit_story(self.c, {'kind': 'voice', 'job': {
            'year': 255, 'tick': 220000, 'author': 'Urist the mason', 'payload': {'date': '15 Limestone, year 255'}}},
            'I cut stone.', 'Claude')
        self.c.chronicle.data.update(fortress=['save', 1], pending=['255-2'])
        self.c.chronicle.data['years']['255'] = {'first_tick': 0, 'last_tick': YEAR - 1, 'omitted_samples': 0,
                                                 'samples': [], 'events': []}
        request_chapters(self.c, {'save': 'save', 'site': 1, 'year': 255, 'tick': 310000})
        facts = self.c.scribe.waiting()[0]['facts']
        self.assertEqual(facts['overseer_diary'], ['2 Granite, year 255: I counted the barrels.'])
        self.assertEqual(facts['pages_from_the_dwarves'], ['15 Limestone, year 255, by Urist the mason: I cut stone.'])

    def test_trim_keeps_whole_sentences(self):
        self.assertEqual(trim('One two three. Four five six. Seven eight nine.', 7), 'One two three. Four five six.')


class QueueScriptTests(unittest.TestCase):
    def test_feelings_reach_the_writer_in_plain_words(self):
        import story_queue
        facts = {'author': {'recent_feelings': ['bliss about diningquality', 'anything about none',
                                                'interest about admirearrangedbuilding', 'dejection about lacktables',
                                                'pleasure about witnessfight', 'fear about zzzunknown']},
                 'events': ['bliss about diningquality']}
        shown = story_queue.reader_words(facts)
        self.assertEqual(shown['author']['recent_feelings'], [
            'bliss about the quality of the dining hall', 'interest about admiring a well-arranged room',
            'dejection about the lack of tables', 'pleasure about witness fight', 'fear about zzzunknown'])
        self.assertEqual(shown['events'], ['bliss about diningquality'])  # Only feelings are touched.

    def test_the_writers_script_lists_shows_and_saves(self):
        import importlib
        import io
        from contextlib import redirect_stdout
        from unittest.mock import patch
        import story_queue
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            c = controller(root / 'fort-progress')
            request_diary(c, diary_job())
            with patch.object(story_queue, 'ROOT', root):
                out = io.StringIO()
                with redirect_stdout(out):
                    story_queue.main(['story_queue.py', 'list'])
                self.assertIn('entry-255-001200 | entry | 2 Granite, year 255 | fort folder: fort-progress', out.getvalue())
                out = io.StringIO()
                with redirect_stdout(out):
                    story_queue.main(['story_queue.py', 'show', 'entry-255-001200'])
                shown = json.loads(out.getvalue())
                self.assertNotIn('job', shown)
                self.assertIn('overseer', shown['brief'])
                with patch('sys.stdin', io.StringIO(' '.join(['word'] * 300))), self.assertRaises(SystemExit):
                    story_queue.main(['story_queue.py', 'put', 'entry-255-001200'])
                with patch('sys.stdin', io.StringIO('I am glad of a mason.')), redirect_stdout(io.StringIO()):
                    story_queue.main(['story_queue.py', 'put', 'entry-255-001200'])
                out = io.StringIO()
                with redirect_stdout(out):
                    story_queue.main(['story_queue.py', 'list'])
                self.assertIn('NOTHING WAITING', out.getvalue())
            settle(c.scribe)
            step(c, {})
            self.assertEqual(c.diary.entries()[0]['text'], 'I am glad of a mason.')


if __name__ == '__main__':
    unittest.main()
