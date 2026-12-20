import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path

import fortress_resilience as fr
import fortress_tribunal as ft


class NamedVampireTest(unittest.TestCase):
    def test_the_game_named_vampire_is_found_out_and_expelled(self):
        d = Path(tempfile.mkdtemp())
        threats = [{'id': 18963, 'name': 'Iteb Zoniton "Helmshall", Trapper vampire', 'role': 'vampire', 'citizen': True}]
        self.assertEqual(fr.reveal_open(d, threats, 275, 330000), ['18963'])
        rev = json.loads((d / 'revelations.json').read_text(encoding='utf-8'))['revealed']
        self.assertEqual(rev['18963']['role'], 'vampire')
        self.assertEqual(rev['18963']['how'], 'the game names them a vampire')
        self.assertIn(18963, fr.unfit({}, d))
        seen = {'18963': {'alive': True, 'citizen': True}}
        self.assertEqual(ft.proclaimed_exiles([18963], rev, seen, {}), [18963])

    def test_the_lua_reads_the_title_not_the_nickname(self):
        src = (Path(__file__).resolve().parent.parent / 'lua' / 'resilience.lua').read_text(encoding='utf-8')
        self.assertIn("title:find('vampire')", src)
        self.assertIn("gsub('%b\"\"','')", src)


if __name__ == '__main__':
    unittest.main()
