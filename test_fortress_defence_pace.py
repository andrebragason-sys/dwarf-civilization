import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parent / 'fortress_skills.py').read_text(encoding='utf-8')


class DefencePaceTest(unittest.TestCase):
    def test_fast_while_a_beast_is_about(self):
        self.assertIn("(memory.get('last') or {}).get('beast_about')", SRC)
        self.assertIn('due(memory, now, 100 if fast else 300)', SRC)


if __name__ == '__main__':
    unittest.main()
