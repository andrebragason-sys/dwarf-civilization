import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.196: the pause watcher's reflex answers arrivals, never a siege operator's job report."""
import re
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / 'lua' / 'pause_watch.lua').read_text(encoding='utf-8')


class ReflexTests(unittest.TestCase):
    def test_no_bare_siege_match(self):
        self.assertNotIn("text:find('siege',1,true)", SRC)
        self.assertIn("laying siege", SRC)

    def test_job_reports_ignored(self):
        self.assertIn("' cancels '", SRC)
        self.assertIn("', siege'", SRC)


if __name__ == '__main__':
    unittest.main()
