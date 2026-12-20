import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

import fortress_seasoncouncil as sc


class CouncilStreakTest(unittest.TestCase):
    """0.100.274: a council that keeps giving the same answer is no longer shown its last answer."""

    def test_streak_counts_identical_answers(self):
        same = ['building', 0.75, 0.75, 'none']
        self.assertEqual(sc.same_streak({'past': [['food', 1, 1, 'full'], same, same, same]}), 3)
        self.assertEqual(sc.same_streak({'past': [same, ['food', 1, 1, 'full']]}), 1)
        self.assertEqual(sc.same_streak({}), 0)

    def test_last_answer_dropped_after_the_streak(self):
        same = ['building', 0.75, 0.75, 'none']
        payload = sc.steer({'last_season': {'focus': 'building'}}, {'past': [same] * sc.STREAK})
        self.assertNotIn('last_season', payload)
        self.assertEqual(payload['same_answer_seasons'], sc.STREAK)

    def test_kept_before_the_streak(self):
        same = ['building', 0.75, 0.75, 'none']
        payload = sc.steer({'last_season': {'focus': 'building'}}, {'past': [same] * (sc.STREAK - 1)})
        self.assertIn('last_season', payload)
        self.assertNotIn('same_answer_seasons', payload)

    def test_decision_health_seeds_the_streak(self):
        health = {'kinds': {'season_council': {'streak': 10}}}
        payload = sc.steer({'last_season': {}}, {}, health)
        self.assertEqual(payload['same_answer_seasons'], 10)

    def test_prompt_explains(self):
        self.assertIn('same_answer_seasons', sc.PROMPT)


if __name__ == '__main__':
    unittest.main()
