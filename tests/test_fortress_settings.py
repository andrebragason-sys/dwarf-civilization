import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""Chronicle-only settings (fortress_settings): defaults, story amounts, the local wait, page trimming."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fortress_settings


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / 'chronicle-settings.json'
        self.patch = mock.patch.object(fortress_settings, 'PATH', self.path)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.folder.cleanup()

    def test_defaults_match_the_owners_way(self):
        self.assertFalse(fortress_settings.exists())
        values = fortress_settings.load()
        self.assertEqual(values['mode'], 'full')
        self.assertEqual(values['writer'], 'claude')
        self.assertFalse(fortress_settings.chronicle_only())
        self.assertEqual(fortress_settings.fallback_minutes(), 100000)

    def test_saved_values_and_bad_file(self):
        fortress_settings.save({'mode': 'chronicle', 'writer': 'local', 'stories': 'everything'})
        self.assertTrue(fortress_settings.chronicle_only())
        self.assertEqual(fortress_settings.fallback_minutes(), 5)
        self.assertEqual(fortress_settings.stories()['entry_ticks'], 0)
        self.path.write_text('{broken', encoding='utf-8')
        self.assertEqual(fortress_settings.load()['mode'], 'full')

    def test_both_waits_for_claude_first(self):
        self.assertEqual(fortress_settings.fallback_minutes({'writer': 'both', 'local_wait_minutes': 3}), 10)
        self.assertEqual(fortress_settings.fallback_minutes({'writer': 'both', 'local_wait_minutes': 240}), 240)

    def test_trim_only_in_chronicle_mode(self):
        page = ('<nav><a href="Dwarf Civilization Blog.html">Blog</a><a href="Dwarf Civilization Goals.html">Goals</a>'
                '<a href="Dwarf Civilization Justice.html">Justice</a></nav>')
        self.assertEqual(fortress_settings.trim_ai(page), page)
        fortress_settings.save({'mode': 'chronicle'})
        trimmed = fortress_settings.trim_ai(page)
        self.assertIn('Blog', trimmed)
        self.assertNotIn('Goals', trimmed)
        self.assertNotIn('Justice', trimmed)


if __name__ == '__main__':
    unittest.main()
