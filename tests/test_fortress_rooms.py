import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fortress_rooms import furniture_needed, layout, step

PLAN = {'start': {'x': 50, 'y': 50, 'z': 100}, 'dir': [1, 0]}


class RoomTests(unittest.TestCase):
    def controller(self, skills):
        return SimpleNamespace(a={'skills': skills}, dry_run=False, steward=MagicMock(), loop=MagicMock())

    def test_layout_sits_behind_the_stair_on_the_core_level(self):
        rooms = layout(PLAN)
        self.assertEqual(rooms['gate']['furniture'][0], {'x': 50, 'y': 50, 'z': 100, 'type': 'Hatch'})
        dorm = rooms['dorm2']
        self.assertEqual(len(dorm['furniture']), 14)
        self.assertTrue(all(t['z'] == 99 and t['x'] < 50 for t in dorm['tiles']))  # Behind the stair, one level down.
        self.assertEqual(len(rooms['tombs']['zones']), 8)  # One tomb zone per coffin.
        # The far rooms are reached through the pantry's middle.
        self.assertIn({'x': 47, 'y': 50, 'z': 99}, rooms['barracks']['tiles'])

    def test_rooms_follow_need_and_one_is_dug_at_a_time(self):
        c = self.controller({'core': {'status': 'ready', 'plan': PLAN, 'dorm': {'placed': 8}}})
        calls = []
        def fake(steward, snapshot, specs, designate):
            calls.append([s['name'] for s in specs])
            return {'rooms': {s['name']: {'status': 'furnishing' if s['name'] == 'gate' else 'digging',
                                          'slots': 1, 'built': 0, 'missing': {'Hatch': 1}} for s in specs}}
        snap = {'year': 1, 'tick': 0, 'citizens': 18, 'save': 's', 'site': 1}
        with patch('fortress_rooms.idle', return_value=False), patch('fortress_rooms.rooms', side_effect=fake):
            message = step(c, snap)
            step(c, {**snap, 'tick': 700})
        self.assertEqual(calls[0], ['gate'])            # First the hatch.
        self.assertEqual(calls[1], ['gate', 'dorm2'])   # Then one room dug while the hatch is fitted.
        self.assertIn('hatch', message)
        self.assertEqual(furniture_needed(c), {'hatch': 1})
        self.assertEqual(c.a['skills']['rooms']['gate']['type'], 'Hatch')

    def test_a_flooded_room_is_left_and_the_next_one_started(self):
        c = self.controller({'core': {'status': 'ready', 'plan': PLAN, 'dorm': {'placed': 8}},
                             'rooms': {'rooms': {'gate': {'status': 'done'}, 'dorm2': {'status': 'flooded'}}}})
        calls = []
        def fake(steward, snapshot, specs, designate):
            calls.append([s['name'] for s in specs])
            return {'rooms': {}}
        with patch('fortress_rooms.idle', return_value=False), patch('fortress_rooms.rooms', side_effect=fake):
            step(c, {'year': 1, 'tick': 0, 'citizens': 18, 'save': 's', 'site': 1})
        self.assertEqual(calls[0][:2], ['gate', 'pantry'])   # 0.100.391: and the small room after it, so the miners do not wait.
        self.assertEqual(calls[0], ['gate', 'pantry', 'kitchen0'])


