import unittest


class SealedShaftTests(unittest.TestCase):
    def skills(self, last_status='flooded'):
        from fortress_deep import LETTERS
        att = [{'letter': L, 'origin': {'x': 154, 'y': 125, 'z': 122}, 'offset': i} for i, L in enumerate(LETTERS)]
        att[4]['offset'] = 4
        return {'rooms': {'deep': {'attempts': att}}}

    def test_only_once_every_shaft_is_spent_and_the_last_flooded(self):
        from fortress_sealed import spent
        skills = self.skills()
        self.assertTrue(spent(skills, {'deepH0': {'status': 'flooded'}}))
        self.assertFalse(spent(skills, {'deepH0': {'status': 'breached'}}))
        skills['rooms']['deep']['attempts'].pop()
        self.assertFalse(spent(skills, {'deepG0': {'status': 'flooded'}}))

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
        self.assertEqual({abs(t['x'] - c['x']) + abs(t['y'] - c['y']) for t in tiles}, {3, 4})
        self.assertEqual(abs(tiles[0]['x'] - c['x']) + abs(tiles[0]['y'] - c['y']), 4)   # Farthest first.


if __name__ == '__main__':
    unittest.main()
