import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent.parent / 'harness'))  # layout 2026-12-20
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import fortress_greatworks as gw
import fortress_variety as fv


def skills_with(**leanings):
    base = {k: 50 for k in ('splendour', 'arms', 'learning', 'company', 'ways', 'depth', 'faith')}
    base.update(leanings)
    return {'character': {'profile': {'leanings': base, 'favourites': {
        'stone': 'sandstone', 'stone_token': 'INORGANIC:SANDSTONE',
        'chief_god': {'name': 'Erib Dayhunter', 'spheres': ['HUNTING', 'DAY']},
        'gods': [{'name': 'Erib', 'spheres': ['HUNTING', 'DAY']}, {'name': 'Sarek', 'spheres': ['EARTH', 'CAVERNS']}]}},
        'history': [{'since': 100}]}}


class VarietyTests(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(fv.stock_scale(skills_with(splendour=100), 'crafts'), 1.5)
        self.assertEqual(fv.stock_scale(skills_with(splendour=0), 'crafts'), 0.75)
        self.assertEqual(fv.stock_scale(skills_with(splendour=100), 'bed'), 1.0)
        self.assertEqual(fv.reserve(skills_with(arms=0)), 10)  # Never under the owner's ten.
        self.assertEqual(fv.reserve(skills_with(arms=100)), 15)
        self.assertEqual(fv.mine_pace(skills_with(depth=100), 28), 14)
        self.assertEqual(fv.mine_pace(skills_with(depth=0), 28), 42)
        self.assertEqual(fv.stock_scale({}, 'crafts'), 1.0)  # No character: no change.

    def test_rooms_keep_the_character_they_were_begun_under(self):
        memory, records = {}, {'old_hall': {'status': 'done'}}
        specs = [{'name': 'old_hall', 'finish': True}, {'name': 'new_hall', 'finish': True},
                 {'name': 'mine9', 'mine': True, 'finish': False}]
        out = fv.dress(skills_with(splendour=80), specs, records, memory, 500)
        self.assertNotIn('engrave_all', out[0])  # Begun before: unchanged.
        self.assertTrue(out[1]['engrave_all'])
        self.assertNotIn('engrave_all', out[2])
        # The character turns thrifty; the room begun under splendour keeps it.
        out = fv.dress(skills_with(splendour=20), [{'name': 'new_hall', 'finish': True},
                                                    {'name': 'shed', 'finish': True}], records, memory, 900)
        self.assertTrue(out[0]['engrave_all'])
        self.assertFalse(out[1]['finish'])

    def test_martial_fort_puts_justice_first(self):
        order = fv.institution_bias(skills_with(arms=90, ways=80), ['hall_staff', 'justice', 'refuse'])
        self.assertEqual(order[0], 'justice')


class GreatWorkTests(unittest.TestCase):
    def test_only_what_the_fort_can_supply_is_offered(self):
        s = skills_with()
        offered = gw.feasible(s, set())
        self.assertNotIn('waterfall_court', offered)
        self.assertNotIn('armoury', offered)  # No iron yet.
        s['supply'] = {'metal': {'iron_bars': 5, 'fuel': 3}}
        self.assertIn('armoury', gw.feasible(s, set()))
        self.assertIn('great_forge', gw.feasible(s, set()))

    def test_fit_follows_leanings_and_gods(self):
        s = skills_with(faith=95, depth=90)
        self.assertGreater(gw.fit(s, 'deep_shrine'), gw.fit(s, 'feast_hall'))

    def test_layout_in_the_city_wings_one_level_up(self):
        s = skills_with()
        s.update({'city': {'site': {'top_z': 128}, 'style': {'plan': 'cross'}},
                  'quarry': {'plan': {'start': {'x': 10, 'y': 50}}}})
        rooms = gw.layout(s, [{'key': 'statue_garden', 'slot': 0}, {'key': 'great_forge', 'slot': 1}])
        self.assertEqual(list(rooms), ['great_streets', 'great1', 'great2'])
        self.assertTrue(all(t['z'] == 129 for t in rooms['great1']['tiles']))
        z = rooms['great1']['zones'][0]  # 0.100.97: the hall behind its door on an approved plan.
        self.assertEqual(z['w'] * z['h'], 13 * 13)
        self.assertEqual(sum(1 for f in rooms['great1']['furniture'] if f['type'] == 'Statue'), 9)
        self.assertEqual(rooms['great2']['furniture'][1]['subtype'], 'MetalsmithsForge')  # After its door.

    def test_step_chooses_by_character_without_a_council_answer(self):
        s = skills_with(faith=95, depth=90)
        s.update({'city': {'site': {'top_z': 128}, 'style': {'plan': 'cross'}},
                  'well': {'status': 'working'}, 'food': {'food': 900},
                  'defence': {'squad': {'members': 10}, 'last': {'ready': 12}}})
        original = gw.ask_council
        gw.ask_council = lambda c, facts, offered: None
        try:
            with tempfile.TemporaryDirectory() as d:
                loop = SimpleNamespace(directory=Path(d), events=[], save=lambda: None)
                loop.event = lambda k, **data: loop.events.append((k, data))
                c = SimpleNamespace(a={'skills': s}, dry_run=False, loop=loop)
                message = gw.step(c, {'year': 260, 'tick': 1200, 'citizens': 100, 'supplies': {'DRINK': 900}})
                self.assertIn('deep shrine to Erib', message)
                self.assertEqual(s['greatworks']['chosen'][0]['slot'], 0)
                self.assertIsNone(gw.step(c, {'year': 260, 'tick': 1300, 'citizens': 100, 'supplies': {'DRINK': 900}}))
        finally:
            gw.ask_council = original


if __name__ == '__main__':
    unittest.main()
