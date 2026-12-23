import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
"""0.100.459, the owner's rule for war (2026-12-23 09:18): four full squads at three quarters of their kit keep the depths open; a threat is
met by as many squads as it asks for, gathered first and striking together."""
import json
import shutil
import subprocess
import unittest
from types import SimpleNamespace
from unittest import mock

import fortress_depthway as dw
import fortress_skills as fs

ROOT = fs.ROOT


class War(unittest.TestCase):
    @unittest.skipUnless(shutil.which('texlua') or shutil.which('lua'), 'no Lua here')
    def test_gather_then_strike_together(self):
        run = subprocess.run([shutil.which('texlua') or shutil.which('lua'), str(ROOT / 'tests' / 'war_run.lua'), str(ROOT)], capture_output=True, text=True)
        got = [line.split() for line in run.stdout.splitlines()]
        self.assertEqual(got, [['kit', '100', '50', 'ready', '3'], ['need', '1', '4', '4'], ['state', 'muster', 'sent', '4', 'muster', 'true'],
                               ['order', 'move', '1'], ['waiting', 'muster', '0', '40'], ['charge', 'attack', 'gathered', 'kill', '1', 'kill'],
                               ['over', 'true', '0', 'gathered'], ['small', '1', 'muster'], ['inside', 'attack']], run.stderr)

    def test_the_rule_is_the_owners(self):
        self.assertEqual((fs.WAR_SQUADS, fs.WAR_KIT), (4, 75))
        self.assertLess(fs.DEFENCE_SOURCE.index('function WAR.lead'), fs.DEFENCE_SOURCE.index('WAR.lead(ids'))

    def test_what_happens_is_told(self):
        told = []
        c = SimpleNamespace(loop=SimpleNamespace(event=lambda k, **d: told.append(k)))
        fs.war_told(c, {'depths_open': False}, {'depths_open': True, 'war': {'ready': 4}})
        fs.war_told(c, {}, {'war': {'state': 'muster', 'sent': 3, 'threat': 'a great beast'}})
        fs.war_told(c, {'war': {'state': 'muster'}}, {'war': {'state': 'attack', 'sent': 3}, 'war_over': {'squads': 3}})
        self.assertEqual(told, ['depths_opened', 'squads_mustered', 'squads_charged', 'war_over'])

    def test_steps_are_built_only_while_the_depths_are_open(self):
        asked = []
        run = lambda kind, code: asked.append(code) or 'DEPTHWAY_RESULT:' + json.dumps({'status': 'placed', 'top': 37, 'left': 3})
        c = SimpleNamespace(a={'skills': {'rooms': {'mine_seal_at': {'x': 1, 'y': 1, 'z': 39}}, 'defence': {'last': {'depths_open': False}}}},
                            steward=SimpleNamespace(_run=run), loop=SimpleNamespace(event=lambda *a, **k: None, save=lambda: None))
        with mock.patch.object(dw, 'idle', return_value=False):
            dw.step(c, {'save': 's', 'site': 1, 'year': 1, 'tick': 0})
            self.assertEqual(asked, [])
            c.a['skills']['defence']['last']['depths_open'] = True
            dw.step(c, {'save': 's', 'site': 1, 'year': 1, 'tick': 0})
            self.assertEqual(len(asked), 1)


if __name__ == '__main__':
    unittest.main()
