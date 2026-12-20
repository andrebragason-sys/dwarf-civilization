import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fortress_city import site, step, style

MENG = {'ORDERLINESS': 53, 'GREGARIOUSNESS': 83, 'ALTRUISM': 100, 'ANXIETY_PROPENSITY': 60, 'ART_INCLINED': 58,
        'PRIDE': 45, 'GREED': 31, 'VANITY': 57, 'AMBITION': 58, 'BRAVERY': 43, 'TRUST': 45}


class CityTests(unittest.TestCase):
    def test_site_is_five_sound_levels_twenty_below_ground(self):
        done = {'status': 'done'}
        records = {'mine%d' % n: done for n in range(1, 19)}   # Mine level 15 is twenty below (surface 142, stone 137).
        self.assertIsNone(site(records, 142, 137))             # Levels 15 to 18: only four.
        records['mine19'] = done
        found = site(records, 142, 137)
        self.assertEqual((found['levels'], found['top_z'], found['depth']), ([15, 16, 17, 18, 19], 122, 20))
        records['mine17'] = {'status': 'breached'}             # A cavern in the run: the five levels above it instead.
        self.assertEqual(site(records, 142, 137)['levels'], [11, 12, 13, 14, 15])

    def test_a_cavern_puts_the_city_on_the_five_levels_above_it(self):
        done = {'status': 'done'}
        records = {'mine%d' % n: done for n in range(1, 15)}
        records['mine15'] = {'status': 'breached', 'breach': 'open ground'}
        found = site(records, 142, 137)
        self.assertEqual(found['levels'], [9, 10, 11, 12, 13])       # Level 14 is left as rock between.
        self.assertEqual((found['top_z'], found['depth'], found['above_cavern']), (128, 14, 20))
        self.assertIsNone(site({'mine1': done, 'mine2': {'status': 'breached'}}, 142, 137))  # Too shallow for a city.

    def test_style_follows_the_leader(self):
        s = style(MENG)
        self.assertEqual((s['plan'], s['heart'], s['hospital'], s['guarded'], s['hall']), ('ring', 'tavern', 'large', True, 3))
        self.assertTrue(any('sociable' in w for w in s['why']))
        orderly = style(dict(MENG, ORDERLINESS=80))
        self.assertEqual(orderly['plan'], 'grid')
        self.assertEqual(style({}, seed=0)['plan'], 'cross')   # An even temper: the fort's own number decides.
        self.assertEqual(style({}, seed=1)['plan'], 'spine')

    def test_step_announces_the_style_once(self):
        skills = {'rooms': {'rooms': {'mine1': {'status': 'digging'}}},
                  'quarry': {'plan': {'quarry_z': 137}}, 'core': {'plan': {'start': {'z': 142}}}}
        c = SimpleNamespace(a={'skills': skills}, steward=MagicMock(), loop=MagicMock())
        snap = {'save': 's', 'site': 3}
        with patch('fortress_city.leader', return_value={'name': 'Meng Idromzuglar, mayor', 'traits': MENG}) as call:
            first = step(c, snap)
            second = step(c, snap)
        self.assertIn('temperament of Meng Idromzuglar', first)
        self.assertIsNone(second)
        self.assertEqual(call.call_count, 1)
        self.assertEqual(skills['city']['style']['plan'], 'ring')


if __name__ == '__main__':
    unittest.main()


