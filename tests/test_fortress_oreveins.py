import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
"""0.100.452: ore and coal beside old workings are dug, clear of every room on the plans."""
import json
import unittest
from types import SimpleNamespace

import fortress_oreveins as fo


class OreVeins(unittest.TestCase):
    FOUND = ['MAGNETITE 10,10,42', 'MAGNETITE 50,50,42', 'COAL_BITUMINOUS 60,60,42', 'TETRAHEDRITE 70,70,41', 'HEMATITE 90,90,40']

    def test_what_is_short_comes_first_and_rooms_are_left_alone(self):
        rooms = {(12, 11, 42)}
        got, clear = fo.choose(self.FOUND, rooms, set(), {'ores': {'HEMATITE': 2}, 'fuel': 20})
        self.assertEqual((got, clear), (['50,50,42', '90,90,40'], 4))                     # iron; not the tile two from a room
        got, _ = fo.choose(self.FOUND, rooms, set(), {'ores': {'HEMATITE': 90}, 'fuel': 20})
        self.assertEqual(got, ['60,60,42'])                                              # then coal
        got, _ = fo.choose(self.FOUND, rooms, set(), {'ores': {'HEMATITE': 90}, 'fuel': 500})
        self.assertEqual(got, ['70,70,41'])                                              # then what there is none of
        self.assertEqual(fo.choose(self.FOUND, rooms, set(), {'ores': {'HEMATITE': 90}, 'fuel': 500}, needed_only=True)[0], [])     # 0.100.455
        self.assertEqual(fo.choose(self.FOUND, rooms, set(), {'ores': {}, 'fuel': 500}, needed_only=True)[0], ['50,50,42', '90,90,40'])
        got, _ = fo.choose(self.FOUND, rooms, {(52, 45)}, {'ores': {}, 'fuel': 500})
        self.assertEqual(got, ['90,90,40'])                                              # never near the well

    def test_rooms_nobody_has_asked_for_yet_count_as_planned(self):
        quarter = SimpleNamespace(m={'levels': [{}]}, grid=lambda k: ['#####', '#BB=#', '##X##'])
        import fortress_levelplan as lp
        stair = lp.stair_of
        lp.stair_of = lambda g: (2, 2)
        try:
            tiles = fo.planned({'prospect_b': {'tiles': [{'x': 1, 'y': 1, 'z': 44}]}, 'mess1': {'tiles': [{'x': 7, 'y': 7, 'z': 44}]}}, quarter,
                               {'x': 100, 'y': 100}, 44)
        finally:
            lp.stair_of = stair
        self.assertEqual(tiles, {(7, 7, 44), (99, 99, 44), (99, 100, 44), (99, 101, 44), (100, 100, 44)})

    def test_once_a_day_and_after_the_rooms(self):
        answers = [{'found': ['MAGNETITE 50,50,44'], 'waiting': 0}, {'found': [], 'marked': 1}]
        asked, told = [], []
        run = lambda kind, code: asked.append(code) or 'OREVEINS_RESULT:' + json.dumps(answers[len(asked) - 1])
        c = SimpleNamespace(a={'skills': {'rooms': {}, 'supply': {'metal': {'ores': {}}}}}, steward=SimpleNamespace(_run=run),
                            loop=SimpleNamespace(event=lambda k, **d: told.append((k, d))))
        quarter = SimpleNamespace(m={'levels': [{}]}, grid=lambda k: ['X'])
        import fortress_levelplan as lp
        stair, lp.stair_of = lp.stair_of, lambda g: (0, 0)
        try:
            snap = {'save': 's', 'site': 1, 'year': 1, 'tick': 5000}
            self.assertIn('magnetite', fo.follow(c, snap, {}, quarter, {'x': 1, 'y': 1}, 44))
            self.assertIsNone(fo.follow(c, dict(snap, tick=5100), {}, quarter, {'x': 1, 'y': 1}, 44))
            c.a['skills']['rooms']['dig_backlog'] = 900
            self.assertIsNone(fo.follow(c, dict(snap, tick=9000), {}, quarter, {'x': 1, 'y': 1}, 44))
        finally:
            lp.stair_of = stair
        self.assertEqual((len(asked), told[0][0]), (2, 'ore_followed'))

    def test_the_ore_is_looked_at_with_no_room_to_dig(self):
        """0.100.454."""
        source = (fo.ROOT / 'harness' / 'fortress_rooms.py').read_text(encoding='utf-8')
        rest = source[source.index("controller.loop.event('build_idle'"):]
        self.assertLess(rest.index('old_walls('), rest.index("return 'Rooms: %s.' % said"))
        self.assertEqual(source.count('old_walls(controller, snapshot, memory, plan, quarry_plan)'), 3)

    def test_hidden_and_damp_rock_is_left(self):
        self.assertIn('not b.designation[x][y].hidden', fo.SOURCE)
        self.assertIn('f.flow_size>0 or f.water_table', fo.SOURCE)


if __name__ == '__main__':
    unittest.main()
