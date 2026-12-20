import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

from fortress_forage import famine, wants


class ForageTests(unittest.TestCase):
    def test_short_store_gathers_and_farms_the_surface_when_seeds_are_surface_crops(self):
        # Brassvessels: four meals for 22, 42 underground tiles but no underground seeds.
        gather, farm = wants(4, 22, {'RYE': 11, 'QUINOA': 8}, {}, 0, 42)
        self.assertEqual(gather, 88)
        self.assertEqual(farm, 33)

    def test_full_store_with_working_underground_farms_does_nothing(self):
        self.assertEqual(wants(500, 22, {'RYE': 11}, {'MUSHROOM_HELMET_PLUMP': 20}, 0, 42), (0, 0))

    def test_gathering_is_capped(self):
        self.assertEqual(wants(0, 100, {}, {}, 0, 0)[0], 150)

    def test_famine_is_under_three_meals_a_dwarf(self):
        self.assertTrue(famine({'food': {'food': 4}}, 22))
        self.assertFalse(famine({'food': {'food': 70}}, 22))
        self.assertFalse(famine({}, 22))


if __name__ == '__main__':
    unittest.main()