class LayoutTests(unittest.TestCase):
    SITE = {'levels': [15, 16, 17, 18, 19], 'top_z': 122, 'bottom_z': 118, 'depth': 20}

    def own(self, room):
        tiles = [(t['x'], t['y'], t['z']) for t in room.get('tiles', [])]
        for cell in room.get('cells', []):
            tiles += [(t['x'], t['y'], t['z']) for t in cell['tiles']]
        return tiles

    def test_every_plan_lays_out_five_floors_without_overlap(self):
        from fortress_city import city_layout, slots
        for plan in ('ring', 'cross', 'grid', 'spine', 'branches'):
            for rulers in ('among', 'apart'):
                chosen = {'plan': plan, 'heart': 'tavern', 'hall': 3, 'hospital': 'large', 'guarded': True, 'rulers': rulers}
                rooms = city_layout(self.SITE, chosen, {'x': 154, 'y': 85})
                self.assertEqual({t['z'] for r in rooms.values() for t in r['tiles'] if not t.get('dig')}, {122, 121, 120, 119, 118}, plan)
                seen = {}
                for name, room in rooms.items():
                    for tile in self.own(room):
                        self.assertNotIn(tile, seen, (plan, name, seen.get(tile)))
                        seen[tile] = name
                        self.assertLessEqual(abs(tile[0] - 154), 30, (plan, name))   # Inside the map, east of the stair.
                        self.assertLessEqual(abs(tile[1] - 85), 30, (plan, name))
                entries, street = slots(plan)
                for eu, ev, ou, ov in entries:  # Corridors are three wide where they meet a wing.
                    su, sv = (1, 0) if ou == 0 else (0, 1)
                    for a in (-1, 0, 1):
                        self.assertIn((eu + a * su - ou, ev + a * sv - ov), street, plan)
                # Every wing touches its floor's streets.
                for name, room in rooms.items():
                    if name.startswith('city_streets'):
                        continue
                    z = room['tiles'][0]['z']
                    streets = {(t['x'], t['y']) for n, r in rooms.items() if n.startswith('city_streets') for t in r['tiles'] if t['z'] == z}
                    mine = {(x, y) for x, y, _ in self.own(room)}
                    if room.get('via'):   # Entered through another room (the storeroom through its wing).
                        streets = {(x, y) for x, y, _ in self.own(rooms[room['via']])}
                    self.assertTrue(any((x + dx, y + dy) in streets for x, y in mine for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))), (plan, name))

    def test_floors_hold_what_the_brief_asks(self):
        from fortress_city import WORKSHOPS, city_layout
        chosen = {'plan': 'ring', 'heart': 'tavern', 'hall': 3, 'hospital': 'large', 'guarded': True, 'rulers': 'among'}
        rooms = city_layout(self.SITE, chosen, {'x': 154, 'y': 85})
        self.assertEqual([n for n in rooms if rooms[n]['tiles'][-1]['z'] == 122 and 'streets' not in n],
                         ['city_tavern', 'city_hospital', 'city_library', 'city_temple'])   # One public floor.
        self.assertEqual(sum(1 for f in rooms['city_hospital']['furniture'] if f['type'] == 'Bed'), 32)  # A caring leader.
        shops = [f['subtype'] for n in rooms if n.startswith('city_shops') for f in rooms[n]['furniture']]
        self.assertEqual(sorted(shops), sorted(s for _, s in WORKSHOPS))                      # Every workshop, on one floor.
        self.assertTrue(all(rooms['city_shops%d' % n]['tiles'][0]['z'] == 121 for n in (1, 2, 3, 4)))
        for n in (1, 2, 3, 4):   # Storage directly beneath the workshops: same ground, one level down.
            above = {(t['x'], t['y']) for t in rooms['city_shops%d' % n]['tiles']}
            below = {(t['x'], t['y']) for t in rooms['city_store%d' % n]['tiles']}
            self.assertEqual(above, below)
            self.assertEqual(rooms['city_store%d' % n]['tiles'][0]['z'], 120)
        self.assertEqual(sum(len(rooms[n]['cells']) for n in rooms if n.startswith('city_homes')), 48)
        fine = [n for n in rooms if n.startswith('city_rulers')]
        self.assertEqual(len(fine), 4)
        for n in fine:   # Two rooms of six by six, floored in block.
            self.assertEqual(len(rooms[n]['blocks']), 72)
            self.assertEqual([(z['w'], z['h']) for z in rooms[n]['zones']], [(6, 6), (6, 6)])
        self.assertEqual(rooms['city_streets1']['furniture'][0]['type'], 'Hatch')              # A wary leader.
        self.assertTrue(all(r.get('label') for r in rooms.values()))