class DeepQuarterTests(unittest.TestCase):
    def test_stone_quarter_follows_the_wing_once_stone_is_reached(self):
        from fortress_rooms import deep_layout, wanted
        rooms = deep_layout({'start': {'x': 10, 'y': 20, 'z': 141}, 'quarry_z': 137})
        self.assertEqual(len(rooms['deep_hall']['tiles']), 54)  # Eighteen long, three wide.
        self.assertTrue(all(t['z'] == 137 for t in rooms['homes1']['tiles']))
        self.assertEqual(len(rooms['homes1']['zones']), 8)
        self.assertEqual(sorted({f['type'] for f in rooms['homes1']['furniture']}), ['Bed', 'Box', 'Cabinet', 'Door'])
        self.assertEqual(rooms['hospital']['zones'][0]['code'], 'm{location=hospital}')
        self.assertEqual([f['subtype'] for f in rooms['works']['furniture']], ['Masons', 'Mechanics'])
        self.assertEqual([f['subtype'] for f in rooms['brewery']['furniture']], ['Still', 'Still'])
        taken = {}
        for name in ('hospital', 'temple', 'tavern', 'library', 'works', 'offices'):  # Rooms never share a tile.
            for t in rooms[name]['tiles'][len(rooms['hall2']['tiles']):]:
                self.assertNotIn((t['x'], t['y']), taken, name)
                taken[(t['x'], t['y'])] = name
        c = SimpleNamespace(a={'skills': {'core': {'status': 'ready', 'dorm': {'placed': 8}},
                                          'quarry': {'status': 'quarried', 'plan': {'quarry_z': 137}}}})
        memory = {'rooms': {'dorm2': {'status': 'furnishing', 'built': 8}, 'deep_hall': {'status': 'done'}}}
        want = wanted(c, {'citizens': 19}, memory)
        self.assertIn('deep_hall', want)
        self.assertIn('homes1', want)
        self.assertNotIn('homes2', want)

    def test_terraces_of_bedrooms_follow_the_dwarves(self):
        from fortress_rooms import TERRACES, beds_built, beds_coming, deep_layout, wanted
        rooms = deep_layout({'start': {'x': 10, 'y': 20, 'z': 141}, 'quarry_z': 137})
        own = {}
        for name in TERRACES:  # Thirteen bedrooms each; no bedroom shares a tile with another.
            self.assertEqual(len(rooms[name]['cells']), 13)
            for cell in rooms[name]['cells']:
                self.assertEqual([f['type'] for f in cell['furniture']], ['Door', 'Bed', 'Cabinet', 'Box'])
                self.assertEqual(len(cell['sides']), 9)
                for t in cell['tiles']:
                    self.assertNotIn((t['x'], t['y']), own, name)
                    own[(t['x'], t['y'])] = name
        for name in ('hospital', 'temple', 'tavern', 'library', 'works', 'offices', 'ashery', 'kilns', 'bowyer', 'crafts'):
            for t in rooms[name]['tiles']:  # Nor with the public rooms and workshops.
                self.assertNotIn((t['x'], t['y']), own, name)
        done = {'status': 'done'}
        homes = {'status': 'done', 'slots': 32, 'missing': []}  # An empty Lua table arrives as a list.
        records = {'dorm2': {'status': 'done', 'built': 8}, 'deep_hall': done, 'homes1': homes, 'homes2': homes,
                   'cross': done, 'prospect_a': done, 'prospect_b': done}
        skills = {'core': {'status': 'ready', 'dorm': {'placed': 8}}, 'rooms': {'rooms': records},
                  'quarry': {'status': 'quarried', 'plan': {'quarry_z': 137}}}
        c = SimpleNamespace(a={'skills': skills})
        self.assertEqual(beds_built(skills), 32)  # Eight, eight, and two blocks of eight bedrooms.
        with patch('fortress_rooms.beds_coming', return_value=48), patch('fortress_rooms.bedrooms_coming', return_value=48):
            self.assertNotIn('homes3', wanted(c, {'citizens': 28}, skills['rooms']))
            self.assertIn('homes3', wanted(c, {'citizens': 29}, skills['rooms']))   # Twenty to spare (0.100.416).
        want = wanted(c, {'citizens': 40}, skills['rooms'])
        self.assertIn('homes3', want)
        self.assertNotIn('homes4', want)  # One terrace at a time.
        # A terrace dug and waiting for its beds counts as room to come; one skipped lets the next begin.
        records['homes3'] = {'status': 'furnishing', 'slots': 28, 'missing': {'Bed': 7, 'Door': 7}}
        self.assertEqual(beds_coming(skills), 39)
        want = wanted(c, {'citizens': 40}, skills['rooms'])
        self.assertIn('homes4', want)
        records['homes4'] = {'status': 'skipped'}
        want = wanted(c, {'citizens': 40}, skills['rooms'])
        self.assertIn('homes5', want)
        self.assertNotIn('homes7', want)  # Its street is not dug yet.

    def test_farm_plots_follow_the_dwarves(self):
        from fortress_rooms import wanted
        rooms = layout(PLAN)
        plot = rooms['farm2']['furniture'][0]
        self.assertEqual((plot['type'], plot['w'], plot['h'], plot['z']), ('FarmPlot', 3, 7, 99))
        dorm = {(t['x'], t['y']) for t in rooms['dorm2']['tiles'][19:]}  # The dormitory itself, past the corridor.
        self.assertFalse(dorm & {(plot['x'] + dx, plot['y'] + dy) for dx in range(3) for dy in range(7)})
        skills = {'core': {'status': 'ready', 'dorm': {'placed': 8}}, 'food': {'farm_tiles': 30}, 'rooms': {'rooms': {}}}
        c = SimpleNamespace(a={'skills': skills})
        self.assertNotIn('farm2', wanted(c, {'citizens': 20}, skills['rooms']))  # Thirty tiles feed twenty.
        want = wanted(c, {'citizens': 30}, skills['rooms'])
        self.assertIn('farm2', want)
        self.assertNotIn('farm3', want)
        skills['rooms']['rooms']['farm2'] = {'status': 'furnishing'}  # A plot being laid out counts as coming.
        self.assertNotIn('farm3', wanted(c, {'citizens': 30}, skills['rooms']))
        self.assertIn('farm3', wanted(c, {'citizens': 80}, skills['rooms']))
        self.assertEqual(len([n for n in rooms if n.startswith('farm')]), 8)
        del skills['food']  # Not measured: nothing is dug on a guess.
        skills['rooms']['rooms'].clear()
        self.assertNotIn('farm2', wanted(c, {'citizens': 80}, skills['rooms']))

    def test_new_levels_of_homes_below_the_stone_quarter(self):
        from fortress_rooms import beds_built, deep_layout, wanted
        rooms = deep_layout({'start': {'x': 10, 'y': 20, 'z': 141}, 'quarry_z': 137})
        hall = rooms['lower1']['tiles']
        self.assertEqual(hall[0], {'x': 20, 'y': 20, 'z': 137, 'dig': 'DownStair'})   # Cut into the bedroom hall's floor.
        self.assertEqual(hall[1], {'x': 20, 'y': 20, 'z': 136, 'dig': 'UpDownStair'})
        self.assertEqual(len(hall), 2 + 119)  # Forty long, three wide, the stair in it.
        self.assertTrue(all(t['z'] == 136 for t in hall[2:]))
        self.assertEqual([t.get('dig') for t in rooms['lower2']['tiles'][:3]], ['DownStair', 'UpDownStair', 'UpDownStair'])
        self.assertEqual((len(rooms['lower1a']['cells']), len(rooms['lower1b']['cells'])), (18, 20))
        own = set()
        for name in ('lower1a', 'lower1b'):
            for cell in rooms[name]['cells']:
                for t in cell['tiles']:
                    self.assertEqual(t['z'], 136)
                    self.assertNotIn((t['x'], t['y']), own)
                    own.add((t['x'], t['y']))
        done = {'status': 'done'}
        homes = {'status': 'done', 'slots': 32, 'missing': []}
        records = {'dorm2': {'status': 'done', 'built': 8}, 'deep_hall': done, 'homes1': homes, 'homes2': homes,
                   'cross': done, 'prospect_a': done, 'prospect_b': done, 'prospect_c': done}
        records.update({n: {'status': 'skipped'} for n in ('homes3', 'homes4', 'homes5', 'homes6', 'homes7', 'homes8')})
        skills = {'core': {'status': 'ready', 'dorm': {'placed': 8}}, 'rooms': {'rooms': records},
                  'quarry': {'status': 'quarried', 'plan': {'quarry_z': 137}}}
        c = SimpleNamespace(a={'skills': skills})
        with patch('fortress_rooms.beds_coming', return_value=48), patch('fortress_rooms.bedrooms_coming', return_value=48):
            self.assertNotIn('lower1', wanted(c, {'citizens': 28}, skills['rooms']))  # Room enough: no new level.
            self.assertIn('lower1', wanted(c, {'citizens': 29}, skills['rooms']))   # Twenty to spare (0.100.416).
        want = wanted(c, {'citizens': 40}, skills['rooms'])
        self.assertIn('lower1', want)
        self.assertNotIn('lower1a', want)  # The hall first.
        records['lower1'] = done
        self.assertIn('lower1a', wanted(c, {'citizens': 40}, skills['rooms']))
        records['lower1a'] = {'status': 'done', 'slots': 72, 'missing': [], 'cells': 18}
        self.assertEqual(beds_built(skills), 50)
        self.assertNotIn('lower1b', wanted(c, {'citizens': 14}, skills['rooms']))  # Thirty-four bedrooms for fourteen.
        want = wanted(c, {'citizens': 60}, skills['rooms'])
        self.assertIn('lower1b', want)
        # Residents sleep in the hold too (0.100.95): 38 citizens and 54 residents want beds, not 38.
        self.assertNotIn('lower1b', wanted(c, {'citizens': 14}, skills['rooms']))
        self.assertIn('lower1b', wanted(c, {'citizens': 14, 'dwellers': 92}, skills['rooms']))
        self.assertNotIn('lower2', want)  # One level at a time.

    def test_the_mine_goes_deeper_a_level_at_a_time(self):
        from fortress_rooms import MINES, MINE_PACE, deep_layout, wanted
        rooms = deep_layout({'start': {'x': 10, 'y': 20, 'z': 141}, 'quarry_z': 137})
        m3 = rooms['mine3']
        self.assertEqual([(t['z'], t['dig']) for t in m3['tiles'][:4]],
                         [(137, 'DownStair'), (136, 'UpDownStair'), (135, 'UpDownStair'), (134, 'UpDownStair')])
        self.assertTrue(all(t['z'] == 134 for t in m3['tiles'][4:]))
        self.assertTrue(m3['mine'] and not m3['finish'])
        self.assertEqual(m3['furniture'], [{'x': 62, 'y': 20, 'z': 137, 'type': 'Hatch'}])
        homes = {(t['x'], t['y']) for n in ('lower1', 'lower1a', 'lower1b') for t in rooms[n]['tiles']} | \
                {(t['x'], t['y']) for n in ('lower1a', 'lower1b') for c in rooms[n]['cells'] for t in c['tiles']}
        self.assertFalse(homes & {(t['x'], t['y']) for t in m3['tiles']})  # Clear of the levels of homes.
        done = {'status': 'done'}
        records = {'deep_hall': done, 'hall3': done, 'smithy': done, 'dorm2': done}
        skills = {'core': {'status': 'ready', 'dorm': {'placed': 8}}, 'rooms': {'rooms': records},
                  'quarry': {'status': 'quarried', 'plan': {'quarry_z': 137}}}
        c = SimpleNamespace(a={'skills': skills})
        snap = {'citizens': 8, 'year': 258, 'tick': 1000}
        want = wanted(c, snap, skills['rooms'])
        self.assertIn('mine1', want)
        self.assertNotIn('mine2', want)
        records['mine1'] = done
        skills['rooms']['mine_at'] = {'mine1': 258 * 403200}
        self.assertNotIn('mine2', wanted(c, snap, skills['rooms']))  # No faster than one level a month.
        self.assertIn('mine2', wanted(c, {**snap, 'tick': MINE_PACE + 5}, skills['rooms']))
        records['mine2'] = {'status': 'breached'}
        self.assertNotIn('mine3', wanted(c, {**snap, 'tick': 9 * MINE_PACE}, skills['rooms']))  # A breach ends it.
        self.assertEqual(len(MINES), 30)

    def test_the_grand_city_waits_for_survival_and_goes_a_room_at_a_time(self):
        from fortress_rooms import city_rooms, survival, wanted
        done = {'status': 'done'}
        records = {'deep_hall': done, 'dorm2': {'status': 'done', 'built': 8}}
        style = {'plan': 'ring', 'heart': 'tavern', 'hall': 3, 'hospital': 'large', 'guarded': True, 'rulers': 'among'}
        skills = {'core': {'status': 'ready', 'dorm': {'placed': 8}}, 'rooms': {'rooms': records},
                  'quarry': {'status': 'quarried', 'plan': {'quarry_z': 137, 'start': {'x': 102, 'y': 85, 'z': 141}}},
                  'city': {'site': {'levels': [15, 16, 17, 18, 19], 'top_z': 122, 'bottom_z': 118, 'depth': 20}, 'style': style},
                  'well': {'status': 'working'}, 'food': {'food': 100},
                  'defence': {'squad': {'members': 3}, 'last': {'in_iron': 3}}}
        c = SimpleNamespace(a={'skills': skills})
        names = list(city_rooms(skills))
        self.assertEqual(names[:3], ['city_streets1', 'city_tavern', 'city_hospital'])
        hungry = {'citizens': 16, 'supplies': {'DRINK': 100}}
        self.assertFalse(survival(skills, {'citizens': 30, 'supplies': {'DRINK': 100}}))   # Too little in store for thirty.
        self.assertNotIn('city_streets1', wanted(c, {'citizens': 30, 'supplies': {'DRINK': 100}}, skills['rooms']))
        want = wanted(c, hungry, skills['rooms'])
        self.assertIn('city_streets1', want)          # Safe: the streets of the first floor...
        self.assertNotIn('city_tavern', want)         # ...and nothing else yet.
        records['city_streets1'] = done
        self.assertIn('city_tavern', wanted(c, hungry, skills['rooms']))
        records['city_tavern'] = {'status': 'digging'}   # A room begun goes on even in a lean season.
        self.assertIn('city_tavern', wanted(c, {'citizens': 30, 'supplies': {'DRINK': 0}}, skills['rooms']))

    def test_a_storeroom_for_trinkets_only_when_they_have_nowhere_to_go(self):
        from fortress_rooms import goods_homeless
        self.assertFalse(goods_homeless({}))
        self.assertFalse(goods_homeless({'refuse': {'goods': {'loose': 400, 'free': 75}}}))   # A pile has room.
        self.assertFalse(goods_homeless({'refuse': {'goods': {'loose': 10, 'free': 0}}}))     # Few lying about.
        self.assertTrue(goods_homeless({'refuse': {'goods': {'loose': 400, 'free': 3}}}))

    def test_an_array_of_workshops_after_the_overseer_s_optimism(self):
        from fortress_city import array_threshold
        from fortress_rooms import ARRAY, deep_layout, wanted
        meng = {'CHEER_PROPENSITY': 49, 'HOPEFUL': 37, 'CONFIDENCE': 50, 'ANXIETY_PROPENSITY': 60, 'DEPRESSION_PROPENSITY': 27}
        self.assertEqual(array_threshold(meng)[0], 75)
        self.assertEqual(array_threshold({k: 100 for k in ('CHEER_PROPENSITY', 'HOPEFUL', 'CONFIDENCE')} |
                                         {'ANXIETY_PROPENSITY': 0, 'DEPRESSION_PROPENSITY': 0})[0], 50)
        self.assertEqual(array_threshold({'CHEER_PROPENSITY': 0, 'HOPEFUL': 0, 'CONFIDENCE': 0,
                                          'ANXIETY_PROPENSITY': 100, 'DEPRESSION_PROPENSITY': 100})[0], 100)
        rooms = deep_layout({'start': {'x': 10, 'y': 20, 'z': 141}, 'quarry_z': 137})
        kinds = sorted(f['subtype'] for n in ARRAY for f in rooms[n]['furniture'])
        self.assertEqual(kinds, ['Carpenters'] * 3 + ['Jewelers'] * 3 + ['Masons'] * 3 + ['MetalsmithsForge'] * 2 + ['WoodFurnace'])
        places = [(f['x'] + dx, f['y'] + dy) for n in ARRAY for f in rooms[n]['furniture'] for dx in range(3) for dy in range(3)]
        self.assertEqual(len(places), len(set(places)))   # No two workshops share a tile.
        gallery = {(t['x'], t['y']) for t in rooms['mine3']['tiles']}
        self.assertFalse(gallery & set(places))           # Beside the mine gallery, not on it...
        self.assertTrue(all(rooms[n]['furniture'][0]['z'] == 134 for n in ARRAY))
        self.assertTrue(all(any((f['x'] - 1, f['y']) in gallery or (f['x'] + 3, f['y']) in gallery for f in rooms[n]['furniture'])
                            for n in ARRAY))              # ...and each row opens onto it.
        done = {'status': 'done'}
        records = {'deep_hall': done, 'dorm2': done, 'lower1': done, 'tombs': done, 'mine3': done}
        skills = {'core': {'status': 'ready', 'dorm': {'placed': 8}}, 'rooms': {'rooms': records},
                  'quarry': {'status': 'quarried', 'plan': {'quarry_z': 137}}, 'city': {'traits': meng}}
        c = SimpleNamespace(a={'skills': skills})
        self.assertNotIn('array1', wanted(c, {'citizens': 70}, skills['rooms']))
        want = wanted(c, {'citizens': 80}, skills['rooms'])
        self.assertIn('array1', want)
        self.assertNotIn('array2', want)

    def test_the_quern_is_asked_of_the_stoneworker(self):
        c = SimpleNamespace(a={'skills': {'rooms': {'rooms': {
            'farmwork': {'status': 'furnishing', 'missing': {'Workshop': 1}}}}}})
        self.assertEqual(furniture_needed(c), {'quern': 1})


