import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

import fortress_deep as fd

ROOT = Path(__file__).resolve().parent.parent
DEF = (ROOT / 'lua' / 'defence.lua').read_text(encoding='utf-8')
PW = (ROOT / 'lua' / 'pause_watch.lua').read_text(encoding='utf-8')
SK = (ROOT / 'harness' / 'fortress_skills.py').read_text(encoding='utf-8')


class CavernFightTest(unittest.TestCase):
    """0.100.285: the caverns are open; the squads fight what comes up (owner, 2026-12-20 10:43)."""

    def test_cavern_not_shut(self):
        self.assertFalse(fd.CAVERN_SHUT)
        self.assertIn('p.cavern_shut=not open', DEF)       # 0.100.459: the squads' strength decides (owner, 2026-12-23)
        self.assertIn('war_squads=WAR_SQUADS, war_kit=WAR_KIT', SK)

    def test_seals_open_unless_dust(self):
        part = DEF.split('0.100.285: the cavern is open again', 1)[1].split('0.100.252', 1)[0]
        self.assertIn('local foul_seen=next(dusty)~=nil', DEF)
        self.assertIn('h.door_flags.forbidden=false', part)
        self.assertIn('if sp.door and p.cavern_shut then', DEF)

    def test_beast_arrival_locks_nothing_unless_foul(self):
        part = PW.split('0.100.285', 1)[1]
        self.assertIn("text:find('forgotten beast',1,true)", part)
        self.assertIn("if foul then", part)
        self.assertLess(PW.index('local beast_below'), PW.index("elseif not job_report and (text:find('has come!'"))


if __name__ == '__main__':
    unittest.main()
