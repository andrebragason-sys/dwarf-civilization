import unittest

import fortress_civic as fc


class CivicTests(unittest.TestCase):
    def skills(self, order=None):
        s = {'city': {'site': {'top_z': 128}, 'style': {'plan': 'ring'}}, 'quarry': {'plan': {'start': {'x': 10, 'y': 50}}}}
        if order:
            s['institutions'] = {'council': {'order': order}}
        return s

    def test_jail_and_dump_two_levels_above_the_public_floor(self):
        rooms = fc.layout(self.skills())
        self.assertEqual(set(rooms), {'civic_streets', 'civic_jail', 'civic_dump'})
        self.assertTrue(all(t['z'] == 130 for t in rooms['civic_jail']['tiles']))
        self.assertEqual(rooms['civic_jail']['zones'][0]['type'], 'Dungeon')
        self.assertEqual(rooms['civic_jail']['zones'][0]['code'], 'j')
        self.assertEqual(sum(1 for f in rooms['civic_jail']['furniture'] if f['type'] == 'Chain'), 6)
        self.assertEqual(rooms['civic_dump']['stockpiles'][0]['code'], 'y')
        self.assertEqual(rooms['civic_dump']['zones'], [])

    def test_refuse_first(self):
        self.assertEqual(fc.wanted_order(self.skills(['justice', 'refuse'])), ['civic_streets', 'civic_dump', 'civic_jail', 'civic_guild1', 'civic_guild2'])

    def test_a_guildhall_for_an_accepted_guild(self):
        s = self.skills()
        s['petitions'] = {'guilds': ['WOODWORKER']}
        rooms = fc.layout(s)
        self.assertIn('civic_guild1', rooms)
        self.assertEqual(rooms['civic_guild1']['zones'][0]['code'], 'm{location=guildhall profession=WOODWORKER}')

    def test_nothing_without_a_city_site(self):
        self.assertEqual(fc.layout({}), {})


if __name__ == '__main__':
    unittest.main()
