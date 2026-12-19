import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEF = (ROOT / 'defence.lua').read_text(encoding='utf-8')
PW = (ROOT / 'pause_watch.lua').read_text(encoding='utf-8')


class CavernDoorSealTest(unittest.TestCase):
    def test_doors_near_the_cavern_are_seals(self):
        part = DEF.split('0.100.249', 1)[1].split("rawset(_G,'claude_cavern_seals'", 1)[0]
        self.assertIn('buildings.other.DOOR', part)
        self.assertIn('feature_global', part)
        self.assertIn('door=true', part)

    def test_the_pause_watcher_locks_doors_too(self):
        self.assertIn('df.building_type.Door', PW.split('claude_cavern_seals', 1)[1][:400])

    def test_a_wild_creature_locks_the_door(self):
        part = DEF.split('0.100.252', 1)[1].split('out.beast_about', 1)[0]
        self.assertIn('isTame', part)
        self.assertIn('civ_id<0', part)
        self.assertIn('sp.door', part)
        self.assertIn('inside_wild', part)

    def test_cavern_doors_always_locked(self):
        # 0.100.272: locked unless citizens are shut out on cavern ground and no beast is about.
        self.assertIn('local near=(not let_home) or inside_wild', DEF)

    def test_every_seal_always_locked(self):
        self.assertIn('0.100.259: every cavern seal is locked at all times', DEF)
        self.assertNotIn(' if beast and p.act then', DEF)


if __name__ == '__main__':
    unittest.main()
