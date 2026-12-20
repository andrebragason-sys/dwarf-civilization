import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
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
        source = (Path(__file__).resolve().parent.parent / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8')
        self.assertIn("stone_block={ws=W.Masons,job='ConstructBlocks',item='BOULDER'", source)
        self.assertIn('out.blocks={stone=stone,wood=wood}', source)


class GlassTests(unittest.TestCase):
    def test_sand_gathered_while_bags_last(self):
        self.assertEqual(glass_wants({'sand': 3, 'bags': 40, 'windows': 0}, 80), {'collect_sand': 2, 'glass_window': 1})
        self.assertEqual(glass_wants({'sand': 12, 'bags': 40, 'windows': 4}, 80), {})
        self.assertEqual(glass_wants({'sand': 0, 'bags': 1, 'windows': 0}, 80), {})
        self.assertEqual(glass_wants({}, 80), {})

    def test_no_windows_once_every_room_has_one(self):
        glass = {'sand': 5, 'bags': 0, 'windows': 0}
        self.assertEqual(glass_wants(glass, 80, {'rooms': 21, 'with_window': 20, 'pending': 1}), {})
        self.assertEqual(glass_wants(glass, 80, {'rooms': 21, 'with_window': 1, 'pending': 1}), {'glass_window': 1})

    def test_windows_lua_places_one_to_a_room(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parent.parent / 'lua' / 'windows.lua').read_text(encoding='utf-8')
        self.assertIn('WINDOWS_RESULT:', source)
        self.assertIn('local left=(p.limit or 0)-pending', source)


class FatTests(unittest.TestCase):
    def test_only_whole_globs_count(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parent.parent / 'lua' / 'direct_jobs.lua').read_text(encoding='utf-8')
        self.assertIn('local whole=(i.dimension or 0)>=150', source)


if __name__ == '__main__':
    unittest.main()
