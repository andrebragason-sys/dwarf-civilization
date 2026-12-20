import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

from fortress_plan import STEPS, progress, summary


class PlanTests(unittest.TestCase):
    def test_empty_fort_claims_nothing(self):
        rows = progress({})
        self.assertEqual(len(rows), 22)
        self.assertEqual(summary(rows)['done'], 0)
        self.assertEqual(rows[2]['state'], 'not started')  # The entrance hatch is not built yet.
        self.assertEqual(rows[15]['state'], 'not built yet')  # No rule for a waterfall yet.

    def test_steps_are_scored_from_recorded_facts(self):
        autonomy = {'observation': {'citizens': 8, 'supplies': {'DRINK': 50}},
                    'skills': {'core': {'status': 'ready', 'plan': {}, 'dorm': {'placed': 8, 'slots': 8},
                                        'farm': {'plot': 5}, 'last': {'workshops': {
                                            n: {'underground': True, 'complete': True} for n in ('carpenter', 'mason', 'still')}}},
                               'well': {'status': 'working'}, 'food': {'farm_tiles': 12},
                               'quarry': {'status': 'quarried', 'plan': {'sealed': [139]}},
                               'trade': {'depot': {'built': True}, 'traded': '254-2'},
                               'nobles': {'holders': {'MANAGER': {}, 'BOOKKEEPER': {}}},
                               'rooms': {'rooms': {'pantry': {'status': 'done'}, 'gate': {'status': 'done', 'burrow': 4}}},
                               'defence': {'squad': {'members': 3, 'wanted': 3}}}}
        rows = {r['key']: r['state'] for r in progress(autonomy)}
        self.assertEqual(rows['starter'], 'done')
        self.assertEqual(rows['food'], 'done')
        self.assertEqual(rows['workshops'], 'done')
        self.assertEqual(rows['aquifer'], 'done')
        self.assertEqual(rows['care'], 'under way')      # A well, but no hospital rule yet.
        self.assertEqual(rows['militia'], 'under way')   # A squad, but no armour or training rule yet.
        self.assertEqual(rows['stable_city'], 'not started')
        self.assertEqual(rows['migrants'], 'done')
        self.assertEqual(rows['entrance'], 'done')
        self.assertEqual(rows['well'], 'done')
        self.assertEqual(summary(progress(autonomy))['done'], 7)

    def test_militia_counts_full_kitted_squads(self):
        from fortress_plan import squads_kitted
        squad = lambda m: {'members': m, 'wanted': 10}
        a = {'observation': {'citizens': 122}, 'skills': {'defence': {'last': {
            'in_iron': 24, 'squads': [squad(10), squad(10), squad(8), squad(10)]}}}}
        self.assertEqual(squads_kitted(a), (2, 4))          # Before a squad-by-squad count: 24 in iron.
        a['skills']['defence']['last']['squad_iron'] = [10, 9, 8, 10]
        self.assertEqual(squads_kitted(a), (2, 4))          # The third is short of members, the second of iron.
        a['skills']['defence']['kit'] = {'squad_iron': {'1': 10, '2': 10, '3': 10, '4': 10}}
        del a['skills']['defence']['last']['squad_iron']
        a['skills']['defence']['last']['squads'][2] = squad(10)
        self.assertEqual(squads_kitted(a), (4, 4))
        row = [r for r in progress(a) if r['key'] == 'militia'][0]
        self.assertEqual(row['count'], '4/4 full squads kitted out')

    def test_blog_card_renders(self):
        from fortress_blog import plan_card
        html = plan_card({}, None)
        self.assertIn('0 of 22 steps done', html)
        self.assertIn(STEPS[0][1], html)


if __name__ == '__main__':
    unittest.main()
