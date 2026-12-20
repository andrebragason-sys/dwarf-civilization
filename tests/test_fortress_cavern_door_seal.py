import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEF = (ROOT / 'lua' / 'defence.lua').read_text(encoding='utf-8')
PW = (ROOT / 'lua' / 'pause_watch.lua').read_text(encoding='utf-8')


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
        # 0.100.285: locked while the cavern is shut (unless citizens are let home), a wild creature is near, or a
        # dust or gas beast is in sight.
        self.assertIn('local near=(p.cavern_shut and not let_home) or inside_wild or foul_seen', DEF)

    def test_every_seal_always_locked(self):
        self.assertIn('local lock=foul_seen or (p.cavern_shut and not (let_home and sp.door))', DEF)
        self.assertNotIn(' if beast and p.act then', DEF)


if __name__ == '__main__':
    unittest.main()
