import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.302: the wool chain. Two strange moods at Brassvessels demanded yarn cloth the fort could not make; both
dwarves went mad and died of thirst."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WOOL = (ROOT / 'lua' / 'wool.lua').read_text(encoding='utf-8')
MOOD = (ROOT / 'harness' / 'fortress_strangemood.py').read_text(encoding='utf-8')


class WoolTest(unittest.TestCase):
    def test_each_step_a_manager_order_only_when_it_can_be_done(self):
        self.assertIn("if out.shearable>0 and orders.shear==0 then queue('shear',{'ShearCreature'", WOOL)
        self.assertIn("if out.raw_wool>0 and orders.spin==0 then queue('spin',{'SpinThread'", WOOL)
        self.assertIn("if out.yarn>0 and orders.weave==0 and (p.for_mood or out.yarn_cloth<(p.keep or 10)) then", WOOL)
        self.assertIn("material_category={'yarn'}", WOOL)
        self.assertIn("dfhack.run_command,'workorder'", WOOL)

    def test_look_only_queues_nothing(self):
        self.assertIn("if not p.act then table.insert(out.queued,kind..' (look only)') return end", WOOL)

    def test_yarn_is_hair(self):
        self.assertIn("find(':HAIR$')", WOOL)

    def test_strangemood_runs_it_and_weaves_for_a_mood(self):
        self.assertIn("for_mood = any('yarn' in str(w) for m in seen.values() for w in (m.get('short') or []))", MOOD)
        self.assertIn("w = wool(controller.steward, snapshot, True, for_mood)", MOOD)
        self.assertIn("WOOL = (ROOT / 'lua' / 'wool.lua')", MOOD)


if __name__ == '__main__':
    unittest.main()
