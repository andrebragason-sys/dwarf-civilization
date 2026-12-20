import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / 'lua' / 'justice.lua').read_text(encoding='utf-8')


class JailRetireSafeTest(unittest.TestCase):
    def test_a_chain_named_by_a_sentence_is_kept(self):
        held = SRC.split('local function held_in(z)', 1)[1].split('\nend', 1)[0]
        self.assertIn('pu.chain==b.id', held)
        self.assertIn('pu.prison_counter>0 and pu.chain<0', held)


if __name__ == '__main__':
    unittest.main()
