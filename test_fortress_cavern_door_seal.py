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


if __name__ == '__main__':
    unittest.main()
