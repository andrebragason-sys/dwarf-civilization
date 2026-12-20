import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest

from fortress_layout_rules import breaches


def rect(x0, y0, x1, y1, z=1):
    return [{'x': x, 'y': y, 'z': z} for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


class LayoutRuleTests(unittest.TestCase):
    def test_walled_room_with_a_door_passes(self):
        rooms = {'streets': {'tiles': rect(0, 0, 10, 2)},
                 'hall': {'tiles': rect(2, 4, 6, 8) + [{'x': 4, 'y': 3, 'z': 1}],
                          'furniture': [{'x': 4, 'y': 3, 'z': 1, 'type': 'Door'}]}}
        self.assertEqual(breaches(rooms), [])

    def test_room_open_on_the_street_breaks_rule_1(self):
        rooms = {'streets': {'tiles': rect(0, 0, 10, 2)}, 'hall': {'tiles': rect(2, 3, 6, 8)}}
        found = breaches(rooms)
        self.assertEqual([(b['rule'], b['room'], b['other']) for b in found], [(1, 'hall', 'streets')])

    def test_rooms_side_by_side_break_rule_3(self):
        rooms = {'hospital': {'tiles': rect(0, 0, 4, 4)}, 'tavern': {'tiles': rect(5, 0, 9, 4)}}
        self.assertEqual([b['rule'] for b in breaches(rooms)], [3])

    def test_a_rock_wall_between_rooms_passes(self):
        rooms = {'hospital': {'tiles': rect(0, 0, 4, 4)}, 'tavern': {'tiles': rect(6, 0, 10, 4)}}
        self.assertEqual(breaches(rooms), [])

    def test_the_present_city_plan_is_reported(self):
        from fortress_city import city_layout, style
        site = {'levels': [9, 10, 11, 12, 13], 'top_z': 128, 'bottom_z': 124, 'depth': 14}
        found = breaches(city_layout(site, style({'ORDERLINESS': 70}), {'x': 154, 'y': 85}))
        self.assertTrue(any(b['room'] == 'city_hospital' and b['rule'] == 1 for b in found))


if __name__ == '__main__':
    unittest.main()
