"""Layouts of several floors with a digging order (0.100.371)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))
import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

import fortress_layout_bundle as lb
import fortress_layout_files as lf
import fortress_works3d as w3

EDITOR = (Path(__file__).resolve().parent.parent / 'layouts' / 'editor.html').read_text(encoding='utf-8')


def spot(entry, kind):
    return next(t for t, c in w3.Work(entry).tiles.items() if c == kind)


def paint(entry, t, char, n=None):
    e = copy.deepcopy(entry)
    f = e['floors'][t[0]]
    row = f['grid'][t[2]]
    f['grid'][t[2]] = row[:t[1]] + char + row[t[1] + 1:]
    key = '%d,%d' % t[1:]
    if char in '#E':
        f['order'].pop(key, None)
    elif n is not None:
        f['order'][key] = n
    return e


class Works(unittest.TestCase):
    def setUp(self):
        self.e = next(e for e in w3.builtin() if e['key'] == 'well_cistern')

    def said(self, entry):
        return ' '.join(w3.problems(entry))

    def test_the_starters_can_be_dug_dry(self):
        for e in w3.builtin():
            self.assertEqual(w3.problems(e), [], e['name'])
            w = w3.Work(e)
            wet = {w.tiles[t] for t in w.water(w.last)}
            self.assertTrue({'O', 'v', 'G'} <= wet and wet & {'S', 'A'})
            dry = w.walk(w.last)       # nothing the fort can walk to is wet
            self.assertFalse(dry & w.water(w.last), e['name'])

    def test_the_order_holds_the_drain_before_the_tap_and_the_tap_last(self):
        w = w3.Work(self.e)
        self.assertLess(w.order[spot(self.e, 'G')], w.order[spot(self.e, 'S')])
        self.assertEqual(w.order[spot(self.e, 'S')], w.last)
        got = w3.steps(self.e)
        self.assertEqual([s['n'] for s in got], sorted(s['n'] for s in got))
        self.assertEqual(got[-1]['tiles'][0]['kind'], 'tap')
        wall = [(s['n'], t['do']) for s in got for t in s['tiles'] if t['kind'] == 'wall built again']
        self.assertEqual([d for _, d in wall], ['dig', 'build'])

    def test_what_would_drown_dwarves_or_flood_the_fort_is_caught(self):
        self.assertIn('no way out', self.said(paint(self.e, spot(self.e, 'G'), '#')))
        self.assertIn('dwarves would drown', self.said(paint(self.e, spot(self.e, 'S'), 'S', 9)))
        self.assertIn('wall the way off', self.said(paint(self.e, spot(self.e, 'B'), '.', 6)))
        tap = spot(self.e, 'S')
        self.assertIn('caught by the water', self.said(paint(self.e, (0, tap[1], 6), '#')))
        # A way in on the cistern's own floor, with nothing between it and the water.
        self.assertIn('the fort would flood', self.said(paint(self.e, spot(self.e, 'B'), 'E')))

    def test_without_a_drain_the_water_climbs_into_the_well_room(self):
        e = paint(self.e, spot(self.e, 'G'), '#')
        self.assertEqual(max(3 - t[0] for t in w3.Work(e).water(99)), 2)   # never above the floor of its tap
        self.assertIn('has rock under it', self.said(paint(self.e, (2, 9, 4), 'v', 11)))

    def test_water_from_a_river_above_needs_its_pressure_broken(self):
        river = next(e for e in w3.builtin() if e['key'] == 'river_cistern')
        self.assertEqual(w3.problems(river), [])
        n = river['floors'][2]['order']['17,4']
        self.assertIn('under pressure', self.said(paint(river, (2, 18, 4), '.', n)))   # a straight way instead of the corner

    def test_the_riverbank_work_is_dug_drain_first_and_upwards(self):
        for shaft in (1, 9):
            e = w3.bank_work(shaft)
            self.assertEqual(w3.problems(e), [])
            w = w3.Work(e)
            pipe = [w.order[(z, 17, 4)] for z in range(1, shaft + 3)]
            self.assertEqual(pipe, sorted(pipe, reverse=True))              # from the corner up to the river
            self.assertLess(w.order[spot(e, 'G')], min(pipe))
            self.assertEqual(w.order[spot(e, 'B')], w.last - 1)
        straight = paint(w3.bank_work(1), (3, 17, 5), 'X', 20)
        self.assertIn('under pressure', self.said(straight))

    def test_a_well_from_wet_stone_lets_water_in_only_when_the_drain_is_open(self):
        for shaft in (0, 1, 6):
            e = w3.aquifer_work(shaft)
            self.assertEqual(w3.problems(e), [])
            w = w3.Work(e)
            cut = [n for t, n in w.order.items() if w.tiles[t] == 'A']
            others = [n for t, n in w.order.items() if w.tiles[t] not in 'AB']
            self.assertGreater(min(cut), max(others))                        # everything else, the drain too, is done
            self.assertEqual(w.order[spot(e, 'B')], w.last)                  # the crew is out and the way walled last
            self.assertNotIn('S', w.tiles.values())
        early = paint(e, spot(e, 'G'), 'G', w.last)
        self.assertIn('before the water has a way to the drain', self.said(early))
        self.assertEqual(w3.builtin()[0]['key'], 'aquifer_cistern')          # the first choice; rivers are the last

    def test_a_river_is_only_thought_of_where_there_is_no_wet_stone(self):
        asked = []
        def find(steward, snapshot, script, marker, payload):
            asked.append((script, payload.get('comb'), payload['levels']))
            return {'sites': []}
        from unittest.mock import patch
        with patch.object(w3, 'find', find):
            w3.sites(None, {}, 123, [[149, 147], [135, 132]], river=150)
            self.assertEqual([a[0] for a in asked], ['wellsite.lua'] * 2)
            self.assertEqual([a[1] for a in asked], [147, 132])              # the lowest level of each
            self.assertEqual(min(asked[0][2]), 138)                          # the deep of the cistern stays above the next wet stone
            self.assertEqual(max(asked[1][2]), 130)
            asked.clear()
            w3.sites(None, {}, 123, [], river=150)
            self.assertEqual([a[0] for a in asked], ['worksite.lua'])

    def test_the_work_is_turned_eight_ways_for_the_site_finder(self):
        turns = w3.turned(w3.bank_work())
        self.assertEqual(len(turns), 8)
        ways = {(t['river'][0] - t['tap'][0], t['river'][1] - t['tap'][1]) for t in turns}
        self.assertEqual(ways, {(1, 0), (-1, 0), (0, 1), (0, -1)})        # a river on any side
        for t in turns:
            self.assertEqual(abs(t['bank'][0] - t['tap'][0]) + abs(t['bank'][1] - t['tap'][1]), 1)
            self.assertIn(t['drain'] + [6], t['tiles'])

    def test_water_runs_slantwise(self):
        w = w3.Work(next(e for e in w3.builtin() if e['key'] == 'river_cistern'))
        self.assertIn((2, 18, 5), w.water(w.last))
        self.assertNotIn((2, 18, 5), w.pressed([t for t, c in w.tiles.items() if c == 'S'], w.water(w.last), w.last))

    def test_missing_numbers_and_dead_ends(self):
        e = copy.deepcopy(self.e)
        e['floors'][0]['order'].pop('10,8')
        self.assertIn('no dig number', self.said(e))
        self.assertIn('leads nowhere', self.said(paint(self.e, (1, 5, 11), '#')))
        self.assertIn('same size', self.said({'floors': [{'grid': ['###']}, {'grid': ['####']}]}))

    def test_numbering_gives_the_same_order_again(self):
        self.assertEqual(w3.number(self.e)['floors'], self.e['floors'])

    def test_the_editor_holds_the_same_starters_and_tiles(self):
        text = EDITOR.split('/*STARTERS*/', 1)[1]
        starters = json.JSONDecoder().raw_decode(text)[0]
        self.assertEqual(starters, json.loads(json.dumps(w3.builtin())))
        tiles = re.search(r"const T3=\[(.*?)\];\n", EDITOR, re.S).group(1)
        self.assertEqual(set(re.findall(r"\['(.)',", tiles)), w3.OPEN | {'#'})
        for name in ('WALK', 'SHUTS', 'LATE', 'HOLES', 'DOWN'):
            self.assertEqual(set(re.search(name + r"='([^']+)'", EDITOR).group(1)), getattr(w3, name))

    def test_a_saved_file_with_works_does_not_trouble_the_floor_layouts(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'layouts.js'
            types = lb.read_bundle()
            types['works3d'] = w3.builtin()
            lb.save_bundle(types, path)
            self.assertEqual(len(w3.entries(path)), 5)
            self.assertNotIn('works3d', lf.load_all(path))
            self.assertEqual(len(lb.read_bundle(path)['levels']), 12)


if __name__ == '__main__':
    unittest.main()
