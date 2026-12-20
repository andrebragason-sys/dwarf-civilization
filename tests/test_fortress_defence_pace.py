import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / 'harness' / 'fortress_skills.py').read_text(encoding='utf-8')


class DefencePaceTest(unittest.TestCase):
    def test_fast_while_a_beast_is_about(self):
        self.assertIn("(memory.get('last') or {}).get('beast_about')", SRC)
        self.assertIn('due(memory, now, 100 if fast else 300)', SRC)

    def test_an_announced_beast_wakes_the_defence(self):
        self.assertIn("'has come' in str(a.get('text')", SRC)
        self.assertIn("memory['checked_at'] = None", SRC)


if __name__ == '__main__':
    unittest.main()
