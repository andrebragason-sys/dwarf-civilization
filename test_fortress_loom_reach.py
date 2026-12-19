import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DJ = (ROOT / 'direct_jobs.lua').read_text(encoding='utf-8')


class LoomReachTest(unittest.TestCase):
    """0.100.273: weaving jobs only for thread a loom can walk to."""

    def test_thread_counted_only_when_reachable(self):
        part = DJ.split('0.100.273', 1)[1].split('0.100.239', 1)[0]
        self.assertIn('workshop_type.Loom', part)
        self.assertIn('getWalkableGroup', part)
        self.assertIn('and reach(i) then', part)
        self.assertIn('next(loom_groups)==nil', part)


if __name__ == '__main__':
    unittest.main()
