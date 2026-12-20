import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
"""0.100.186: districts grown east from the floors; the civic centre first."""
import unittest
from unittest import mock

import fortress_districts as fd


class DistrictTests(unittest.TestCase):
    def test_civic_every_room_reached(self):
        d = fd.civic()
        self.assertEqual(fd.check(d), [])
        self.assertEqual(len(d.homes), 32)
        self.assertEqual({r['name'] for r in d.rooms}, {'jail', 'sheriff', 'refuse', 'guild1', 'guild2'})

    def test_rock_between_rooms(self):
        d = fd.civic()
        # No two different rooms' floors touch, even corner to corner.
        own = {}
        for k, r in enumerate(d.rooms + d.homes):
            x, y, w, h = r['box']
            for i in range(x, x + w):
                for j in range(y, y + h):
                    own[(i, j)] = k
        for (i, j), k in own.items():
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    other = own.get((i + dx, j + dy))
                    self.assertIn(other, (None, k))

    def test_records_on_the_map(self):
        recs = fd.records('dcivic', fd.civic(), 122, 21, 129, 'the civic centre')
        street = recs['dcivic_streets']['tiles']
        self.assertEqual(min(t['x'] for t in street), 122)
        self.assertEqual(sorted({t['y'] for t in street if t['x'] == 122}), [34, 35, 36])
        jail = recs['dcivic_jail']
        self.assertEqual(jail['zones'][0]['type'], 'Dungeon')
        self.assertEqual(sum(1 for f in jail['furniture'] if f['type'] == 'Chain'), 6)
        self.assertEqual(recs['dcivic_refuse']['stockpiles'][0]['code'], 'y')
        self.assertEqual(len(recs['dcivic_homes']['zones']), 32)


    def test_nine_layouts_pass(self):
        import fortress_district_layouts as fl
        for kind, layouts in fl.LAYOUTS.items():
            for key, make in layouts.items():
                d = make()
                self.assertEqual(fd.check(d), [], (kind, key))
                own = {}
                for k, r in enumerate(d.rooms + d.homes):
                    x, y, w, h = r['box']
                    for i in range(x, x + w):
                        for j in range(y, y + h):
                            self.assertNotIn((i, j), own, (kind, key))
                            own[(i, j)] = k
                for (i, j), k in own.items():
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            self.assertIn(own.get((i + dx, j + dy)), (None, k), (kind, key, i, j))

    def test_mirrored_records(self):
        import fortress_district_layouts as fl
        recs = fd.records('dguilds', fl.square(), 39, 21, 128, 'the guild halls', mirror=True)
        street = recs['dguilds_streets']['tiles']
        self.assertEqual(max(t['x'] for t in street), 39 + fd.W - 1)   # Its street meets the floor on the east.
        hall = recs['dguilds_masons_hall']
        zone = hall['zones'][0]
        xs = [t['x'] for t in hall['tiles'][:-1]]
        self.assertEqual((zone['x'], zone['w']), (min(xs), 9))


if __name__ == '__main__':
    unittest.main()
