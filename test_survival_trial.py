import unittest

from survival_trial import evaluate_trial


def sample(tick, *, year=250, people=(101, 102), drink=18, food=12,
           events=(), dire=None, markers=(), save='save-a', site=4):
    dire = dire or {}
    return {
        'save': save, 'site': site, 'year': year, 'tick': tick,
        'citizen_ids': list(people), 'population_events': list(events),
        'drink_stock': drink, 'edible_food_stock': food,
        'needs': [{'unit_id': unit_id, 'dire_hunger': dire.get(unit_id, (False, False))[0],
                   'dire_thirst': dire.get(unit_id, (False, False))[1]} for unit_id in people],
        'assistant_gameplay_markers': list(markers),
    }


def successful_trial():
    rows = []
    for tick in range(0, 201601, 1200):
        drink = 8
        food = 7
        if 0 < tick < 12000:
            drink = food = 6
        elif tick >= 60000:
            drink, food = 110, 105
        if 120000 <= tick < 132000:
            drink, food = 100, 95
        elif tick >= 140400:
            drink, food = 120, 115
        rows.append(sample(tick, people=tuple(range(101, 110)), drink=drink, food=food))
    return rows


class SurvivalTrialTests(unittest.TestCase):
    def test_requires_two_season_boundaries_and_both_stock_increases(self):
        result = evaluate_trial(successful_trial())
        self.assertTrue(result['trial_complete'])
        self.assertEqual(result['season_boundaries_crossed'], 2)
        self.assertEqual(result['elapsed_ticks'], 201600)
        self.assertEqual(result['max_gap_ticks'], 1200)
        self.assertEqual(result['criteria']['drink_replenishment']['status'], 'met')
        self.assertEqual(result['criteria']['food_replenishment']['status'], 'met')
        self.assertGreaterEqual(len(result['criteria']['drink_replenishment']['increase_seasons']), 2)
        self.assertGreaterEqual(len(result['criteria']['food_replenishment']['increase_seasons']), 2)

    def test_sparse_observations_cannot_pass_even_when_time_spans_two_seasons(self):
        rows = [sample(0, drink=10, food=10), sample(201600, drink=30, food=30),
                sample(201601, drink=31, food=31)]
        result = evaluate_trial(rows)
        self.assertFalse(result['trial_complete'])
        self.assertEqual(result['criteria']['elapsed_seasons']['status'], 'unknown')
        self.assertEqual(result['max_gap_ticks'], 201600)

    def test_brief_crossing_of_two_season_boundaries_is_not_two_full_seasons(self):
        rows = [sample(100700, drink=10, food=10), sample(100801, drink=30, food=30),
                sample(201602, drink=31, food=31)]
        result = evaluate_trial(rows)
        self.assertFalse(result['trial_complete'])
        self.assertEqual(result['criteria']['elapsed_seasons']['status'], 'unknown')
        self.assertLess(result['elapsed_ticks'], 201600)

    def test_paused_duplicate_observations_do_not_advance_trial(self):
        rows = [sample(0, drink=10, food=10)] * 5
        result = evaluate_trial(rows)
        self.assertFalse(result['trial_complete'])
        self.assertEqual(result['distinct_ticks'], 1)
        self.assertEqual(result['criteria']['elapsed_seasons']['status'], 'unknown')
        self.assertEqual(result['criteria']['drink_replenishment']['status'], 'failed')

    def test_missing_required_evidence_fails_closed(self):
        rows = successful_trial()
        del rows[1]['needs']
        result = evaluate_trial(rows)
        self.assertFalse(result['trial_complete'])
        self.assertEqual(result['criteria']['input']['status'], 'unknown')
        self.assertIn('needs', result['criteria']['input']['details'][0])

    def test_save_or_site_change_fails_identity_criterion(self):
        rows = successful_trial()
        rows[2]['site'] = 5
        result = evaluate_trial(rows)
        self.assertFalse(result['trial_complete'])
        self.assertEqual(result['criteria']['identity']['status'], 'failed')

    def test_missing_baseline_citizen_is_a_failure(self):
        rows = successful_trial()
        rows[1]['citizen_ids'] = [101]
        rows[1]['needs'] = [rows[1]['needs'][0]]
        result = evaluate_trial(rows)
        self.assertEqual(result['criteria']['population']['status'], 'failed')
        self.assertFalse(result['trial_complete'])

    def test_birth_and_migrant_arrival_are_separately_counted(self):
        rows = successful_trial()
        rows[1]['citizen_ids'].append(110)
        rows[1]['needs'].append({'unit_id': 110, 'dire_hunger': False, 'dire_thirst': False})
        rows[1]['population_events'] = [{'unit_id': 110, 'type': 'birth'}]
        rows[2]['citizen_ids'].append(111)
        rows[2]['needs'].append({'unit_id': 111, 'dire_hunger': False, 'dire_thirst': False})
        rows[2]['population_events'] = [{'unit_id': 111, 'type': 'migrant_in'}]
        for row in rows[2:]:
            row['citizen_ids'].append(110)
            row['needs'].append({'unit_id': 110, 'dire_hunger': False, 'dire_thirst': False})
        for row in rows[3:]:
            row['citizen_ids'].append(111)
            row['needs'].append({'unit_id': 111, 'dire_hunger': False, 'dire_thirst': False})
        result = evaluate_trial(rows)
        self.assertEqual(result['criteria']['population']['status'], 'met')
        self.assertEqual(result['population']['births'], [110])
        self.assertEqual(result['population']['migrants_in'], [111])

    def test_unclassified_new_citizen_does_not_pass_population_criterion(self):
        rows = successful_trial()
        rows[1]['citizen_ids'].append(110)
        rows[1]['needs'].append({'unit_id': 110, 'dire_hunger': False, 'dire_thirst': False})
        for row in rows[2:]:
            row['citizen_ids'].append(110)
            row['needs'].append({'unit_id': 110, 'dire_hunger': False, 'dire_thirst': False})
        result = evaluate_trial(rows)
        self.assertEqual(result['criteria']['population']['status'], 'unknown')
        self.assertFalse(result['trial_complete'])

    def test_disappearing_migrant_after_arrival_fails_population_criterion(self):
        rows = successful_trial()
        rows[1]['citizen_ids'].append(110)
        rows[1]['needs'].append({'unit_id': 110, 'dire_hunger': False, 'dire_thirst': False})
        rows[1]['population_events'] = [{'unit_id': 110, 'type': 'migrant_in'}]
        result = evaluate_trial(rows)
        self.assertEqual(result['criteria']['population']['status'], 'failed')
        self.assertIn('110', ' '.join(result['criteria']['population']['details']))
        self.assertFalse(result['trial_complete'])

    def test_dire_need_for_any_citizen_fails(self):
        rows = successful_trial()
        rows[2]['needs'][1]['dire_thirst'] = True
        result = evaluate_trial(rows)
        self.assertEqual(result['criteria']['needs']['status'], 'failed')
        self.assertFalse(result['trial_complete'])

    def test_assistant_gameplay_marker_fails_trial(self):
        rows = successful_trial()
        rows[1]['assistant_gameplay_markers'] = ['work_order_submitted']
        result = evaluate_trial(rows)
        self.assertEqual(result['criteria']['no_assistant_gameplay']['status'], 'failed')
        self.assertFalse(result['trial_complete'])

    def test_missing_food_or_drink_replenishment_never_passes(self):
        rows = successful_trial()
        for row in rows:
            row['edible_food_stock'] = 100
        result = evaluate_trial(rows)
        self.assertEqual(result['criteria']['drink_replenishment']['status'], 'met')
        self.assertEqual(result['criteria']['food_replenishment']['status'], 'unknown')
        self.assertFalse(result['trial_complete'])

    def test_rewind_or_invalid_tick_cannot_count_as_time(self):
        rows = successful_trial()
        rows[2]['tick'] = 99
        result = evaluate_trial(rows)
        self.assertEqual(result['criteria']['elapsed_seasons']['status'], 'failed')
        rows = successful_trial()
        rows[1]['tick'] = 403200
        result = evaluate_trial(rows)
        self.assertEqual(result['criteria']['input']['status'], 'unknown')


if __name__ == '__main__':
    unittest.main()
