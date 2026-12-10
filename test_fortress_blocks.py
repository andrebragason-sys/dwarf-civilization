import unittest

from fortress_skills import stone_blocks_wanted


class StoneBlockTests(unittest.TestCase):
    def test_small_fort_keeps_twenty(self):
        self.assertEqual(stone_blocks_wanted(7), 20)

    def test_follows_fort_size(self):
        self.assertEqual(stone_blocks_wanted(78), 39)
        self.assertEqual(stone_blocks_wanted(200), 100)

    def test_recipe_present(self):
        from pathlib import Path
        source = (Path(__file__).parent / 'direct_jobs.lua').read_text(encoding='utf-8')
        self.assertIn("stone_block={ws=W.Masons,job='ConstructBlocks',item='BOULDER'", source)
        self.assertIn('out.blocks={stone=stone,wood=wood}', source)


if __name__ == '__main__':
    unittest.main()
