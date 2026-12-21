"""The hold's officers at their posts (0.100.336)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_officers as fo


class OfficersTest(unittest.TestCase):
    def test_reports_and_remembers_who_was_freed(self):
        c = SimpleNamespace(a={'skills': {}}, steward=MagicMock(), loop=MagicMock(), dry_run=False)
        c.steward._run.return_value = ('OFFICERS_RESULT:{"big": true, "citizens": 162, "let_go": [], "officers": ['
                                       '{"id": 7, "post": "manager", "name": "Endok, manager", "changed": true}]}')
        with patch.object(fo, 'idle', return_value=False), patch.object(fo, 'due', return_value=True):
            self.assertEqual(fo.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': 1}),
                             'Officers: Endok the manager now keep to their posts and do no other work.')
        self.assertEqual(c.a['skills']['officers']['freed'], [7])

    def test_lua_keeps_the_healing_labours_and_the_threshold(self):
        lua = (fo.ROOT / 'lua' / 'officers.lua').read_text(encoding='utf-8')
        self.assertIn("'DIAGNOSE','SURGERY','BONE_SETTING','SUTURING','DRESSING_WOUNDS'", lua)
        self.assertIn('only_do_assigned_jobs=true', lua)
        self.assertEqual(fo.MIN_CITIZENS, 25)


if __name__ == '__main__':
    unittest.main()
