import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.84: one launcher starts or continues a fort in the right folder."""
import json
import tempfile
import unittest
from pathlib import Path

import fortress_whichfort as w

FORT = {'world': 'Intelligent Arc', 'site': 2191, 'name': 'Bronzegate', 'native': 'Zasitbel', 'save': 'region1', 'year': 271}


class WhichFort(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_fort_gets_its_own_folder_and_is_current(self):
        folder, new = w.choose(FORT, self.root)
        self.assertTrue(new)
        self.assertEqual(folder.name, 'bronzegate-progress')
        self.assertEqual((self.root / 'autonomy-runtime' / 'current-fort.txt').read_text(), 'bronzegate-progress')
        current = json.loads((self.root / 'autonomy-runtime' / 'current-fort.json').read_text(encoding='utf-8'))
        self.assertEqual((current['folder'], current['site'], current['new']), ('bronzegate-progress', 2191, True))
        self.assertEqual(w.current_folder(self.root), folder)

    def test_same_fort_continues_even_from_an_autosave(self):
        first, _ = w.choose(FORT, self.root)
        again, new = w.choose(dict(FORT, save='autosave 2'), self.root)
        self.assertEqual((again, new), (first, False))
        self.assertEqual(json.loads((first / 'fort.json').read_text(encoding='utf-8'))['saves'], ['region1', 'autosave 2'])

    def test_older_folder_is_recognised_by_name_and_site(self):
        old = self.root / 'phantomstandard-progress'
        old.mkdir()
        (old / 'progress.json').write_text(json.dumps({'fortress': ['autosave 1', 2190]}))
        fort = dict(FORT, name='Phantomstandard', site=2190)
        folder, new = w.choose(fort, self.root)
        self.assertEqual((folder, new), (old, False))
        self.assertTrue((old / 'fort.json').exists())

    def test_same_name_in_another_world_gets_a_new_folder(self):
        w.choose(FORT, self.root)
        folder, new = w.choose(dict(FORT, world='Other Lands', site=7), self.root)
        self.assertTrue(new)
        self.assertEqual(folder.name, 'bronzegate-other-lands-progress')

    def test_old_folder_with_another_site_is_not_taken(self):
        old = self.root / 'bronzegate-progress'
        old.mkdir()
        (old / 'progress.json').write_text(json.dumps({'fortress': ['region1', 99]}))
        folder, new = w.choose(FORT, self.root)
        self.assertTrue(new)
        self.assertNotEqual(folder, old)

    def test_launcher_uses_the_chosen_folder(self):
        cmd = (Path(__file__).resolve().parent.parent / 'Keep Dwarf Civilization Running.cmd').read_text(encoding='utf-8')
        self.assertIn('fortress_whichfort.py', cmd)
        self.assertIn('--state-dir forts\\%FORT%', cmd)
        self.assertNotIn('play-progress', cmd)


if __name__ == '__main__':
    unittest.main()
