import unittest

from fortress_skills import glass_wants, stone_blocks_wanted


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


class GlassTests(unittest.TestCase):
    def test_sand_gathered_while_bags_last(self):
        self.assertEqual(glass_wants({'sand': 3, 'bags': 40, 'windows': 0}, 80), {'collect_sand': 2, 'glass_window': 1})
        self.assertEqual(glass_wants({'sand': 12, 'bags': 40, 'windows': 4}, 80), {})
        self.assertEqual(glass_wants({'sand': 0, 'bags': 1, 'windows': 0}, 80), {})
        self.assertEqual(glass_wants({}, 80), {})


if __name__ == '__main__':
    unittest.main()
