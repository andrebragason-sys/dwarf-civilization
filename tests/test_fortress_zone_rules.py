"""Rule 4 of the layout (0.100.342; owner 2026-12-21 19:14 "Offices and rooms with zones inside need to be enclosed
(walled aside from doors and windows)" and 19:26 "A side of a room should never run through a corridor, it can share a
wall with a corridor but if it runs through it is invalid"): every planner of new floors keeps each room's zone inside its
walls."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))
import unittest

import fortress_layout_rules as lr
import fortress_rooms as fr

PLAN = {'start': {'x': 60, 'y': 60, 'z': 129}, 'dir': [1, 0], 'z': 128}


def t(x, y, z=100):
    return {'x': x, 'y': y, 'z': z}


class ZoneRules(unittest.TestCase):
    def test_a_room_open_on_a_corridor_is_found(self):
        street = {'tiles': [t(x, 4) for x in range(0, 10)]}
        room = {'tiles': [t(x, y) for x in range(2, 5) for y in range(5, 8)],
                'zones': [dict(t(2, 5), w=3, h=3, code='o', type='Office')]}
        found = lr.zone_breaches({'city_streets1': street, 'office': room})
        self.assertEqual([(b['room'], b['what']) for b in found], [('office', 'side open')])
        # Walled from the street with a door: kept.
        room2 = {'tiles': [t(3, 5)] + [t(x, y) for x in range(2, 5) for y in range(6, 9)],
                 'furniture': [dict(t(3, 5), type='Door')], 'zones': [dict(t(2, 6), w=3, h=3, code='o', type='Office')]}
        self.assertEqual(lr.zone_breaches({'city_streets1': street, 'office': room2}), [])
        # A zone laid over the street itself.
        room3 = {'tiles': [t(x, y) for x in range(2, 5) for y in range(3, 6)],
                 'zones': [dict(t(2, 3), w=3, h=3, code='h', type='DiningHall')]}
        self.assertEqual(lr.zone_breaches({'city_streets1': street, 'hall': room3})[0]['what'], 'on corridor')

    def test_one_tile_zones_and_open_kinds_are_not_rooms(self):
        street = {'tiles': [t(x, 4) for x in range(0, 10)]}
        bed = {'tiles': [t(3, 5)], 'zones': [dict(t(3, 5), w=1, h=1, code='b', type='Bedroom')]}
        pile = {'tiles': [t(x, 5) for x in range(2, 6)], 'zones': [dict(t(2, 5), w=4, h=2, code='m', type='MeetingHall')]}
        self.assertEqual(lr.zone_breaches({'city_streets1': street, 'bed': bed, 'pile': pile}), [])

    def test_the_shallow_wing_of_new_forts_keeps_the_rule(self):
        rooms = fr.layout_v2(PLAN)
        rooms.update(fr.office_layout_v2(PLAN, {}))
        self.assertEqual(lr.zone_breaches(rooms), [])

    def test_the_quarter_keeps_the_rule(self):
        import fortress_quarter as fq
        memory = {}
        q = fq.Quarter(memory)
        plans = iter(['A', 'B', 'C', 'A', 'B', 'C', 'A', 'B'])
        for name in ('deep_hall', 'homes1', 'homes2', 'hall2', 'hospital', 'tavern', 'works', 'offices', 'smithy'):
            q.give(name, lambda k: (next(plans), 'test', 'Urist'))
        self.assertEqual(lr.zone_breaches(q.records({'x': 50, 'y': 50, 'z': 129}, 123)), [])

    def test_every_deep_floor_keeps_the_rule(self):
        from fortress_burial import ORDER
        from test_fortress_floorplans import skills, every_floor
        for kind in ORDER:
            for traits in ({}, {'ORDERLINESS': 80}, {'GREGARIOUSNESS': 80}):
                self.assertEqual(lr.zone_breaches(every_floor(skills(traits, kind))), [], (kind, traits))

    def test_the_old_wing_is_known(self):
        """The first wing (kept by forts that began it, never laid for a new one) breaks the rule in four rooms; the
        enclose service closes them on the map. Any new breach in it shows here."""
        rooms = fr.layout(PLAN)
        rooms.update(fr.office_layout(PLAN, {}))
        self.assertEqual(sorted(b['room'] for b in lr.zone_breaches(rooms)), ['barracks', 'dining', 'dorm2', 'dorm3'])
        self.assertEqual(fr.wing_version({}), 2)   # a fort with nothing dug gets the new wing

    def test_the_plan_is_checked_in_play(self):
        src = (fr.ROOT / 'harness' / 'fortress_rooms.py').read_text(encoding='utf-8')
        self.assertIn("controller.loop.event('zone_rules_checked'", src)


if __name__ == '__main__':
    unittest.main()
