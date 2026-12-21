"""The hen coop (0.100.318): nest boxes in a room of their own, dug only while birds lay and boxes wait."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import unittest

import fortress_floorplans as fp
import fortress_rooms as fr


class FakeFloor:
    z = 128

    def at(self, x, y):
        return {'x': x, 'y': y, 'z': self.z}

    def inside(self, s):
        return [self.at(x, y) for x, y in s['tiles']]

    def way(self, s):
        return [self.at(*s['door'])]


class CoopTest(unittest.TestCase):
    def test_boxes_against_the_walls_and_away_from_the_door(self):
        s = {'tiles': [(x, y) for x in range(5) for y in range(5)], 'door': (2, 5)}
        rec = fp.coop_record(FakeFloor(), s, {'city': True})
        boxes = [f for f in rec['furniture'] if f['type'] == 'NestBox']
        self.assertEqual(len(boxes), 11)
        for b in boxes:
            self.assertTrue(b['x'] in (0, 4) or b['y'] in (0, 4))            # against a wall
            self.assertGreater(max(abs(b['x'] - 2), abs(b['y'] - 5)), 1)    # not by the door
        self.assertEqual(rec['furniture'][0]['type'], 'Door')
        self.assertTrue(rec['city'])

    def test_wanted_only_with_birds_and_boxes(self):
        herd = {'kinds': {'BIRD_TURKEY': {'adults': 3}, 'DOG': {'adults': 40}}}
        self.assertTrue(fr.coop_wanted({'herd': herd, 'stocks': {'free': {'nest_box': 2}}}))
        self.assertFalse(fr.coop_wanted({'herd': herd, 'stocks': {'free': {'nest_box': 0}}}))
        self.assertFalse(fr.coop_wanted({'herd': {'kinds': {'DOG': {'adults': 40}}}, 'stocks': {'free': {'nest_box': 5}}}))


if __name__ == '__main__':
    unittest.main()
