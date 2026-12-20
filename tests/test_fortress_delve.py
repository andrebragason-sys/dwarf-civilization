import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from unittest import mock

import fortress_delve as delve
import fortress_drill as drill
from fortress_deep import advance


def skills():
    return {'quarry': {'plan': {'start': {'x': 102, 'y': 85, 'z': 141}, 'quarry_z': 137}},
            'rooms': {'deep': {'attempts': [{'letter': 'E', 'origin': {'x': 154, 'y': 125, 'z': 122}, 'offset': 4}]}},
            'city': {'site': {'top_z': 128}}}


class DelveTests(unittest.TestCase):
    def test_levels_only_down_to_the_campaigns_floor(self):
        s = skills()
        self.assertTrue(delve.allows(s, 'deepE9'))  # No campaign yet: as before.
        s['delve'] = {'floor_z': 117}
        self.assertTrue(delve.allows(s, 'deepE5'))   # z117
        self.assertFalse(delve.allows(s, 'deepE6'))  # z116
        self.assertTrue(delve.allows(s, 'deepE0'))   # The tunnel is no level.

    def test_the_urge_grows_each_year_but_not_without_end(self):
        self.assertEqual([delve.campaign_levels(y) for y in (0, 1, 3, 10)], [2, 3, 5, 6])

    def test_water_moves_the_shaft_on_as_open_ground_does(self):
        s = skills()
        s['rooms']['deep']['attempts'] = [dict(s['rooms']['deep']['attempts'][0], letter=l, offset=i)
                                          for i, l in enumerate('ABCDE')]
        records = {'deepE%d' % k: {'status': 'done'} for k in range(0, 6)}
        records['deepE6'] = {'status': 'flooded'}
        new = advance(s, records, s['quarry']['plan'], 15)
        self.assertEqual(new['letter'], 'F')
        self.assertEqual(new['origin']['z'], 117)

    def test_the_way_to_the_cavern_floor_waits_for_its_door(self):
        s = skills()
        s['delve'] = {'cavern': {'floor_z': 118, 'nearest': [{'x': 160, 'y': 183}]}}
        records = {'deepE%d' % k: {'status': 'done'} for k in range(0, 6)}
        with mock.patch('fortress_deep.entrance_open', return_value=False), mock.patch.object(delve, 'WAY', True):
            room = delve.way(s, records)['cavern_way']
            self.assertTrue(room['lock'])
            self.assertEqual(room['furniture'][0]['type'], 'Door')
            self.assertEqual(room['furniture'][0], dict(room['tiles'][0], type='Door'))
            self.assertEqual(len(room['tiles']), 6 + 2 - 1 - 1)  # Last tile held until the door stands.
            records['cavern_way'] = {'status': 'furnishing', 'built': 1}
            self.assertEqual(len(delve.way(s, records)['cavern_way']['tiles']), 7)
        self.assertTrue(all(t['z'] == 118 for t in room['tiles']))

    def test_no_way_before_a_shaft_reaches_the_floor(self):
        s = skills()
        s['delve'] = {'cavern': {'floor_z': 110, 'nearest': [{'x': 160, 'y': 183}]}}
        records = {'deepE%d' % k: {'status': 'done'} for k in range(0, 6)}
        self.assertEqual(delve.way(s, records), {})


class DrillTests(unittest.TestCase):
    def test_room_for_every_squad(self):
        s = skills()
        with mock.patch('fortress_civic.guild_z', return_value=132):
            hall = drill.layout(s)['drill_hall']
            self.assertEqual(hall['tiles'][0]['z'], 133)
            zone = hall['zones'][0]  # 0.100.97: the hall behind a door; its open tiles are those under the zone.
            open_tiles = len({(t['x'], t['y']) for t in hall['tiles'] if zone['x'] <= t['x'] < zone['x'] + zone['w']
                              and zone['y'] <= t['y'] < zone['y'] + zone['h']})
            self.assertGreaterEqual(open_tiles, drill.SQUAD * drill.MOST_SQUADS)
            self.assertEqual(zone['w'] * zone['h'], open_tiles)
            core = {'x': 1, 'y': 2, 'z': 3}
            self.assertEqual(drill.barracks(s, {}, core), core)
            done = {'drill_hall': {'status': 'done', 'zones': 1}}
            self.assertEqual(drill.barracks(s, done, core), {'x': zone['x'], 'y': zone['y'], 'z': 133})


if __name__ == '__main__':
    unittest.main()
