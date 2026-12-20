import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RP = (ROOT / 'harness' / 'fortress_rooms.py').read_text(encoding='utf-8')
RL = (ROOT / 'lua' / 'rooms.lua').read_text(encoding='utf-8')


class RoomsTimingTest(unittest.TestCase):
    """0.100.289: the rooms pass reports how long it held the game, and why."""

    def test_timing(self):
        self.assertIn("result['timing'] = {'wall'", RP)
        self.assertIn("controller.loop.event('rooms_slow'", RP)
        self.assertIn("out.decode_secs=rawget(_G,'claude_rooms_decode')", RL)
        self.assertTrue(RL.startswith("rawset(_G,'claude_rooms_t0',os.clock())"))


class DoneRoomsPacedTest(unittest.TestCase):
    """0.100.290: finished rooms are rechecked a few at a time."""

    def test_constants_and_rule(self):
        import fortress_rooms as fr
        self.assertEqual(fr.DONE_PER_PASS, 20)
        self.assertEqual(fr.DONE_RECHECK, 1200)
        self.assertIn("if status == 'done' and name not in done_due:", RP)


if __name__ == '__main__':
    unittest.main()
