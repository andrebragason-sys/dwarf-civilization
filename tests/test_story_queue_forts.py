import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.304: story_queue finds the queues of forts under forts/ (since the 2026-12-20 layout it saw none, and 241
stories waited unseen while the storyteller was told 'NOTHING WAITING')."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import story_queue


class QueuesTest(unittest.TestCase):
    def test_forts_folder_and_top_level(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'forts' / 'brassvessels-progress' / 'story-queue' / 'pending').mkdir(parents=True)
            (root / 'old-progress' / 'story-queue' / 'pending').mkdir(parents=True)
            (root / 'forts' / 'empty-progress').mkdir(parents=True)
            with mock.patch.object(story_queue, 'ROOT', root):
                found = {p.parent.name for p in story_queue.queues()}
        self.assertEqual(found, {'brassvessels-progress', 'old-progress'})


if __name__ == '__main__':
    unittest.main()
