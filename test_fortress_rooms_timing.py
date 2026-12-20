import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RP = (ROOT / 'fortress_rooms.py').read_text(encoding='utf-8')
RL = (ROOT / 'rooms.lua').read_text(encoding='utf-8')


class RoomsTimingTest(unittest.TestCase):
    """0.100.289: the rooms pass reports how long it held the game, and why."""

    def test_timing(self):
        self.assertIn("result['timing'] = {'wall'", RP)
        self.assertIn("controller.loop.event('rooms_slow'", RP)
        self.assertIn("out.decode_secs=rawget(_G,'claude_rooms_decode')", RL)
        self.assertTrue(RL.startswith("rawset(_G,'claude_rooms_t0',os.clock())"))


if __name__ == '__main__':
    unittest.main()