if __name__ == '__main__':
    unittest.main()


class CityBlockTests(unittest.TestCase):
    def test_city_survival_asks_for_one_ready_squad_not_forty_in_full_iron(self):
        from fortress_rooms import survival
        skills = {'well': {'status': 'working'}, 'food': {'food': 800},
                  'defence': {'squad': {'members': 10}, 'last': {'ready': 20, 'in_iron': 0}},
                  'core': {'dorm': {'placed': 200}}}
        snap = {'citizens': 130, 'supplies': {'DRINK': 800}}
        self.assertTrue(survival(skills, snap))
        skills['defence']['last']['ready'] = 4
        self.assertFalse(survival(skills, snap))
        skills['defence']['last']['ready'] = 20
        skills['core']['dorm']['placed'] = 100
        self.assertFalse(survival(skills, snap))
        self.assertTrue(survival(skills, snap, beds=False))

    def test_homes_floor_goes_first_when_beds_are_short(self):
        from fortress_rooms import city_beds_first
        names = ['city_streets1', 'city_tavern', 'city_streets2', 'city_shops1', 'city_streets3', 'city_store1',
                 'city_streets4', 'city_homes1', 'city_homes2', 'city_streets5', 'city_rulers1']
        records = {'city_streets1': {'status': 'done'}, 'city_tavern': {'status': 'done'}}
        self.assertEqual(city_beds_first(names, records),
                         ['city_streets1', 'city_tavern', 'city_streets2', 'city_streets3', 'city_streets4',
                          'city_homes1', 'city_homes2', 'city_shops1', 'city_store1', 'city_streets5', 'city_rulers1'])


