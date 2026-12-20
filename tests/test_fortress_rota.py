import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

from fortress_skills import ROTA, rota

SEASON = 403200 // 4


class RotaTests(unittest.TestCase):
    def test_miners_and_brewers_take_turns_a_season_at_a_time(self):
        memory = {'last': {'volunteers': {'trade_keen': [5, 3, 9, 7, 1, 8]}}}
        first = rota(memory, {'year': 261, 'tick': 10})
        self.assertEqual(first, [1, 3, 5, 7][:ROTA])
        self.assertEqual(rota(memory, {'year': 261, 'tick': 500}), first)  # The same all season.
        # Next season those who drilled are in squads and no longer listed; the rest go first.
        memory['last']['volunteers']['trade_keen'] = [8, 9, 1, 3]
        second = rota(memory, {'year': 261, 'tick': SEASON + 5})
        self.assertEqual(second[:2], [8, 9])
        self.assertEqual(set(second[2:]), {1, 3})

    def test_a_season_begun_without_a_reading_fills_the_turn_later(self):
        memory = {}
        self.assertEqual(rota(memory, {'year': 261, 'tick': 10}), [])
        memory['last'] = {'volunteers': {'trade_keen': [4]}}
        self.assertEqual(rota(memory, {'year': 261, 'tick': 20}), [4])

    def test_an_empty_list_from_lua_is_no_list(self):
        memory = {'last': {'volunteers': {'trade_keen': {}}}}
        self.assertEqual(rota(memory, {'year': 261, 'tick': 10}), [])


if __name__ == '__main__':
    unittest.main()
