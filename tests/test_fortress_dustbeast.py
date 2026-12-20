import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.198: dust and gas beasts are never met in melee; the cavern seals lock while a beast is about."""
import unittest
from pathlib import Path

import fortress_deep

ROOT = Path(__file__).resolve().parent.parent
DEF = (ROOT / 'lua' / 'defence.lua').read_text(encoding='utf-8')
PW = (ROOT / 'lua' / 'pause_watch.lua').read_text(encoding='utf-8')


class DustTests(unittest.TestCase):
    def test_defence_skips_dusty_targets(self):
        self.assertIn("dusty[u.id]=true", DEF)
        self.assertIn("if not dusty[id] then", DEF)
        self.assertIn("claude_cavern_seals", DEF)

    def test_reflex_locks_cavern_seals(self):
        self.assertIn("claude_cavern_seals", PW)

    def test_entrance_shut_while_a_beast_is_about(self):
        skills = {'defence': {'status': 'ready', 'last': {'shut_out': [], 'beast_about': True}}}
        with unittest.mock.patch.object(fortress_deep, 'slayers_present', return_value=True):
            self.assertFalse(fortress_deep.entrance_open(skills))


    def test_a_shut_out_dust_beast_sounds_no_alarm(self):
        # 0.100.218: Nitig Kekimoggez, a dusty forgotten beast behind the locked cavern seal, kept 189 dwarves inside.
        block = DEF.split('if kind and not reachable(u) then', 1)[1].split('kind=nil', 1)[0]
        self.assertIn('dusty[u.id]=nil', block)

import unittest.mock  # noqa: E402


if __name__ == '__main__':
    unittest.main()
