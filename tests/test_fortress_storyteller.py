import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import fortress_storyteller as st


class StorytellerTests(unittest.TestCase):
    def test_prompts_join_role_guide_and_fact_rules(self):
        entry, chronicle = st.system_prompt('entry'), st.system_prompt('chronicle')
        for prompt in (entry, chronicle, st.system_prompt('dispatch')):
            self.assertIn('Tell the story of this fort', prompt)
            self.assertIn('Rules that override the storytelling guide', prompt)
            self.assertNotIn('name: fortress-storyteller', prompt)  # Front matter is dropped.
        self.assertIn('Boatmurdered', chronicle)  # The readings go to the chronicle only.
        self.assertNotIn('Boatmurdered', entry)
        self.assertNotIn('youtube.com', chronicle)
        with self.assertRaises(ValueError):
            st.system_prompt('poem')

    def test_a_dropped_in_skill_package_wins(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / 'fortress-storyteller.skill'
            with zipfile.ZipFile(package, 'w') as z:
                z.writestr('fortress-storyteller/SKILL.md', '---\nname: x\n---\n# Newer voice\nBe brief.\n')
            with patch.object(st, 'SKILL_FILE', package):
                self.assertEqual(st.guide(), '# Newer voice\nBe brief.')


if __name__ == '__main__':
    unittest.main()
