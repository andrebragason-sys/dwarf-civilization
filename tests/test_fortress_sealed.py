import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest


class SealedShaftTests(unittest.TestCase):
    def skills(self, last_status='flooded'):
        from fortress_deep import LETTERS
        att = [{'letter': L, 'origin': {'x': 154, 'y': 125, 'z': 122}, 'offset': i} for i, L in enumerate(LETTERS)]
        att[4]['offset'] = 4
        return {'rooms': {'deep': {'attempts': att}}}

    def test_only_once_every_shaft_is_spent_and_the_last_flooded(self):
        from fortress_deep import LETTERS
        from fortress_sealed import spent
        skills = self.skills()
        self.assertTrue(spent(skills, {'deep%s0' % LETTERS[-1]: {'status': 'flooded'}}))
        self.assertFalse(spent(skills, {'deep%s0' % LETTERS[-1]: {'status': 'breached'}}))
        skills['rooms']['deep']['attempts'].pop()
        self.assertFalse(spent(skills, {'deep%s0' % LETTERS[-2]: {'status': 'flooded'}}))

    def test_starts_beside_the_deepest_sound_level_away_from_its_column(self):
        from fortress_deep import column
        from fortress_sealed import origin
        skills = self.skills()
        att = skills['rooms']['deep']['attempts'][4]   # E: (0, 56) from its origin.
        records = {'deepE%d' % k: {'status': 'done'} for k in range(1, 6)}
        records['deepE6'] = {'status': 'flooded'}
        z, tiles = origin(skills, records)
        self.assertEqual(z, 117)
        c = column(att)
        self.assertTrue(all(t['z'] == 117 for t in tiles))
        self.assertEqual({abs(t['x'] - c['x']) + abs(t['y'] - c['y']) for t in tiles[:8]}, {3, 4})
        self.assertEqual(max(abs(t['x'] - c['x']) + abs(t['y'] - c['y']) for t in tiles), 40)  # Along the arms too.
        self.assertEqual(abs(tiles[0]['x'] - c['x']) + abs(tiles[0]['y'] - c['y']), 4)   # Farthest first.

    def test_a_flooded_shaft_is_given_up_and_a_smoothing_shaft_starts_beside_it(self):
        # 0.100.46: the first sealed shaft flooded at z115; light aquifer faces stop when smoothed.
        import tempfile
        from types import SimpleNamespace
        from pathlib import Path
        import fortress_sealed as fs
        import fortress_skills
        calls = []

        def quarry(steward, snapshot, mode, **kw):
            calls.append((mode, kw))
            if mode == 'start':
                return {'status': 'started', 'plan': {'start': kw['candidates'][0], 'bottom': 117, 'levels': 0,
                                                      'phase': 'down', 'sealed': [], 'log': []}}
            return {'status': 'forgotten'}
        events = []
        real = fortress_skills.quarry
        fortress_skills.quarry = quarry
        try:
            skills = self.skills()
            records = {'deepE%d' % k: {'status': 'done'} for k in range(1, 6)}
            records['deepE6'] = {'status': 'flooded'}
            records['deep%s0' % __import__('fortress_deep').LETTERS[-1]] = {'status': 'flooded'}   # Every deep shaft spent.
            skills['rooms']['rooms'] = records
            lost = {'start': {'x': 158, 'y': 181, 'z': 117}, 'reason': 'flooded at level 115', 'bottom': 115}
            skills['sealed_shaft'] = {'status': 'blocked', 'plan': lost, 'dry_tunnels_fix': True}
            skills['delve'] = {'floor_z': 100}
            c = SimpleNamespace(a={'skills': skills}, dry_run=False, steward=None,
                                loop=SimpleNamespace(event=lambda k, **f: events.append(k), save=lambda: None))
            snap = {'year': 266, 'tick': 1000, 'save': 's', 'site': 1}
            message = fs.step(c, snap)
            self.assertIn('given up', message)
            self.assertEqual(calls[0], ('forget', {'starts': [lost['start']]}))
            self.assertEqual(skills['sealed_shaft']['failed_starts'], [lost['start']])
            message = fs.step(c, dict(snap, tick=5000))
            plan = skills['sealed_shaft']['plan']
            self.assertTrue(plan['smooth'] and plan['through'])
            start = calls[-1][1]['candidates']
            self.assertTrue(all(max(abs(t['x'] - 158), abs(t['y'] - 181)) > 2 for t in start))
        finally:
            fortress_skills.quarry = real
        self.assertIn('sealed_shaft_given_up', events)

    def test_restarts_are_limited(self):
        import fortress_sealed as fs
        memory = {'status': 'blocked', 'plan': {'reason': 'flooded at level 115'}, 'failed_starts': [{}] * fs.RESTARTS}
        self.assertFalse(fs.flooded(memory))
        self.assertTrue(fs.flooded(dict(memory, failed_starts=[])))
        self.assertFalse(fs.flooded({'status': 'blocked', 'plan': {'reason': 'no stone within 25 levels'}}))

    def test_shafts_given_up_for_dry_tunnels_are_restored_once(self):
        from types import SimpleNamespace
        import fortress_sealed as fs
        memory = {'status': 'blocked', 'plan': {'reason': 'flooded at level 116', 'start': {'x': 154, 'y': 177, 'z': 117}},
                  'failed_starts': [{'x': 158, 'y': 181, 'z': 117}, {'x': 150, 'y': 181, 'z': 117}, {'x': 154, 'y': 185, 'z': 117}],
                  'given_up': [{'start': {'x': 158, 'y': 181, 'z': 117}, 'reason': 'flooded at level 115'},
                               {'start': {'x': 150, 'y': 181, 'z': 117}, 'reason': 'flooded at level 116'},
                               {'start': {'x': 154, 'y': 185, 'z': 117}, 'reason': 'flooded at level 116'}]}
        c = SimpleNamespace(a={'skills': {'sealed_shaft': memory}}, dry_run=True, steward=None,
                            loop=SimpleNamespace(event=lambda k, **f: None, save=lambda: None))
        fs.step(c, {'year': 266, 'tick': 0, 'save': 's', 'site': 1})
        self.assertEqual(memory['failed_starts'], [{'x': 158, 'y': 181, 'z': 117}])
        self.assertIsNone(memory['plan'])
        self.assertTrue(memory['dry_tunnels_fix'])


if __name__ == '__main__':
    unittest.main()
