import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

from fortress_supplies import update_trend


class SupplyTrendTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = {'save': 'save-a', 'site': 4, 'year': 250,
                        'tick': 100, 'citizens': 3}
        self.memory = {}

    def observe(self, sample_tick, drink, **changes):
        snapshot = {**self.snapshot, 'tick': sample_tick, **changes}
        return update_trend(self.memory, snapshot, {'drink': drink})

    def test_requires_three_distinct_ticks_before_trend(self):
        self.assertEqual(self.observe(100, 20)['status'], 'collecting')
        self.assertEqual(self.observe(110, 19)['sample_count'], 2)
        result = self.observe(120, 18)
        self.assertEqual(result['sample_count'], 3)
        self.assertEqual(result['status'], 'declining')

    def test_repeated_paused_tick_replaces_sample_without_increasing_count(self):
        self.observe(100, 20)
        self.observe(100, 18)
        result = self.observe(100, 17)
        self.assertEqual(result['status'], 'collecting')
        self.assertEqual(result['sample_count'], 1)
        self.assertEqual(self.memory['samples'][0]['drink'], 17)

    def test_falling_stock_forecasts_floor_and_raises_early_priority(self):
        self.observe(0, 30)
        self.observe(10, 22)
        result = self.observe(20, 14)
        self.assertEqual(result['status'], 'declining')
        self.assertEqual(result['net_drink_change'], -16)
        self.assertEqual(result['observed_ticks'], 20)
        self.assertEqual(result['minimum_drink_reserve'], 6)
        self.assertEqual(result['estimated_ticks_to_floor'], 10)
        self.assertTrue(result['priority_recovery'])

    def test_decline_far_from_floor_does_not_raise_early_priority(self):
        self.snapshot['citizens'] = 2
        self.observe(0, 100)
        self.observe(10, 95)
        result = self.observe(20, 90)
        self.assertEqual(result['status'], 'declining')
        self.assertFalse(result['priority_recovery'])

    def test_flat_or_rising_stock_is_not_described_as_sustainable(self):
        self.observe(0, 20)
        self.observe(10, 22)
        result = self.observe(20, 22)
        self.assertEqual(result['status'], 'no_net_decline')
        self.assertEqual(result['net_drink_change'], 2)
        self.assertFalse(result['priority_recovery'])
        self.assertNotIn('sustainable', result)
        self.assertIn('not a consumption rate', result['caveat'])
        self.assertIn('survival guarantee', result['caveat'])

    def test_history_resets_on_population_year_save_or_calendar_rewind(self):
        cases = (
            {'citizens': 4},
            {'year': 251, 'tick': 0},
            {'save': 'save-b'},
            {'tick': 99},
        )
        for change in cases:
            with self.subTest(change=change):
                self.memory = {}
                self.observe(100, 20)
                self.observe(110, 19)
                result = self.observe(120, 18, **change)
                self.assertEqual(result['status'], 'collecting')
                self.assertEqual(result['sample_count'], 1)

    def test_missing_or_invalid_observation_clears_history(self):
        self.observe(100, 20)
        self.observe(110, 19)
        result = update_trend(self.memory, {**self.snapshot, 'tick': 120}, {})
        self.assertEqual(result['status'], 'unknown')
        self.assertNotIn('samples', self.memory)

    def test_sample_history_is_capped_at_eight(self):
        for tick in range(10):
            self.observe(tick, 50 - tick)
        self.assertEqual(len(self.memory['samples']), 8)
        self.assertEqual(self.memory['samples'][0]['tick'], 2)
        self.assertEqual(self.memory['samples'][-1]['tick'], 9)

    def test_net_change_is_reported_without_claiming_consumption(self):
        self.observe(0, 25)
        self.observe(10, 23)
        result = self.observe(20, 21)
        self.assertEqual(result['net_drink_change'], -4)
        self.assertNotIn('consumption_rate', result)
        self.assertIn('production, consumption, hauling and access changes', result['caveat'])


if __name__ == '__main__':
    unittest.main()
