"""A trained stand-in for every key job (0.100.368)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import json
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_succession as su


def controller(posts):
    c = SimpleNamespace(a={'skills': {}}, steward=MagicMock(), loop=MagicMock(), dry_run=False)
    c.steward._run.return_value = 'SUCCESSION_RESULT:' + json.dumps({'citizens': 177, 'posts': posts})
    return c


DOCTOR = {'key': 'chief medical dwarf', 'office': 'CHIEF_MEDICAL_DWARF', 'able': 1, 'master': {'id': 1, 'name': 'Degel', 'level': 12},
          'standin': {'id': 2, 'name': 'Alath, Miner', 'level': 0}}


class Succession(unittest.TestCase):
    def go(self, c, citizens, tick=1):
        with patch.object(su, 'idle', return_value=False), patch('fortress_resilience.unfit', return_value=set()):
            return su.step(c, {'save': 's', 'site': 1, 'year': 283, 'tick': tick, 'citizens': citizens})

    def test_only_above_sixty(self):
        c = controller([DOCTOR])
        self.assertIsNone(self.go(c, 60))
        c.steward._run.assert_not_called()
        self.assertIn('chief medical dwarf (Alath)', self.go(c, 61))

    def test_once_begun_losses_do_not_end_it_and_the_same_one_is_kept(self):
        c = controller([DOCTOR])
        self.go(c, 100)
        self.assertIsNone(self.go(c, 40, tick=1 + su.WEEK))     # still run, nobody new to name
        self.assertEqual(c.steward._run.call_count, 2)
        # The kept stand-in is handed to the script (as decimal bytes).
        sent = c.steward._run.call_args[0][1]
        raw = bytes(int(x) for x in sent.split('decode("')[1].split('")')[0].split('\\')[1:]).decode()
        self.assertEqual(json.loads(raw)['keep'], {'chief medical dwarf': 2})

    def test_an_empty_office_goes_to_its_stand_in(self):
        skills = {'succession': {'posts': {'chief medical dwarf': DOCTOR}}}
        state = {'offices': [{'code': 'CHIEF_MEDICAL_DWARF', 'candidates': [{'id': 2}, {'id': 9}]}]}
        self.assertEqual(su.prefer({'CHIEF_MEDICAL_DWARF': 9}, state, skills), {'CHIEF_MEDICAL_DWARF': 2})
        self.assertEqual(su.prefer({'CHIEF_MEDICAL_DWARF': 9}, state, skills, unfit={2}), {'CHIEF_MEDICAL_DWARF': 9})
        self.assertEqual(su.prefer({}, state, skills), {})      # a held office is left alone

    def test_a_school_never_closes_the_only_shop(self):
        self.assertIn('if #shops>=2 then', su.SOURCE)
        self.assertIn('permitted_workers:resize(0) end\n    rec.opened=true', su.SOURCE)


if __name__ == '__main__':
    unittest.main()