class BedroomWallTests(unittest.TestCase):
    def test_walls_of_bedrooms_are_kept_and_corridors_are_not(self):
        from fortress_rooms import bedroom_walls
        hall = [{'x': 0, 'y': y, 'z': 5} for y in range(0, 3)]
        room = {'tiles': hall + [{'x': 1, 'y': 1, 'z': 5}, {'x': 2, 'y': 1, 'z': 5}],
                'zones': [{'x': 2, 'y': 1, 'z': 5, 'w': 1, 'h': 1, 'type': 'Bedroom'}],
                'furniture': [{'x': 1, 'y': 1, 'z': 5, 'type': 'Door'}, {'x': 2, 'y': 1, 'z': 5, 'type': 'Bed'}]}
        keep = bedroom_walls({'homes': room})
        sides = {(q['x'], q['y']) for q in room['wall_sides']}
        self.assertIn((3, 1), sides)      # Beyond the bed.
        self.assertIn((2, 0), sides)      # Beside the bed.
        self.assertNotIn((0, 1), sides)   # The hall stays open.
        self.assertIn('3,1,5', keep)


class ParallelTests(unittest.TestCase):
    def test_crews_grow_with_the_fort(self):
        from fortress_rooms import crews
        self.assertEqual(crews(7), 1)
        self.assertEqual(crews(30), 2)
        self.assertEqual(crews(130), 5)
        self.assertEqual(crews(900), 5)

    def test_city_order_storage_early_rulers_last(self):
        from fortress_rooms import city_order
        names = ['city_streets1', 'city_tavern', 'city_streets2', 'city_shops1', 'city_streets3', 'city_store1',
                 'city_streets4', 'city_homes1', 'city_rulers1']
        self.assertEqual(city_order(names, False),
                         ['city_streets1', 'city_streets2', 'city_streets3', 'city_streets4', 'city_tavern',
                          'city_store1', 'city_homes1', 'city_shops1', 'city_rulers1'])
        self.assertEqual(city_order(names, True)[4:7], ['city_tavern', 'city_homes1', 'city_store1'])
