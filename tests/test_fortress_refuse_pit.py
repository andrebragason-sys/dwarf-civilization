"""0.100.332: once the refuse pit is ready it is the only dump, and nothing is taken out of the world by hand."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fortress_refuse as fr


class RefusePitHandoverTest(unittest.TestCase):
    def test_the_pit_zone_goes_to_the_refuse_pass_once_ready(self):
        seen = {}
        def run(steward, snapshot, act, threat, gate=None, make_dump=False, clean=False, pit_zone=None, stores=(), turn=None):
            seen['pit_zone'] = pit_zone
            return {'dump': {'zones': 6}}
        for phase, want in (('zone', None), ('ready', 48090)):
            c = SimpleNamespace(a={'skills': {'refusepit': {'phase': phase, 'last': {'zone': 48090}}}}, steward=MagicMock(),
                                loop=MagicMock(), dry_run=False)
            with patch.object(fr, 'idle', return_value=False), patch.object(fr, 'due', return_value=True), \
                    patch.object(fr, 'run', side_effect=run):
                fr.step(c, {'save': 's', 'site': 1, 'year': 282, 'tick': 1})
            self.assertEqual(seen['pit_zone'], want)

    def test_lua_stops_removing_when_the_pit_works(self):
        lua = (fr.ROOT / 'lua' / 'refuse.lua').read_text(encoding='utf-8')
        self.assertIn("if p.act and #dumps>0 and not p.pit_zone then", lua)
        self.assertIn("z.spec_sub_flag.active=false", lua)


if __name__ == '__main__':
    unittest.main()
