"""Owner 2026-12-21 12:33: the chronicler builds the website, not the overseer (0.100.317)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class OverseerDoesNotBuildSiteTest(unittest.TestCase):
    def test_overseer_never_renders_the_blog(self):
        source = (ROOT / 'harness' / 'fortress_autonomy.py').read_text(encoding='utf-8')
        self.assertNotIn('fortress_blog', source)
        self.assertIn('fortress_live.ensure_syncer()', source)

    def test_the_chronicler_still_renders_it(self):
        source = (ROOT / 'harness' / 'fortress_watch.py').read_text(encoding='utf-8')
        self.assertIn('from fortress_blog import render', source)


if __name__ == '__main__':
    unittest.main()
